"""Run the classroom FastAPI routes on a single isolated browser worker."""
from contextlib import closing
import inspect
import json
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit, unquote

import anyio.to_thread
from fastapi import HTTPException


async def inline(call, *args, **options):
    # WebAssembly runs in its own worker, with no native thread pool.
    return call(*args)


anyio.to_thread.run_sync = inline
os.environ.update(EDUGAME_MODE="offline", EDUGAME_DATA_DIR="/data")
Path("/app/public").mkdir(exist_ok=True)
Path("/data/uploads").mkdir(parents=True, exist_ok=True)

from backend import agent_adapter, pipeline, provider
from backend.main import app
from matching_agent import MatchingAgent
from matching_agent.source_client import SourceClient


def local_service(application, method, *args, tool_trace=None, activity_sink=None, activity_stage=None):
    entries = []
    token = provider._trace.set(entries)
    try:
        with provider.activity.context(activity_sink, mode="offline", stage=activity_stage):
            return getattr(application.state.services, method)(*args)
    finally:
        provider._trace.reset(token)
        if tool_trace is not None:
            tool_trace.extend(entries)


def offline_operation(self, operation):
    # The offline client has no network awaits. Keep the worker's owning event
    # loop free of nested asyncio.run calls during feedback and practice rounds.
    if self.live:
        raise RuntimeError("External model requested inside the local runtime")
    task = operation(MatchingAgent(SourceClient(), trace_tool=provider.trace_tool))
    try:
        task.send(None)
    except StopIteration as result:
        return result.value
    finally:
        task.close()
    raise RuntimeError("The classroom task unexpectedly requested external I/O")


pipeline.call_service = local_service
agent_adapter.AgentAdapter._run = offline_operation


def merge_samples():
    """New sample chapters can coexist with saved expeditions from older builds."""
    with closing(sqlite3.connect(app.state.db_path)) as db, db:
        db.execute("ATTACH DATABASE '/app/sample.sqlite3' AS sample")
        if not db.execute("SELECT id FROM sample.games EXCEPT SELECT id FROM main.games LIMIT 1").fetchone():
            return False
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN")
        db.execute("PRAGMA defer_foreign_keys=ON")
        for table in ("materials", "plans", "games"):
            db.execute(f"INSERT OR IGNORE INTO main.{table} SELECT * FROM sample.{table}")
        return True


def reply(status, data):
    return json.dumps({"status": status, "data": data}, ensure_ascii=False)


async def handle(method, url, body, lang, filename, material_token, noesis_token):
    parsed = urlsplit(url)
    path = unquote(parsed.path)
    if method == "POST" and path in {"/edugame/read", "/edugame/lessons"}:
        try:
            if path == "/edugame/read":
                from documents import read
                data = bytes(body.to_py()) if hasattr(body, "to_py") else bytes(body)
                result = read(data, filename, lang)
            else:
                from authored_course import publish
                result = publish(app, json.loads(body))
                if inspect.isawaitable(result):
                    result = await result
            return reply(200, result)
        except Exception as exc:
            en = lang == "en"
            if path == "/edugame/read":
                message = "Choose a file with selectable course text." if en else "请使用能选中文字的课件，或粘贴课程正文。"
            else:
                message = "Check the lesson and answer choices, then try again." if en else "请检查课程内容、题干和选项，再试一次。"
            if isinstance(exc, HTTPException) and isinstance(exc.detail, str):
                message = exc.detail[:200]
            return reply(422, {"message": message})

    if method == "POST" and path in {"/materials", "/rpg/noesis/ingest"}:
        message = "Open the course studio to choose a file." if lang == "en" else "请在课件工作台中选择文件。"
        return reply(422, {"detail": message, "error": {"message": message}})

    sent = False
    fragments = []
    status = 500

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body.encode(), "more_body": False}

    async def send(message):
        nonlocal status
        if message["type"] == "http.response.start":
            status = message["status"]
        elif message["type"] == "http.response.body":
            fragments.append(message["body"])

    headers = [(b"content-type", b"application/json"), (b"accept-language", lang.encode())]
    for key, token in ((b"x-material-token", material_token), (b"x-noesis-token", noesis_token)):
        if token:
            headers.append((key, token.encode()))
    await app({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "scheme": "https", "method": method, "path": path, "root_path": "",
        "raw_path": parsed.path.encode(), "query_string": parsed.query.encode(),
        "server": ("edugame.local", 443), "client": ("browser", 0), "headers": headers,
    }, receive, send)
    payload = b"".join(fragments)
    data = json.loads(payload) if payload else None
    if path == "/health" and status == 200:
        data.update(supported_extensions=[".pdf", ".pptx", ".docx", ".md", ".txt"],
                    max_upload_bytes=24 * 1024**2)
    return reply(status, data)

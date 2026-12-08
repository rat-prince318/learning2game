"""Collect reproducible evidence; live calls require an explicit --live flag.

Run from the repository root with ``python -m scripts.verify_noesis_readiness
--output <fresh-directory>``. Add ``--live`` only for the authorized two-case run.
Environment files are loaded only with --env-file; stored credentials are never
probed and an existing output directory is never retried.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from dotenv.parser import parse_stream
from PIL import Image, ImageDraw, ImageFont

from backend.db import connection
from backend.main import create_app
from backend.rpg import noesis_ingest
from backend.rpg.noesis_provider import ProviderError, RequestBudget
from scripts.court_readiness_evidence import collect as collect_court, environment_overrides


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "docs" / "noesis-evidence" / "sources"
REQUEST_LIMIT = 12
POLL_SECONDS = 2
TIMEOUT_SECONDS = 20 * 60
CASES = (("preview_zh", "lumina"), ("review_zh", "arbiter"))
LESSON = """# 自编课程：有界队列与栈

队列：遵循先进先出规则的线性结构。新元素从队尾加入，出队操作移除队首元素。
栈：遵循后进先出规则的线性结构。压栈和出栈都在栈顶进行，出栈移除最近压入的元素。
容量：容器允许同时保存的最大元素数量。当前元素数量等于容量时，容器处于已满状态。
溢出：向已经满的有界容器继续插入元素时发生的情况。本课程约定拒绝这次插入，原有元素和顺序保持不变。

队列适合按到达顺序处理等待任务，栈适合撤销最近完成的操作。区分两者时，应根据元素移除顺序判断，不能只根据容器外形判断。

附带图片给出一个具体队列状态及待执行的操作。请依据图中队首、队尾、元素和容量标记推理；本文不重复图片中的具体元素及其排列。
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def diagram_bytes():
    image = Image.new("RGB", (1200, 650), "white")
    draw = ImageDraw.Draw(image)
    large = ImageFont.load_default(size=50)
    medium = ImageFont.load_default(size=34)
    small = ImageFont.load_default(size=28)
    draw.text((65, 45), "BOUNDED QUEUE", fill="#172554", font=large)
    draw.text((65, 130), "FRONT", fill="#166534", font=medium)
    draw.text((930, 130), "REAR", fill="#9a3412", font=medium)
    for index, label in enumerate(("M", "R", "T")):
        x = 170 + index * 290
        draw.rounded_rectangle((x, 230, x + 210, 410), radius=12, fill="#eff6ff", outline="#1e40af", width=6)
        draw.text((x + 80, 285), label, fill="#172554", font=large)
    draw.line((150, 195, 1050, 195), fill="#475569", width=5)
    draw.polygon(((150, 195), (175, 182), (175, 208)), fill="#475569")
    draw.text((65, 475), "Capacity = 3     Current size = 3", fill="#172554", font=medium)
    draw.text((65, 555), "NEXT ACTION: dequeue once", fill="#172554", font=small)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=False)
    return buffer.getvalue()


def ensure_sources():
    """Deterministic authored inputs, with no silent replacement of edited files."""
    SOURCES.mkdir(parents=True, exist_ok=True)
    payload = [("bounded-containers.zh.md", LESSON.encode("utf-8")),
               ("queue-state.png", diagram_bytes())]
    for name, raw in payload:
        path = SOURCES / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("An authored source differs from the script; review it before using a new run directory.")
        if not path.exists():
            path.write_bytes(raw)
    return payload


def source_preflight(payload):
    units = [unit for name, raw in payload for unit in noesis_ingest.parse_document_pages(name, raw, "zh")]
    windows = noesis_ingest.group_into_chapter_windows(units)
    if len(payload) != 2 or len(units) > 3 or len(windows) != 1:
        raise ValueError("The two-case evidence run requires two files and exactly one bounded chapter window.")
    return {"files": [{"filename": name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
                       for name, raw in payload], "parser_units": len(units), "chapter_windows": len(windows),
            "contains_text": any(unit.get("text") for unit in units),
            "contains_image": any(unit.get("image_b64") for unit in units)}


def git_snapshot(excluded_env_file=None):
    """Fingerprint working code and tracked changes without reading credential files."""
    def run(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout

    def text(*args):
        return run(*args).decode("utf-8", errors="replace").strip()

    excludes = [":(exclude,glob,icase)**/.env*", ":(exclude,glob,icase).env*", ":(exclude,glob,icase)**/*.env"]
    if excluded_env_file:
        excludes.append(":(exclude,literal)" + excluded_env_file)
    try:
        tracked_diff = run("diff", "--binary", "--no-ext-diff", "--no-textconv", "HEAD", "--", ".", *excludes)
        paths = run("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--",
                    "backend", "scripts", "public", "PartA/src", "requirements.txt", "package.json",
                    "package-lock.json", "PartA/pyproject.toml", "PartA/requirements.lock.txt").split(b"\0")
        hashes = []
        code_suffixes = {".py", ".sql", ".js", ".ts", ".css", ".html", ".json", ".toml", ".txt"}
        for raw_path in sorted(set(paths)):
            if not raw_path:
                continue
            relative = raw_path.decode("utf-8")
            path = ROOT / relative
            if (relative == excluded_env_file or path.suffix not in code_suffixes
                    or any(part.lower().startswith(".env") or part in {".venv", "__pycache__"} for part in path.parts)
                    or path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()) or not path.is_file()):
                continue
            raw = path.read_bytes()
            hashes.append({"path": relative, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})
        return {"commit": text("rev-parse", "HEAD"), "branch": text("branch", "--show-current"),
                "dirty": bool(text("status", "--porcelain")), "status": text("status", "--short"),
                "tracked_diff_sha256": hashlib.sha256(tracked_diff).hexdigest(),
                "tracked_diff_scope": "HEAD to working tree, including staged changes; credential paths excluded",
                "code_files": hashes,
                "code_files_sha256": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "branch": None, "dirty": None, "status": "unavailable"}


def explicit_environment(env_file):
    """Read only the user-specified project file; preserve existing environment keys."""
    if env_file is None:
        return {}, {"explicit_file_loaded": False}
    path = Path(env_file).resolve()
    if not path.is_relative_to(ROOT.resolve()) or not path.is_file():
        raise ValueError("--env-file must name an existing file inside this project.")
    try:
        with path.open(encoding="utf-8-sig") as stream:
            bindings = list(parse_stream(stream))
        if any(binding.error or (binding.key and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", binding.key))
               for binding in bindings):
            raise ValueError("The explicitly selected environment file is not valid dotenv syntax.")
        values = {binding.key: binding.value for binding in bindings
                  if binding.key and binding.value is not None and binding.key not in os.environ}
    except (OSError, UnicodeError):
        raise ValueError("The explicitly selected environment file could not be read.") from None
    return values, {"explicit_file_loaded": True, "source": path.relative_to(ROOT.resolve()).as_posix(),
                    "existing_environment_takes_precedence": True}


def require_json(response):
    if response.status_code != 200:
        raise RuntimeError("synthetic_api_request_failed")
    return response.json()


def reviewer_content(state):
    """Select authored teaching content only, never private runtime/model state."""
    return {"audience": "reviewer_only", "human_review_status": "pending",
            "purpose": "Review source support, unique answers, explanations and the requested learning goal.",
            "chapters": [{"id": chapter["id"], "name": chapter["name"], "nodes": [
                {"id": node["id"], "topic": node["topic"], "manual": node["manual"],
                 "source_refs": node.get("source_refs", []), "questions": [
                     {key: question.get(key) for key in
                      ("id", "prompt", "options", "correct", "hint", "explanation", "difficulty")}
                     for question in node["questions"]]}
                for node in chapter["nodes"]]} for chapter in state["chapters"]]}


def synthetic_round(app, client, campaign, state):
    public_node = next(node for chapter in campaign["chapters"] for node in chapter["nodes"]
                       if node["unlocked"] and len(node["questions"]) >= 2)
    node = next(node for chapter in state["chapters"] for node in chapter["nodes"]
                if node["id"] == public_node["id"])
    first, second = node["questions"][:2]
    campaign_id = state["campaign_id"]
    base = f"/rpg/noesis/campaigns/{campaign_id}"
    actions = []

    def act(action, payload):
        result = require_json(client.post(base + "/" + action, json=payload))
        actions.append({"action": action, "request": payload, "response": result})
        return result

    wrong = act("train", {"node_id": node["id"], "question_id": first["id"],
                          "choice_index": (first["correct"] + 1) % len(first["options"])})
    if wrong["result"]["correct"] is not False:
        raise AssertionError("intended_error_not_recorded")
    rift = next(r for r in wrong["campaign"]["weakness_rifts"]
                if r["node_id"] == node["id"] and r["question_id"] == first["id"])
    if rift["origin"] != "incorrect" or not rift["missed_at"]:
        raise AssertionError("real_error_not_distinguished_from_starter")
    right = act("train", {"node_id": node["id"], "question_id": second["id"], "choice_index": second["correct"]})
    if right["result"]["correct"] is not True:
        raise AssertionError("intended_correct_answer_rejected")
    reviewed = act("rift-clear", {"rift_id": rift["id"], "node_id": node["id"],
                                  "question_id": first["id"], "choice_index": first["correct"]})
    final = require_json(client.get(base + "?lang=zh"))
    stats = final["learning_statistics"]
    if ((stats["total_answers"], stats["correct_answers"], stats["incorrect_answers"]) != (3, 2, 1)
            or not reviewed["result"]["cleared"]
            or any(r["id"] == rift["id"] for r in final["weakness_rifts"])):
        raise AssertionError("synthetic_review_or_statistics_mismatch")
    return {"behavior": "synthetic_api_behavior", "human_participants": 0, "additional_model_requests": 0,
            "limitation": "Scripted actions verify bookkeeping; they are not learning-outcome observations.",
            "actions": actions, "final_learning_statistics": stats,
            "remaining_rifts_by_origin": dict(Counter(r["origin"] for r in final["weakness_rifts"])),
            "final_next_recommendation": final["next_recommendation"]}


def collect_case(app, client, payload, output, case_id, faction_id):
    directory = output / case_id
    directory.mkdir()
    started = time.monotonic()
    deadline = started + TIMEOUT_SECONDS
    cancelled = threading.Event()
    budgets = []

    class EvidenceBudget(RequestBudget):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            budgets.append(self)

        def reserve(self, chapter):
            if cancelled.is_set() or time.monotonic() >= deadline:
                raise ProviderError("request_budget_exhausted")
            super().reserve(chapter)
            write_json(directory / "usage-checkpoint.json", self.snapshot())

        def record_usage(self, usage):
            super().record_usage(usage)
            write_json(directory / "usage-checkpoint.json", self.snapshot())

    # Patch only construction; the worker keeps this exact instance after restoration.
    with patch.object(noesis_ingest, "RequestBudget", EvidenceBudget):
        job_id = noesis_ingest.start_ingest_job(app, files_payload=payload, faction_id=faction_id,
            course_title="有界队列与栈：自编图文课程", lang="zh", request_limit=REQUEST_LIMIT)
    write_json(directory / "receipt.json", {"job_id": job_id, "started_at": utc_now(),
                                           "faction_id": faction_id, "lang": "zh", "request_limit": REQUEST_LIMIT})
    job = None
    while time.monotonic() < deadline:
        job = noesis_ingest.get_ingest_job(job_id, "zh")
        if job and job["status"] in {"completed", "failed"}:
            break
        time.sleep(POLL_SECONDS)
    else:
        cancelled.set()  # Stops additional attempts; an already sent request may finish.
    usage = budgets[0].snapshot()
    status = job["status"] if job and job["status"] in {"completed", "failed"} else "timed_out"
    safe_job_fields = ("job_id", "status", "stage", "content_lang", "course_title", "faction_id",
                       "pages_parsed", "chapters_total", "chapters_requested", "chapters_done", "nodes_extracted",
                       "questions_authored", "campaign_id", "error", "message", "usage", "tool_calls", "warnings",
                       "omissions", "authoring_profile", "source_manifest", "review_summary", "review_status",
                       "generation_mode", "created_at", "updated_at")
    write_json(directory / "job.json", {key: job.get(key) for key in safe_job_fields} if job else {"status": "missing"})
    result = {"case_id": case_id, "faction_id": faction_id, "lang": "zh", "status": status,
              "job_id": job_id, "elapsed_seconds": round(time.monotonic() - started, 3), "usage": usage,
              "human_review_status": "pending", "synthetic_round_status": "not_run"}
    if status == "completed":
        campaign = require_json(client.get(f"/rpg/noesis/campaigns/{job['campaign_id']}?lang=zh"))
        write_json(directory / "campaign-public.json", campaign)
        with connection(app) as conn:
            row = conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (job["campaign_id"],)).fetchone()
            state = json.loads(row["state_json"])
        write_json(directory / "questions-reviewer-only.json", reviewer_content(state))
        calls = campaign.get("tool_calls", [])
        result.update(campaign_id=job["campaign_id"], generation_mode=campaign.get("generation_mode"),
                      review_status=campaign.get("review_status"),
                      source_count=len(campaign.get("source_manifest", [])),
                      image_tool_completed=any(c.get("name") == "analyze_course_figure" and c.get("status") == "ok" for c in calls),
                      accepted_image_references=sum(ref.get("kind") == "image" for chapter in campaign["chapters"]
                          for node in chapter["nodes"] for ref in node.get("source_refs", [])))
        try:
            synthetic = synthetic_round(app, client, campaign, state)
            result["synthetic_round_status"] = "passed"
            write_json(directory / "synthetic-round.json", synthetic)
        except Exception:
            result["synthetic_round_status"] = "failed"
            write_json(directory / "synthetic-round.json", {"status": "failed", "error": "synthetic_round_check_failed",
                "behavior": "synthetic_api_behavior", "human_participants": 0, "additional_model_requests": 0})
    write_json(directory / "result.json", result)
    return result


def run(output: Path, *, live=False, env_file=None):
    output = output.resolve()
    if output.exists():
        raise ValueError("Output must be a new directory. Existing evidence runs are never overwritten or retried.")
    values, environment = explicit_environment(env_file)
    with environment_overrides(values):
        return _run(output, live=live, environment=environment)


def _run(output: Path, *, live, environment):
    payload = ensure_sources()
    preflight = source_preflight(payload)
    output.mkdir(parents=True)
    for name, raw in payload:
        (output / name).write_bytes(raw)
    manifest = {"schema_version": 1, "created_at": utc_now(), "mode": "live" if live else "offline",
                "live_attempted": False, "git": git_snapshot(environment.get("source")), "inputs": preflight,
                "environment": environment,
                "live_limits": {"cases": 2, "requests_per_case": REQUEST_LIMIT, "total_requests": 24,
                                "poll_timeout_seconds_per_case": TIMEOUT_SECONDS},
                "case_design": [{"case_id": name, "faction_id": faction, "lang": "zh"} for name, faction in CASES],
                "human_review_status": "pending", "human_participants": 0,
                "limitations": ["Two self-authored cases do not measure general accuracy or learning gains.",
                                "Model review is fallible; manual question/source review remains required.",
                                "Identical input bytes isolate the goal setting but stochastic generation remains a confound."],
                "cases": []}
    write_json(output / "manifest.json", manifest)
    with TemporaryDirectory(prefix="noesis-readiness-", ignore_cleanup_errors=True) as temporary:
        temporary_root = Path(temporary)
        write_json(output / "court-offline.json", collect_court(temporary_root / "court"))
        with environment_overrides({"EDUGAME_MODE": "offline", "EDUGAME_SERVICE_FACTORY": ""}):
            offline_app = create_app(data_dir=temporary_root / "noesis-offline", demo=False)
        with TestClient(offline_app) as offline_client:
            offline_result = collect_case(offline_app, offline_client, payload, output, "offline_noesis", "lumina")
        offline_result.update(evidence_type="local_rule_integration", uses_profile_specific_model=False,
                              annotation="Local glossary rules only; no model, image understanding or profile-specific authoring.")
        if offline_result.get("usage", {}).get("requests", 0) != 0:
            raise AssertionError("The offline Noesis check must not make model requests.")
        write_json(output / "offline_noesis" / "result.json", offline_result)
        manifest["offline_noesis"] = offline_result
        write_json(output / "manifest.json", manifest)
        with environment_overrides({"EDUGAME_MODE": "live" if live else "offline", "EDUGAME_SERVICE_FACTORY": ""}):
            app = create_app(data_dir=temporary_root / "noesis", demo=False)
        with TestClient(app) as client:
            capabilities = require_json(client.get("/rpg/noesis/capabilities"))
            manifest["capabilities"] = capabilities
            if not live:
                manifest["cases"] = [{"case_id": name, "status": "not_requested", "requests": 0} for name, _ in CASES]
            elif not (capabilities.get("mode") == "live" and capabilities.get("available")
                      and capabilities.get("external_models")):
                manifest["cases"] = [{"case_id": name, "status": "blocked", "reason": "explicit_model_configuration_unavailable",
                                      "requests": 0} for name, _ in CASES]
            else:
                manifest["live_attempted"] = True
                write_json(output / "manifest.json", manifest)
                for name, faction in CASES:
                    result = collect_case(app, client, payload, output, name, faction)
                    manifest["cases"].append(result)
                    write_json(output / "manifest.json", manifest)
                    if result["status"] == "timed_out":
                        # Do not start another case while a timed-out worker may still be finishing.
                        completed_names = {case["case_id"] for case in manifest["cases"]}
                        manifest["cases"].extend({"case_id": rest, "status": "blocked", "reason": "previous_case_timed_out",
                                                  "requests": 0} for rest, _ in CASES if rest not in completed_names)
                        break
    manifest["finished_at"] = utc_now()
    manifest["model_requests"] = sum(case.get("usage", {}).get("requests", case.get("requests", 0))
                                      for case in manifest["cases"])
    write_json(output / "manifest.json", manifest)
    summary = {"mode": manifest["mode"], "court_offline": "passed", "model_requests": manifest["model_requests"],
               "noesis_offline": {"status": manifest["offline_noesis"]["status"],
                                  "synthetic_round_status": manifest["offline_noesis"]["synthetic_round_status"]},
               "request_limit": 24, "human_review_status": "pending",
               "cases": [{key: case[key] for key in ("case_id", "status", "synthetic_round_status") if key in case}
                         for case in manifest["cases"]]}
    write_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="A new directory; an existing path is refused.")
    parser.add_argument("--live", action="store_true", help="Authorize exactly two live imports, at most 12 HTTP attempts each.")
    parser.add_argument("--env-file", type=Path, help="Explicit project dotenv file; existing environment variables take precedence.")
    args = parser.parse_args()
    try:
        result = run(args.output, live=args.live, env_file=args.env_file)
    except ValueError as exc:
        parser.error(str(exc))
    except Exception:
        print(json.dumps({"status": "failed", "error": "evidence_collection_failed", "rerun_automatically": False}))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

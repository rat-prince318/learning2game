"""Noesis disclosure, deletion receipts and legacy-source cleanup boundaries."""

import json
import sqlite3
from hashlib import sha256
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.cleanup import delete_noesis_campaign
from backend.db import connection, initialize, open_database
from backend.main import create_app
from backend.noesis_storage import SourceMaterialMissing, store_campaign
from backend.rpg import noesis_engine, noesis_ingest


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUGAME_MODE", "offline")
    monkeypatch.delenv("EDUGAME_SERVICE_FACTORY", raising=False)
    with TestClient(create_app(data_dir=tmp_path)) as client:
        yield client


def new_course(client):
    response = client.post("/rpg/noesis/campaigns", json={"faction_id": "lumina", "lang": "en"})
    assert response.status_code == 201, response.text
    return response.json()


def seed_material(app, material_id):
    path = app.state.upload_dir / (material_id + ".txt")
    path.write_text("Source evidence for this course.", encoding="utf-8")
    token = "receipt-" + material_id
    with connection(app, write=True) as conn:
        conn.execute("""INSERT INTO materials(id,original_name,path,media_type,delete_token_hash)
                        VALUES(?,?,?,'text/plain',?)""",
                     (material_id, path.name, str(path), sha256(token.encode()).hexdigest()))
    return token, path


def test_campaign_delete_receipt_is_private_and_scoped(studio):
    first, other = new_course(studio), new_course(studio)
    cid, token = first["campaign_id"], first["delete_token"]
    target = "/rpg/noesis/campaigns/" + cid
    with connection(studio.app) as conn:
        row = conn.execute("SELECT delete_token_hash,state_json FROM noesis_campaigns WHERE id=?", (cid,)).fetchone()
        assert row["delete_token_hash"] == sha256(token.encode()).hexdigest()
        assert token not in row["state_json"]
    public = studio.get(target)
    assert public.status_code == 200
    assert "delete_token" not in public.text and token not in public.text
    for headers in ({}, {"X-Noesis-Token": "wrong"}, {"X-Noesis-Token": other["delete_token"]}):
        assert studio.delete(target, headers=headers).status_code == 403
    assert studio.get(target).status_code == 200
    assert studio.delete(target, headers={"X-Noesis-Token": token}).status_code == 204
    assert studio.get(target).status_code == 404
    assert studio.delete(target, headers={"X-Noesis-Token": token}).status_code == 404
    assert studio.get("/rpg/noesis/campaigns/" + other["campaign_id"]).status_code == 200
    denied = studio.post(target + "/switch-faction", json={"faction_id": "axiom"})
    assert denied.status_code == 404


def test_delete_header_is_allowed_by_development_cors(studio):
    response = studio.options("/rpg/noesis/campaigns/example", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "DELETE",
        "Access-Control-Request-Headers": "X-Noesis-Token",
    })
    assert response.status_code == 200
    assert "x-noesis-token" in response.headers["access-control-allow-headers"].lower()


def test_ingest_token_appears_only_in_creation_receipt(studio, monkeypatch):
    jobs = {}

    def start(app, *, delete_token_hash=None, **kwargs):
        state = noesis_engine.create_campaign("lumina", course_source="uploaded", content_lang="en")
        with connection(app, write=True) as conn:
            store_campaign(conn, "nm-private-ingest", state, delete_token_hash)
        jobs["ing-private"] = {"job_id": "ing-private", "status": "completed",
                               "campaign_id": "nm-private-ingest",
                               "campaign": noesis_engine.build_campaign_view("nm-private-ingest", state)}
        return "ing-private"

    def forget(cid):
        for jid in list(jobs):
            if jobs[jid]["campaign_id"] == cid:
                del jobs[jid]

    monkeypatch.setattr(noesis_ingest, "start_ingest_job", start)
    monkeypatch.setattr(noesis_ingest, "get_ingest_job", lambda jid, lang=None: jobs.get(jid))
    monkeypatch.setattr(noesis_ingest, "forget_ingest_campaign", forget)
    response = studio.post("/rpg/noesis/ingest", files={"files": ("notes.txt", b"test source", "text/plain")},
                           data={"lang": "en"})
    assert response.status_code == 202, response.text
    receipt = response.json()
    token = receipt["delete_token"]
    assert "delete_token" not in jobs[receipt["job_id"]]
    polled = studio.get("/rpg/noesis/ingest/" + receipt["job_id"])
    assert polled.status_code == 200 and "delete_token" not in polled.text and token not in polled.text
    target = "/rpg/noesis/campaigns/" + receipt["campaign_id"]
    assert studio.delete(target, headers={"X-Noesis-Token": token}).status_code == 204
    assert studio.get("/rpg/noesis/ingest/" + receipt["job_id"]).status_code == 404
    assert not jobs


def test_pending_import_can_poll_its_reserved_id_before_database_insert(studio, monkeypatch):
    pending = {"job_id": "ing-pending", "status": "running", "stage": "parsing",
               "campaign_id": "nm-reserved", "campaign": None}
    forgotten = []
    monkeypatch.setattr(noesis_ingest, "get_ingest_job", lambda jid, lang=None: pending)
    monkeypatch.setattr(noesis_ingest, "forget_ingest_campaign", forgotten.append)
    with connection(studio.app) as conn:
        assert not conn.execute("SELECT 1 FROM noesis_campaigns WHERE id='nm-reserved'").fetchone()
    response = studio.get("/rpg/noesis/ingest/ing-pending")
    assert response.status_code == 200 and response.json()["campaign_id"] == "nm-reserved"
    assert not forgotten


def test_offline_worker_persists_receipt_and_forgets_deleted_result(studio, monkeypatch):
    def forbidden():
        raise AssertionError("Offline import must not inspect model credentials")
    monkeypatch.setattr(noesis_ingest, "resolve_llm_config", forbidden)
    glossary = ("Radius: A segment from the center of a circle to its boundary.\n\n"
                "Diameter: A segment across a circle through its center.\n\n"
                "Chord: A segment joining two points on a circle.\n\n"
                "Tangent: A line that meets a circle at exactly one point.")
    response = studio.post("/rpg/noesis/ingest", files={"files": ("geometry.txt", glossary, "text/plain")},
                           data={"lang": "en"})
    assert response.status_code == 202, response.text
    receipt = response.json()
    deadline = monotonic() + 8
    job = receipt
    while job["status"] == "running" and monotonic() < deadline:
        sleep(.02)
        polled = studio.get("/rpg/noesis/ingest/" + receipt["job_id"])
        assert polled.status_code == 200, polled.text
        assert "delete_token" not in polled.text and receipt["delete_token"] not in polled.text
        job = polled.json()
    assert job["status"] == "completed", job
    cid = job["campaign_id"]
    with connection(studio.app) as conn:
        actual_hash = conn.execute("SELECT delete_token_hash FROM noesis_campaigns WHERE id=?", (cid,)).fetchone()[0]
        assert actual_hash == sha256(receipt["delete_token"].encode()).hexdigest()
    assert studio.delete("/rpg/noesis/campaigns/" + cid,
                         headers={"X-Noesis-Token": receipt["delete_token"]}).status_code == 204
    assert noesis_ingest.get_ingest_job(receipt["job_id"]) is None
    assert studio.get("/rpg/noesis/ingest/" + receipt["job_id"]).status_code == 404


def test_deleting_any_source_clears_dependent_course_and_cached_poll(studio, monkeypatch):
    token, path = seed_material(studio.app, "source-one")
    _, retained_path = seed_material(studio.app, "source-two")
    _, unrelated_path = seed_material(studio.app, "source-three")
    state = noesis_engine.create_campaign("lumina", material_ids=["source-one", "source-two"],
                                         course_source="uploaded")
    unrelated = noesis_engine.create_campaign("axiom", material_ids=["source-three"], course_source="uploaded")
    with connection(studio.app, write=True) as conn:
        store_campaign(conn, "nm-dependent", state)
        store_campaign(conn, "nm-unrelated", unrelated)
    saved_job = {"status": "completed", "campaign_id": "nm-dependent", "campaign": {"source": "private"}}
    forgotten = []
    monkeypatch.setattr(noesis_ingest, "get_ingest_job", lambda jid, lang=None: saved_job)
    monkeypatch.setattr(noesis_ingest, "forget_ingest_campaign", forgotten.append)
    response = studio.delete("/materials/source-one", headers={"X-Material-Token": token})
    assert response.status_code == 204, response.text
    assert not path.exists() and retained_path.exists() and unrelated_path.exists()
    assert studio.get("/rpg/noesis/campaigns/nm-dependent").status_code == 404
    assert studio.get("/rpg/noesis/campaigns/nm-unrelated").status_code == 200
    polled = studio.get("/rpg/noesis/ingest/old-job?lang=en")
    assert polled.status_code == 404 and "private" not in polled.text
    assert forgotten == ["nm-dependent"]
    with connection(studio.app) as conn:
        links = [tuple(row) for row in conn.execute("SELECT * FROM noesis_campaign_materials")]
        assert links == [("nm-unrelated", "source-three")]
        assert conn.execute("SELECT 1 FROM materials WHERE id='source-two'").fetchone()


def test_deleted_source_cannot_be_saved_as_unlinked_course(studio):
    state = noesis_engine.create_campaign("lumina", material_ids=["already-deleted"], course_source="uploaded")
    with pytest.raises(SourceMaterialMissing), connection(studio.app, write=True) as conn:
        store_campaign(conn, "nm-race", state)
    with connection(studio.app) as conn:
        assert not conn.execute("SELECT 1 FROM noesis_campaigns WHERE id='nm-race'").fetchone()


def test_legacy_migration_preserves_save_and_admin_can_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUGAME_MODE", "offline")
    monkeypatch.delenv("EDUGAME_SERVICE_FACTORY", raising=False)
    path = tmp_path / "edugame.sqlite3"
    original = json.dumps(noesis_engine.create_campaign("axiom", material_ids=["m", "missing"],
                                                       course_source="uploaded"), ensure_ascii=False)
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE materials(id TEXT PRIMARY KEY, original_name TEXT NOT NULL, path TEXT NOT NULL,
                                   media_type TEXT NOT NULL, result_json TEXT);
            CREATE TABLE noesis_campaigns(id TEXT PRIMARY KEY, faction_id TEXT NOT NULL,
                course_title TEXT NOT NULL, state_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT 'old', updated_at TEXT NOT NULL DEFAULT 'old');
            INSERT INTO materials VALUES('m','old.txt','old.txt','text/plain','{}');
        """)
        conn.execute("INSERT INTO noesis_campaigns(id,faction_id,course_title,state_json) VALUES('old','axiom','Course',?)",
                     (original,))
    with TestClient(create_app(data_dir=tmp_path)) as client:
        assert client.get("/rpg/noesis/campaigns/old").status_code == 200
        assert client.delete("/rpg/noesis/campaigns/old", headers={"X-Noesis-Token": "invented"}).status_code == 403
    initialize(SimpleNamespace(state=SimpleNamespace(db_path=path)))
    with open_database(path) as conn:
        row = conn.execute("SELECT state_json,delete_token_hash FROM noesis_campaigns WHERE id='old'").fetchone()
        assert row["state_json"] == original and row["delete_token_hash"] is None
        assert [tuple(r) for r in conn.execute("SELECT * FROM noesis_campaign_materials")] == [("old", "m")]
    assert delete_noesis_campaign(tmp_path, "old") is True
    assert delete_noesis_campaign(tmp_path, "old") is False
    with open_database(path) as conn:
        assert conn.execute("SELECT 1 FROM materials WHERE id='m'").fetchone()
        assert not conn.execute("SELECT 1 FROM noesis_campaign_materials").fetchone()


def test_offline_capabilities_never_resolve_credentials(studio, monkeypatch):
    def forbidden():
        raise AssertionError("Offline mode must not inspect credentials")
    monkeypatch.setattr(noesis_ingest, "resolve_llm_config", forbidden)
    response = studio.get("/rpg/noesis/capabilities")
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "offline" and body["available"] is True and body["external_models"] is False


def test_live_missing_model_rejects_before_starting_a_job(studio, monkeypatch):
    studio.app.state.mode = "live"
    monkeypatch.setattr(noesis_ingest, "resolve_llm_config", lambda: None)
    response = studio.get("/rpg/noesis/capabilities")
    assert response.json()["available"] is False
    def forbidden(*args, **kwargs):
        raise AssertionError("An unavailable model must not create a job")
    monkeypatch.setattr(noesis_ingest, "start_ingest_job", forbidden)
    rejected = studio.post("/rpg/noesis/ingest", files={"files": ("notes.txt", b"notes", "text/plain")})
    assert rejected.status_code == 503


def test_live_capabilities_do_not_disclose_secrets(studio, monkeypatch):
    studio.app.state.mode = "live"
    monkeypatch.setattr(noesis_ingest, "resolve_llm_config", lambda: {
        "provider": "custom", "base_url": "https://example.invalid/v1", "api_key": "never-publish-this",
        "model": "test-text", "vision_model": "test-vision",
    })
    response = studio.get("/rpg/noesis/capabilities")
    body = response.json()
    assert body["available"] is True and body["external_models"] is True
    assert body["text_model"] == "test-text" and body["vision_model"] == "test-vision"
    assert "never-publish-this" not in response.text and "api_key" not in response.text


@pytest.fixture
def terminal_timers(monkeypatch):
    """Control expiry callbacks without sleeping or retaining an uploaded source."""
    timers = []
    clock = [100.0]

    class Timer:
        def __init__(self, interval, callback, args):
            self.interval, self.callback, self.args = interval, callback, args
            self.daemon, self.started = False, False
            timers.append(self)

        def start(self):
            self.started = True

        def fire(self):
            self.callback(*self.args)

    monkeypatch.setattr(noesis_ingest, "_INGEST_JOBS", {})
    monkeypatch.setattr(noesis_ingest.threading, "Timer", Timer)
    monkeypatch.setattr(noesis_ingest, "time", SimpleNamespace(time=lambda: clock[0]))
    return timers, clock


@pytest.mark.parametrize("status", ["completed", "failed"])
def test_terminal_cache_expires_without_another_request(terminal_timers, status):
    timers, _ = terminal_timers
    jobs = noesis_ingest._INGEST_JOBS
    jobs["ing-terminal"] = {"status": "running", "updated_at": 0, "campaign_id": "nm-terminal",
                            "campaign": {"notes": "private generated course"}}
    noesis_ingest._update_job("ing-terminal", percent=50)
    assert timers == []
    noesis_ingest._update_job("ing-terminal", status=status)
    timer, = timers
    assert timer.interval == 30 * 60 and timer.daemon and timer.started
    assert timer.args == ("ing-terminal", 100.0)
    # No GET/start/expiry sweep is needed to release the cached result.
    timer.fire()
    assert "ing-terminal" not in jobs


def test_older_expiry_cannot_remove_newer_result_or_recreate_deleted_job(terminal_timers):
    timers, clock = terminal_timers
    jobs = noesis_ingest._INGEST_JOBS
    jobs["ing-updated"] = {"status": "running", "updated_at": 0, "campaign_id": "nm-updated"}
    noesis_ingest._update_job("ing-updated", status="completed")
    clock[0] += 10
    noesis_ingest._update_job("ing-updated", status="completed", percent=100)
    timers[0].fire()
    assert "ing-updated" in jobs
    timers[1].fire()
    assert "ing-updated" not in jobs

    jobs["ing-deleted"] = {"status": "running", "updated_at": 0, "campaign_id": "nm-deleted"}
    noesis_ingest._update_job("ing-deleted", status="completed")
    noesis_ingest.forget_ingest_campaign("nm-deleted")
    noesis_ingest._update_job("ing-deleted", status="completed", campaign={"notes": "late worker result"})
    assert len(timers) == 3
    timers[-1].fire()
    assert "ing-deleted" not in jobs

"""Developer controls must isolate saves, use real settlement, and keep answer keys private."""
from copy import deepcopy
import json
import sqlite3

from fastapi.testclient import TestClient
import pytest

from backend.db import connection
from backend.main import create_app
from backend.rpg import noesis_engine as engine

ROOT = "/rpg/noesis/dev"


@pytest.fixture
def dev(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUGAME_MODE", "offline")
    monkeypatch.setenv("EDUGAME_NOESIS_DEV", "0")
    normal = create_app(data_dir=tmp_path / "normal", demo=False)
    with TestClient(normal) as source:
        campaign = source.post("/rpg/noesis/campaigns", json={}).json()
        source_id = campaign["campaign_id"]
        with connection(normal, write=True) as conn:
            state = json.loads(conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (source_id,)).fetchone()[0])
            state["course_source"] = "uploaded"
            state["course_title"] = "Imported course with exact authored wording"
            state["credits"] = 432
            state["chapters"][0]["nodes"][0]["manual"]["source"] = "notes.pdf page 7"
            conn.execute("UPDATE noesis_campaigns SET state_json=?,course_title=? WHERE id=?",
                         (json.dumps(state), state["course_title"], source_id))
    monkeypatch.setenv("EDUGAME_NOESIS_DEV", "1")
    monkeypatch.setenv("EDUGAME_NOESIS_DEV_DATA_DIR", str(tmp_path / "dev"))
    monkeypatch.setenv("EDUGAME_NOESIS_DEV_SOURCE_DIR", str(tmp_path / "normal"))
    app = create_app(data_dir=tmp_path / "normal", demo=False)
    with TestClient(app) as client:
        yield client, app, normal, source_id, state


def new(client, **body):
    response = client.post(ROOT + "/saves", json=body)
    response.raise_for_status()
    return response.json()


def command(client, save, operation, **fields):
    response = client.post(f"{ROOT}/saves/{save['campaign']['campaign_id']}/commands",
                           json={"command": operation, **fields})
    response.raise_for_status()
    return response.json()


def scene(client, save, kind="standard", chapter=0):
    ch = save["campaign"]["chapters"][chapter]
    return command(client, save, "scene", scene=kind, chapter_id=ch["id"], node_id=ch["nodes"][0]["id"])


def test_default_off_has_no_developer_routes_or_answer_leaks(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUGAME_NOESIS_DEV", "0")
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        assert client.get("/health").json()["noesis_dev"] is False
        for method in ("get", "post", "delete"):
            assert getattr(client, method)(ROOT + "/saves").status_code == 404
        assert not any(path.startswith(ROOT) for path in client.get("/openapi.json").json()["paths"])
        save = client.post("/rpg/noesis/campaigns", json={}).json()
        assert all("correct" not in q for ch in save["chapters"] for node in ch["nodes"] for q in node["questions"])
        assert client.get("/rpg/noesis/?dev=1").status_code == 200
        with connection(app) as conn:
            assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name='noesis_dev_saves'").fetchone()


def test_source_copy_reset_delete_do_not_change_original(dev):
    client, app, normal, source_id, original = dev
    sources = client.get(ROOT + "/sources").json()["sources"]
    assert sources[0]["campaign_id"] == source_id
    save = new(client, source_campaign_id=source_id)
    cid = save["campaign"]["campaign_id"]
    assert save["state"] == original
    assert save["inspection"]["source"] == "notes.pdf page 7"
    assert save["inspection"]["correct_index"] == original["chapters"][0]["nodes"][0]["questions"][0]["correct"]
    command(client, save, "resources", values={"credits": 9876, "reputation": 123})
    reset = client.post(f"{ROOT}/saves/{cid}/reset").json()
    assert reset["state"] == original
    other = new(client)
    assert client.delete(f"{ROOT}/saves/{cid}").status_code == 200
    assert client.get(f"{ROOT}/saves/{cid}").status_code == 404
    assert client.get(f"{ROOT}/saves/{other['campaign']['campaign_id']}").status_code == 200
    with connection(normal) as conn:
        assert json.loads(conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (source_id,)).fetchone()[0]) == original
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name='noesis_dev_saves'").fetchone()
    assert app.state.db_path != normal.state.db_path


@pytest.mark.parametrize("faction", ["lumina", "axiom", "arbiter"])
def test_all_scenes_and_growth_on_each_faction(dev, faction):
    client, *_ = dev
    save = new(client, faction_id=faction)
    for kind in ("macro", "meso", "node", "codex", "roster", "rifts", "standard", "boss", "invasion"):
        save = scene(client, save, kind, chapter=3)
        assert save.get("navigation")
    assert save["campaign"]["active_battle"]["mode"] == "invasion"
    save = command(client, save, "switch_faction", faction_id="axiom" if faction != "axiom" else "lumina")
    assert save["state"]["active_battle"] is None
    save = command(client, save, "unlock_all")
    assert all(node["unlocked"] for ch in save["campaign"]["chapters"] for node in ch["nodes"])
    save = command(client, save, "unlock_allies")
    assert len(save["campaign"]["unlocked_allies"]) == 6
    save = command(client, save, "equip_ally", ally_id="sora")
    assert save["campaign"]["equipped_ally"] == "sora"
    node = save["campaign"]["chapters"][0]["nodes"][0]
    save = command(client, save, "node_progress", node_id=node["id"], values={"mastery": 3})
    assert save["state"]["node_progress"][node["id"]]["mastery"] == 3
    assert 2 <= save["campaign"]["stats"]["atk"] <= 6
    assert 12 <= save["campaign"]["stats"]["max_hp"] <= 20


def test_real_turns_forced_outcomes_and_duplicate_settlement(dev):
    client, *_ = dev
    save = scene(client, new(client))
    save = command(client, save, "answer_wrong", battle_id=save["battle"]["battle_id"])
    assert save["turn_events"]["correct"] is False
    assert save["state"]["stats_log"]["total_answers"] == 1
    assert save["state"]["weakness_rifts"]
    save = command(client, save, "answer_correct", battle_id=save["battle"]["battle_id"])
    assert save["turn_events"]["correct"] is True
    before = deepcopy(save["state"]["stats_log"])
    bid = save["battle"]["battle_id"]
    save = command(client, save, "victory", battle_id=bid)
    assert save["battle"]["status"] == "victory"
    assert save["state"]["active_battle"] is None
    assert save["campaign"]["settled_battle"]["dev_forced"] is True
    assert save["state"]["stats_log"]["total_answers"] == before["total_answers"]
    assert save["state"]["stats_log"]["battles_won"] == before["battles_won"] + 1
    cid = save["campaign"]["campaign_id"]
    assert client.post(f"{ROOT}/saves/{cid}/commands", json={"command": "victory", "battle_id": bid}).status_code == 409
    save = scene(client, save)
    old_credits = save["state"]["credits"]
    save = command(client, save, "defeat", battle_id=save["battle"]["battle_id"])
    assert save["state"]["credits"] == old_credits + 15
    assert save["state"]["stats_log"]["total_answers"] == before["total_answers"]
    assert save["battle"]["status"] == "defeat"


def test_boss_unlocks_and_invasion_rewards_share_real_settlement(dev):
    client, *_ = dev
    save = new(client)
    for index in (0, 1):
        save = scene(client, save, "boss", chapter=index)
        save = command(client, save, "victory", battle_id=save["battle"]["battle_id"])
        assert save["turn_events"]["rewards"]["credits_gained"] == 90
        assert save["turn_events"]["rewards"]["chapter_captured"] is True
    first = save["campaign"]["chapters"][0]["id"]
    assert first in save["state"]["rival_invasions"]
    save = scene(client, save, "invasion")
    save = command(client, save, "victory", battle_id=save["battle"]["battle_id"])
    assert save["turn_events"]["rewards"]["credits_gained"] == 70
    assert first not in save["state"]["rival_invasions"]
    assert save["state"]["stats_log"]["invasions_repelled"] == 1


def test_invalid_edits_roll_back_and_unregistered_ids_are_rejected(dev):
    client, app, *_ = dev
    save = scene(client, new(client))
    cid = save["campaign"]["campaign_id"]
    bad = [
        {"command": "resources", "values": {"credits": -1}},
        {"command": "resources", "values": {"credits": True}},
        {"command": "resources", "values": {"atk": 999}},
        {"command": "node_progress", "node_id": "missing", "values": {"mastery": 3}},
        {"command": "battle_patch", "battle_id": save["battle"]["battle_id"], "values": {"player_hp": 0, "energy": 4}},
        {"command": "battle_patch", "battle_id": "stale", "values": {"energy": 4}},
        {"command": "scene", "scene": "standard", "chapter_id": "missing", "node_id": "missing"},
        # Appends the ally first, then fails the active-commander equipment rule.
        {"command": "equip_ally", "ally_id": "cmd_lumina"},
    ]
    for body in bad:
        before = client.get(f"{ROOT}/saves/{cid}").json()["state"]
        response = client.post(f"{ROOT}/saves/{cid}/commands", json=body)
        assert response.status_code in (400, 404, 409, 422)
        assert client.get(f"{ROOT}/saves/{cid}").json()["state"] == before
    with connection(app, write=True) as conn:
        state = engine.create_campaign("lumina")
        conn.execute("INSERT INTO noesis_campaigns(id,faction_id,course_title,state_json) VALUES(?,?,?,?)",
                     ("unregistered", "lumina", "not a test", json.dumps(state)))
    assert client.post(ROOT + "/saves/unregistered/commands", json={"command": "unlock_all"}).status_code == 404


def test_language_answer_inspection_and_battle_edits(dev):
    client, *_ = dev
    save = scene(client, new(client, lang="en"), "boss")
    bid = save["battle"]["battle_id"]
    save = command(client, save, "battle_patch", battle_id=bid,
                   values={"player_hp": 3, "enemy_hp": 4, "energy": 4, "enemy_phase": 2, "player_shield": 5})
    cid = save["campaign"]["campaign_id"]
    view = client.post(f"/rpg/noesis/campaigns/{cid}/language", json={"lang": "zh"}).json()
    assert view["active_battle"]["battle_id"] == bid
    assert view["active_battle"]["player_hp"] == 3
    assert "correct" not in view["active_battle"]["current_question"]
    inspected = client.get(f"{ROOT}/saves/{cid}").json()
    assert inspected["inspection"]["question"]["correct"] == inspected["inspection"]["correct_index"]
    assert inspected["campaign"]["lang"] == "zh"
    assert inspected["campaign"]["active_battle"]["enemy_phase"] == 2


def test_empty_source_remains_absent_and_directories_cannot_overlap(tmp_path, monkeypatch):
    source = tmp_path / "absent"
    monkeypatch.setenv("EDUGAME_NOESIS_DEV", "1")
    monkeypatch.setenv("EDUGAME_NOESIS_DEV_SOURCE_DIR", str(source))
    monkeypatch.setenv("EDUGAME_NOESIS_DEV_DATA_DIR", str(tmp_path / "dev"))
    with TestClient(create_app(data_dir=source, demo=False)) as client:
        assert client.get(ROOT + "/sources").json()["sources"] == []
        assert new(client)["test_save"] is True
    assert not source.exists()
    monkeypatch.setenv("EDUGAME_NOESIS_DEV_DATA_DIR", str(source))
    with pytest.raises(ValueError, match="separate"):
        create_app(data_dir=source, demo=False)
    monkeypatch.setenv("EDUGAME_NOESIS_DEV_DATA_DIR", str(source / "nested"))
    with pytest.raises(ValueError, match="separate"):
        create_app(data_dir=source, demo=False)


def test_normal_creation_on_dev_server_is_registered(dev):
    client, *_ = dev
    cid = client.post("/rpg/noesis/campaigns", json={}).json()["campaign_id"]
    assert client.get(f"{ROOT}/saves/{cid}").json()["test_save"] is True

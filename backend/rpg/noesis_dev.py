"""Local NOESIS test saves. Source databases are opened read-only, never initialized."""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import json
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..db import connection
from . import noesis_engine as engine
from .noesis_routes import _load_campaign, _save_campaign

router = APIRouter(prefix="/rpg/noesis/dev", tags=["NOESIS local developer"])


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateSave(Body):
    source_campaign_id: str | None = None
    faction_id: Literal["lumina", "axiom", "arbiter"] = "lumina"
    lang: Literal["zh", "en"] = "zh"


class Command(Body):
    command: Literal["resources", "node_progress", "unlock_all", "unlock_allies", "equip_ally",
                     "switch_faction", "scene", "battle_patch", "answer_correct", "answer_wrong",
                     "victory", "defeat", "retreat"]
    values: dict[str, StrictInt] = Field(default_factory=dict)
    chapter_id: str | None = None
    node_id: str | None = None
    question_id: str | None = None
    ally_id: str | None = None
    faction_id: Literal["lumina", "axiom", "arbiter"] | None = None
    scene: Literal["macro", "meso", "node", "codex", "roster", "rifts",
                   "standard", "boss", "invasion"] | None = None
    action: Literal["standard", "defend", "ultimate", "ally_assist"] = "standard"
    battle_id: str | None = None


def initialize_dev(app):
    with connection(app, write=True) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS noesis_dev_saves (
            campaign_id TEXT PRIMARY KEY REFERENCES noesis_campaigns(id) ON DELETE CASCADE,
            source_campaign_id TEXT,
            baseline_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""")


def register_save(conn, campaign_id, state, source_campaign_id=None):
    """Called in the campaign's insertion transaction, including ordinary creation in a dev server."""
    conn.execute(
        "INSERT OR IGNORE INTO noesis_dev_saves(campaign_id,source_campaign_id,baseline_json) VALUES(?,?,?)",
        (campaign_id, source_campaign_id, json.dumps(state, ensure_ascii=False)),
    )


@contextmanager
def source_connection(app):
    path = app.state.noesis_dev_source_db
    if not path.is_file():
        yield None
        return
    conn = None
    try:
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        yield conn
    except sqlite3.Error as exc:
        raise HTTPException(409, "无法读取课程来源库 / Cannot read the source course database.") from exc
    finally:
        if conn:
            conn.close()


def require_save(conn, campaign_id):
    row = conn.execute("SELECT * FROM noesis_dev_saves WHERE campaign_id=?", (campaign_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "找不到测试存档 / Test save not found.")
    return row


def snapshot(conn, campaign_id, *, node_id=None, question_id=None):
    record = require_save(conn, campaign_id)
    state = _load_campaign(conn, campaign_id)
    campaign = engine.build_campaign_view(campaign_id, state)
    settled = state.get("settled_battle")
    campaign["settled_battle"] = engine.sanitize_battle(state, settled) if settled else None
    inspect = None
    battle = state.get("active_battle") or settled
    selected = node_id or (battle["current_question_node_id"] if battle else None)
    if not selected and state["chapters"][0]["nodes"]:
        selected = state["chapters"][0]["nodes"][0]["id"]
    if selected:
        _, node = engine._find_node_anywhere(state, selected)
        qid = question_id or (battle["current_question_id"] if battle and selected == battle["current_question_node_id"] else None)
        q = engine._find_question(node, qid, engine._eff_lang(state)) if qid else node["questions"][0]
        inspect = {"node_id": node["id"], "source": node["manual"].get("source", ""),
                   "question": deepcopy(q), "correct_index": int(q["correct"])}
    return {"campaign": campaign, "state": state, "inspection": inspect,
            "source_campaign_id": record["source_campaign_id"], "test_save": True}


@router.get("/sources")
def list_sources(request: Request):
    items = []
    with source_connection(request.app) as conn:
        if conn and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='noesis_campaigns'").fetchone():
            for row in conn.execute("SELECT id,course_title,state_json,updated_at FROM noesis_campaigns ORDER BY updated_at DESC"):
                state = json.loads(row["state_json"])
                items.append({"campaign_id": row["id"], "course_title": row["course_title"],
                              "course_source": state.get("course_source", "builtin"),
                              "lang": state.get("lang", "zh"), "updated_at": row["updated_at"]})
    return {"sources": items, "source_available": request.app.state.noesis_dev_source_db.is_file()}


@router.get("/saves")
def list_saves(request: Request):
    with connection(request.app) as conn:
        rows = conn.execute("""SELECT c.id AS campaign_id,c.course_title,c.faction_id,c.updated_at,d.source_campaign_id
            FROM noesis_campaigns c JOIN noesis_dev_saves d ON c.id=d.campaign_id
            ORDER BY c.updated_at DESC,c.rowid DESC""").fetchall()
        return {"saves": [dict(row) for row in rows]}


@router.post("/saves", status_code=201)
def create_save(body: CreateSave, request: Request):
    if body.source_campaign_id:
        with source_connection(request.app) as source:
            has_table = source and source.execute("SELECT 1 FROM sqlite_master WHERE name='noesis_campaigns'").fetchone()
            row = source.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (body.source_campaign_id,)).fetchone() if has_table else None
            if not row:
                raise HTTPException(404, "来源战役不存在 / Source campaign not found.")
            state = json.loads(row["state_json"])
        # Preserve authored content, progress and active question. Only the new save's identity changes.
        engine.switch_language(state, body.lang)
    else:
        state = engine.create_campaign(body.faction_id, content_lang=body.lang)
    campaign_id = "nm-dev-" + uuid4().hex[:12]
    if "campaign_id" in state:
        state["campaign_id"] = campaign_id
    with connection(request.app, write=True) as conn:
        conn.execute("INSERT INTO noesis_campaigns(id,faction_id,course_title,state_json) VALUES(?,?,?,?)",
                     (campaign_id, state["faction_id"], state["course_title"], json.dumps(state, ensure_ascii=False)))
        register_save(conn, campaign_id, state, body.source_campaign_id)
        return snapshot(conn, campaign_id)


@router.get("/saves/{campaign_id}")
def inspect_save(campaign_id: str, request: Request, node_id: str | None = None, question_id: str | None = None):
    with connection(request.app) as conn:
        try:
            return snapshot(conn, campaign_id, node_id=node_id, question_id=question_id)
        except engine.NoesisError as exc:
            raise HTTPException(exc.status_code, exc.detail) from None


@router.post("/saves/{campaign_id}/reset")
def reset_save(campaign_id: str, request: Request):
    with connection(request.app, write=True) as conn:
        record = require_save(conn, campaign_id)
        state = json.loads(record["baseline_json"])
        # Keep the user's current UI language while restoring the baseline's gameplay state.
        engine.switch_language(state, engine._eff_lang(_load_campaign(conn, campaign_id)))
        _save_campaign(conn, campaign_id, state)
        return snapshot(conn, campaign_id)


@router.delete("/saves/{campaign_id}")
def delete_save(campaign_id: str, request: Request):
    with connection(request.app, write=True) as conn:
        require_save(conn, campaign_id)
        conn.execute("DELETE FROM noesis_campaigns WHERE id=?", (campaign_id,))
    return {"deleted": campaign_id}


def fail(state, zh, en, status=422):
    raise engine.NoesisError(status, engine._t(engine._eff_lang(state), zh, en))


def patch_values(state, values, allowed):
    if not values or set(values) - set(allowed):
        fail(state, "修改字段无效。", "Invalid edit fields.")
    if any(v < 0 or v > 9_007_199_254_740_991 for v in values.values()):
        fail(state, "请输入非负安全整数。", "Enter a nonnegative safe integer.")


def unlock_node(state, node, seen=None):
    seen = set() if seen is None else seen
    if node["id"] in seen:
        return
    seen.add(node["id"])
    for pid in node.get("prereq") or []:
        ch, pre = engine._find_node_anywhere(state, pid)
        if state["chapter_status"][ch["id"]] == "locked":
            state["chapter_status"][ch["id"]] = "active"
        unlock_node(state, pre, seen)
        progress = state["node_progress"][pid]
        progress["comprehended"] = True
        progress["mastery"] = max(1, progress["mastery"])


def execute(state, body):
    command = body.command
    result = {}
    if command == "resources":
        patch_values(state, body.values, ("credits", "reputation"))
        state.update(body.values)
    elif command == "node_progress":
        patch_values(state, body.values, ("mastery",))
        if not body.node_id:
            fail(state, "请选择节点。", "Select a node.")
        engine._find_node_anywhere(state, body.node_id)
        mastery = body.values["mastery"]
        if mastery > 3:
            fail(state, "熟练度范围为 0 至 3。", "Mastery must be between 0 and 3.")
        state["node_progress"][body.node_id].update(mastery=mastery, comprehended=mastery > 0)
    elif command == "unlock_all":
        for ch in state["chapters"]:
            if state["chapter_status"][ch["id"]] == "locked":
                state["chapter_status"][ch["id"]] = "active"
        for progress in state["node_progress"].values():
            progress["comprehended"] = True
            progress["mastery"] = max(1, progress["mastery"])
    elif command == "unlock_allies":
        state["unlocked_allies"] = list(engine.ALLIES)
    elif command == "equip_ally":
        if body.ally_id not in engine.ALLIES and body.ally_id is not None:
            fail(state, "学士不存在。", "Ally not found.", 404)
        if body.ally_id and body.ally_id not in state["unlocked_allies"]:
            state["unlocked_allies"].append(body.ally_id)
        engine.equip_squad(state, body.ally_id)
    elif command == "switch_faction":
        if not body.faction_id:
            fail(state, "请选择阵营。", "Select a faction.")
        if state.get("active_battle"):
            engine.retreat_battle(state)
        engine.switch_faction(state, body.faction_id)
        result["navigation"] = {"view": "macro"}
    elif command == "scene":
        if not body.scene:
            fail(state, "请选择场景。", "Select a scene.")
        scene = body.scene
        ch = node = None
        if scene not in ("macro", "roster"):
            if not body.chapter_id:
                fail(state, "请选择章节。", "Select a sector.")
            ch = next((c for c in state["chapters"] if c["id"] == body.chapter_id), None)
            if not ch:
                fail(state, "章节不存在。", "Sector not found.", 404)
            if scene not in ("meso",):
                if scene in ("boss", "invasion"):
                    node = next((n for n in ch["nodes"] if n["role"] == "fortress"), None)
                    if not node:
                        fail(state, "该章节没有要塞节点。", "This sector has no fortress.", 409)
                else:
                    _, node = engine._find_chapter_and_node(state, ch["id"], body.node_id or "")
        if state.get("active_battle"):
            engine.retreat_battle(state)
        state["settled_battle"] = None
        if ch:
            if state["chapter_status"][ch["id"]] == "locked":
                state["chapter_status"][ch["id"]] = "active"
            if node:
                unlock_node(state, node)
        if scene == "invasion":
            if ch["id"] not in state["captured_chapters"]:
                state["captured_chapters"].append(ch["id"])
            state["chapter_status"][ch["id"]] = "captured"
            if ch["id"] not in state["rival_invasions"]:
                state["rival_invasions"].append(ch["id"])
        if scene in ("standard", "boss", "invasion"):
            result["battle"] = engine.start_battle(state, ch["id"], node["id"], scene)
            result["navigation"] = {"view": "battle"}
        else:
            if scene == "rifts":
                q = engine._find_question(node, body.question_id, engine._eff_lang(state)) if body.question_id else node["questions"][0]
                engine._record_weakness_rift(state, ch["id"], node, q)
            result["navigation"] = {"view": scene, "chapter_id": ch["id"] if ch else None,
                                    "node_id": node["id"] if node else None}
    else:
        battle = state.get("active_battle")
        if not battle or battle["status"] != "ongoing":
            fail(state, "当前没有进行中的战斗。", "There is no ongoing battle.", 409)
        if body.battle_id != battle["battle_id"]:
            fail(state, "战斗已变化，请刷新面板。", "The battle changed. Refresh the panel.", 409)
        if command == "battle_patch":
            allowed = ("player_hp", "enemy_hp", "player_shield", "enemy_shield", "energy", "enemy_phase")
            patch_values(state, body.values, allowed)
            for key, maximum in (("player_hp", battle["player_max_hp"]), ("enemy_hp", battle["enemy_max_hp"]),
                                 ("energy", battle["max_energy"])):
                if key in body.values and not (0 if key == "energy" else 1) <= body.values[key] <= maximum:
                    fail(state, "生命或能量超出范围；结束战斗请使用胜败按钮。",
                         "HP or energy is out of range. Use the outcome buttons to end combat.")
            if "enemy_phase" in body.values and body.values["enemy_phase"] not in (1, 2):
                fail(state, "敌方阶段只能为 1 或 2。", "Enemy phase must be 1 or 2.")
            battle.update(body.values)
            if "enemy_phase" in body.values:
                battle["enemy_intent"] = engine._make_enemy_intent(battle["turn"], battle["enemy_phase"],
                                                                   battle["is_boss"], engine._eff_lang(state))
            result["battle"] = engine.sanitize_battle(state, battle)
        elif command in ("answer_correct", "answer_wrong"):
            _, node = engine._find_node_anywhere(state, battle["current_question_node_id"])
            q = engine._find_question(node, battle["current_question_id"], engine._eff_lang(state))
            index = int(q["correct"])
            if command == "answer_wrong":
                index = next(i for i in range(len(q["options"])) if i != index and i not in battle["eliminated_indices"])
            result.update(engine.resolve_battle_turn(state, body.action, index))
            result["choice_index"] = index
        elif command in ("victory", "defeat"):
            battle["enemy_hp" if command == "victory" else "player_hp"] = 0
            rewards = engine.settle_battle(state, battle, command)
            battle["dev_forced"] = True
            state["last_battle_summary"]["dev_forced"] = True
            result.update(battle=engine.sanitize_battle(state, battle),
                          turn_events={"dev_forced": True, "rewards": rewards})
        elif command == "retreat":
            engine.retreat_battle(state)
            state["settled_battle"] = None
            result["navigation"] = {"view": "meso", "chapter_id": battle["chapter_id"]}
    return result


@router.post("/saves/{campaign_id}/commands")
def run_command(campaign_id: str, body: Command, request: Request):
    with connection(request.app, write=True) as conn:
        require_save(conn, campaign_id)
        state = _load_campaign(conn, campaign_id)
        try:
            result = execute(state, body)
            _save_campaign(conn, campaign_id, state)
            return {**snapshot(conn, campaign_id), **result}
        except engine.NoesisError as exc:
            raise HTTPException(exc.status_code, exc.detail) from None

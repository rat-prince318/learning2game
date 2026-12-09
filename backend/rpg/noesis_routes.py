"""FastAPI routes for NOESIS MATRIX (《智域矩阵》) RPG campaign & tactical battle engine."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path, PureWindowsPath
from secrets import compare_digest, token_urlsafe
from sqlite3 import Connection
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from ..db import connection
from ..noesis_storage import SourceMaterialMissing, store_campaign
from . import noesis_catalog, noesis_engine, noesis_ingest

router = APIRouter(prefix="/rpg/noesis", tags=["Noesis Matrix RPG"])


class _NoesisBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LanguageRequest(_NoesisBody):
    lang: Literal["zh", "en"]


class CreateCampaignRequest(_NoesisBody):
    lang: Literal["zh", "en"] = "zh"
    faction_id: Literal["lumina", "axiom", "arbiter"] = "lumina"
    course_source: Literal["builtin", "uploaded"] = "builtin"
    material_ids: list[str] | None = None
    course_title: str | None = None


class NodeActionRequest(_NoesisBody):
    chapter_id: str | None = None
    node_id: str


class NodeQuizActionRequest(_NoesisBody):
    chapter_id: str | None = None
    node_id: str
    question_id: str | None = None
    choice_index: int | None = Field(default=None, ge=0, le=3)


class RiftClearRequest(_NoesisBody):
    rift_id: str | None = None
    node_id: str | None = None
    question_id: str | None = None
    choice_index: int | None = Field(default=None, ge=0, le=3)


class RecruitRequest(_NoesisBody):
    ally_id: str
    answers: list[int] | None = None


class SquadRequest(_NoesisBody):
    ally_id: str | None = None


class BattleStartRequest(_NoesisBody):
    chapter_id: str | None = None
    node_id: str
    mode: Literal["standard", "boss", "invasion"] = "standard"


class BattleInsightRequest(_NoesisBody):
    mode: Literal["hint", "omni_insight"] = "hint"


class BattleTurnRequest(_NoesisBody):
    action: Literal["standard", "defend", "ultimate", "ally_assist"] = "standard"
    choice_index: int = Field(ge=0, le=3)


class SwitchFactionRequest(_NoesisBody):
    faction_id: Literal["lumina", "axiom", "arbiter"]


def _load_campaign(conn: Connection, campaign_id: str, lang: str = "zh") -> dict:
    row = conn.execute(
        "SELECT id, faction_id, course_title, state_json FROM noesis_campaigns WHERE id=?",
        (campaign_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Campaign not found: {campaign_id}" if lang == "en" else f"找不到智域矩阵战役：{campaign_id}")
    return json.loads(row["state_json"])


def _save_campaign(conn: Connection, campaign_id: str, state: dict) -> None:
    conn.execute(
        """UPDATE noesis_campaigns
           SET faction_id=?, course_title=?, state_json=?, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE id=?""",
        (state["faction_id"], state["course_title"], json.dumps(state, ensure_ascii=False), campaign_id),
    )


def _resolve_chapter_id(state: dict, chapter_id: str | None, node_id: str) -> str:
    if chapter_id:
        return chapter_id
    ch, _ = noesis_engine._find_node_anywhere(state, node_id)
    return ch["id"]


def _translate_error(exc: noesis_engine.NoesisError) -> HTTPException:
    return HTTPException(exc.status_code, exc.detail)


@router.get("/catalog")
def get_catalog(lang: Literal["zh", "en"] = "zh"):
    """Return static Noesis Matrix catalog: 3 factions, 6 allies, 3 bosses, and 6-chapter built-in overview."""
    return noesis_catalog.get_catalog_payload(lang)


@router.get("/capabilities")
def capabilities(request: Request):
    """Disclose this importer's actual mode without exposing credentials."""
    return noesis_ingest.ingest_capabilities(request.app.state.mode)


@router.post("/ingest", status_code=202)
async def ingest_course_files(
    request: Request,
    files: list[UploadFile] = File(...),
    faction_id: Literal["lumina", "axiom", "arbiter"] = Form("lumina"),
    course_title: str | None = Form(None),
    lang: Literal["zh", "en"] = Form("zh"),
):
    """Upload arbitrary course documents (PDF/PPTX/DOCX/TXT/MD/PNG/JPG) and launch LLM ingestion with live progress."""
    capability = noesis_ingest.ingest_capabilities(request.app.state.mode)
    if not capability["available"]:
        raise HTTPException(503, "Configure a model service before importing in live mode, or use offline mode."
                            if lang == "en" else "请先配置模型服务再使用云端导入，或切换为离线模式。")
    if not files or len(files) > 10:
        raise HTTPException(422, "Upload between 1 and 10 course files." if lang == "en" else "请上传 1 至 10 份课程资料文件。")
    payload: list[tuple[str, bytes]] = []
    for up in files:
        name = PureWindowsPath(up.filename or "course.txt").name
        suffix = Path(name).suffix.lower()
        if suffix not in noesis_ingest.SUPPORTED_SUFFIXES:
            raise HTTPException(415, f"Unsupported file type for {name}. Use PDF, PPTX, DOCX, TXT, MD, PNG or JPG." if lang == "en" else f"文件《{name}》格式不支持（支持 PDF、PPTX、DOCX、TXT、MD、PNG、JPG）。")
        raw = await up.read()
        if not raw:
            raise HTTPException(422, f"{name} is empty." if lang == "en" else f"文件《{name}》为空。")
        if len(raw) > noesis_ingest.MAX_UPLOAD_FILE_BYTES:
            raise HTTPException(413, f"{name} exceeds the 96 MB limit per file." if lang == "en" else f"文件《{name}》超过单文件 96MB 上限。")
        payload.append((name, raw))

    delete_token = token_urlsafe(32)
    job_id = noesis_ingest.start_ingest_job(
        request.app,
        files_payload=payload,
        faction_id=faction_id,
        course_title=course_title,
        lang=lang,
        delete_token_hash=sha256(delete_token.encode()).hexdigest(),
    )
    # This creation receipt is the only response that contains the credential.
    # It is never put in the campaign state or the pollable job registry.
    return {**noesis_ingest.get_ingest_job(job_id), "delete_token": delete_token}


@router.get("/ingest/{job_id}")
def poll_ingest_job(job_id: str, request: Request, lang: Literal["zh", "en"] | None = None):
    """Poll real-time 0..100% progress, stage detail, and completed campaign payload."""
    job = noesis_ingest.get_ingest_job(job_id, lang=lang)
    if job is None:
        raise HTTPException(404, f"Import job not found: {job_id}" if lang == "en" else f"找不到导入任务：{job_id}")
    # Imports reserve their future campaign ID before a worker has saved it.
    # Only a completed job promises that the database row already exists.
    if job.get("status") == "completed" and (campaign_id := job.get("campaign_id")):
        with connection(request.app) as conn:
            exists = conn.execute("SELECT 1 FROM noesis_campaigns WHERE id=?", (campaign_id,)).fetchone()
        if not exists:
            noesis_ingest.forget_ingest_campaign(campaign_id)
            raise HTTPException(404, "The imported course has been deleted." if lang == "en" else "这份导入课程已被删除。")
    return job


@router.post("/campaigns", status_code=201)
def create_campaign(body: CreateCampaignRequest, request: Request):
    """Create a new Noesis Matrix campaign from the built-in 36-node AIE1903 course or uploaded materials."""
    try:
        if body.course_source == "uploaded":
            with connection(request.app) as conn:
                state = noesis_engine.build_campaign_from_materials(
                    conn,
                    material_ids=body.material_ids or [],
                    lang=body.lang,
                    faction_id=body.faction_id,
                    course_title=body.course_title,
                )
        else:
            state = noesis_engine.create_campaign(
                faction_id=body.faction_id,
                course_title=body.course_title,
                course_source="builtin",
                content_lang=body.lang,
            )
    except noesis_engine.NoesisError as exc:
        raise _translate_error(exc) from None

    delete_token = token_urlsafe(32)
    campaign_id = f"nm-{uuid4().hex[:12]}"
    try:
        with connection(request.app, write=True) as conn:
            store_campaign(conn, campaign_id, state, sha256(delete_token.encode()).hexdigest())
            if request.app.state.noesis_dev:
                from .noesis_dev import register_save
                register_save(conn, campaign_id, state)
    except SourceMaterialMissing:
        raise HTTPException(409, "A source was deleted. Upload it again before creating this course."
                            if body.lang == "en" else "来源资料已被删除，请重新上传后再创建课程。") from None
    return {**noesis_engine.build_campaign_view(campaign_id, state), "delete_token": delete_token}


@router.get("/campaigns/{campaign_id}")
def get_campaign(campaign_id: str, request: Request, lang: Literal["zh", "en"] = "zh"):
    """Read current full campaign snapshot."""
    with connection(request.app) as conn:
        state = _load_campaign(conn, campaign_id, lang)
        return noesis_engine.build_campaign_view(campaign_id, state)


@router.delete("/campaigns/{campaign_id}", status_code=204, response_class=Response)
def delete_campaign(campaign_id: str, request: Request, lang: Literal["zh", "en"] = "zh"):
    """Delete notes, questions and progress using the browser's creation receipt."""
    supplied = sha256(request.headers.get("X-Noesis-Token", "").encode()).hexdigest()
    with connection(request.app, write=True) as conn:
        row = conn.execute("SELECT delete_token_hash FROM noesis_campaigns WHERE id=?", (campaign_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Course not found." if lang == "en" else "找不到这份课程。")
        if not row["delete_token_hash"] or not compare_digest(row["delete_token_hash"], supplied):
            raise HTTPException(403, "Use the browser that created this course, or the local administrator cleanup command for an older save."
                                if lang == "en" else "请使用创建课程时的浏览器删除；旧存档或凭证丢失时，请使用本地管理员清理命令。")
        conn.execute("DELETE FROM noesis_campaigns WHERE id=?", (campaign_id,))
    noesis_ingest.forget_ingest_campaign(campaign_id)
    return Response(status_code=204)


@router.post("/campaigns/{campaign_id}/language")
def set_campaign_language(campaign_id: str, body: LanguageRequest, request: Request):
    """Switch the campaign language in place, including an ongoing battle."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id, body.lang)
        noesis_engine.switch_language(state, body.lang)
        _save_campaign(conn, campaign_id, state)
        view = noesis_engine.build_campaign_view(campaign_id, state)
        settled = state.get("settled_battle")
        view["settled_battle"] = noesis_engine.sanitize_battle(state, settled) if settled else None
        return view


@router.post("/campaigns/{campaign_id}/comprehend")
def comprehend_node(campaign_id: str, body: NodeActionRequest, request: Request):
    """Mark a node as pre-studied via its Four-Stage Manual, unlocking downstream paths & awarding credits."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            ch_id = _resolve_chapter_id(state, body.chapter_id, body.node_id)
            result = noesis_engine.comprehend_node(state, ch_id, body.node_id)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/train")
def train_node(campaign_id: str, body: NodeQuizActionRequest, request: Request):
    """Train a node (via answer quiz or direct drill) up to Lv.3 mastery cap."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            ch_id = _resolve_chapter_id(state, body.chapter_id, body.node_id)
            result = noesis_engine.train_node(
                state,
                ch_id,
                body.node_id,
                question_id=body.question_id,
                choice_index=body.choice_index,
            )
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/mine")
def mine_node(campaign_id: str, body: NodeQuizActionRequest, request: Request):
    """Harvest Compute Credits at a mine facility node."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            ch_id = _resolve_chapter_id(state, body.chapter_id, body.node_id)
            result = noesis_engine.mine_node(
                state,
                ch_id,
                body.node_id,
                question_id=body.question_id,
                choice_index=body.choice_index,
            )
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/rift-clear")
def clear_rift(campaign_id: str, request: Request, body: RiftClearRequest | None = None):
    """Purify a Weakness Rift (double reputation for Arbiter faction)."""
    req = body or RiftClearRequest()
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            result = noesis_engine.clear_rift(
                state,
                rift_id=req.rift_id,
                node_id=req.node_id,
                question_id=req.question_id,
                choice_index=req.choice_index,
            )
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/recruit")
def recruit_ally(campaign_id: str, body: RecruitRequest, request: Request):
    """Recruit a neutral specialist or cross-faction commander (optionally verifying 2-question trial)."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            result = noesis_engine.recruit_ally(state, body.ally_id, answers=body.answers)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/squad")
def update_squad(campaign_id: str, body: SquadRequest, request: Request):
    """Equip or unequip a recruited ally into the active tactical squad."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            result = noesis_engine.equip_squad(state, body.ally_id)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/battle/start")
def battle_start(campaign_id: str, body: BattleStartRequest, request: Request):
    """Initialize a tactical turn-based encounter with telegraphed enemy_intent."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            ch_id = _resolve_chapter_id(state, body.chapter_id, body.node_id)
            battle = noesis_engine.start_battle(state, ch_id, body.node_id, mode=body.mode)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {
            "battle": battle,
            "enemy_intent": battle["enemy_intent"],
            "campaign": noesis_engine.build_campaign_view(campaign_id, state),
        }


@router.post("/campaigns/{campaign_id}/battle/insight")
def battle_insight(campaign_id: str, request: Request, body: BattleInsightRequest | None = None):
    """Pre-answer tactical insight: eliminate 1 wrong option & reveal intuition (or arm Lumina Omni-Insight)."""
    req = body or BattleInsightRequest()
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            result = noesis_engine.use_battle_insight(state, mode=req.mode)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {
            "insight": result,
            "battle": result["battle"],
            "enemy_intent": result["battle"]["enemy_intent"],
            "campaign": noesis_engine.build_campaign_view(campaign_id, state),
        }


@router.post("/campaigns/{campaign_id}/battle/turn")
def battle_turn(campaign_id: str, body: BattleTurnRequest, request: Request):
    """Resolve one tactical turn with structured `turn_events` and next `enemy_intent`."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            outcome = noesis_engine.resolve_battle_turn(state, body.action, body.choice_index)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {
            "battle": outcome["battle"],
            "enemy_intent": outcome["enemy_intent"],
            "turn_events": outcome["turn_events"],
            "campaign": noesis_engine.build_campaign_view(campaign_id, state),
        }


@router.post("/campaigns/{campaign_id}/battle/retreat")
def battle_retreat(campaign_id: str, request: Request):
    """Safely withdraw from an ongoing battle."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            result = noesis_engine.retreat_battle(state)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}


@router.post("/campaigns/{campaign_id}/switch-faction")
def switch_faction(campaign_id: str, body: SwitchFactionRequest, request: Request):
    """Switch active faction cleanly (for evaluation or changing study cadence)."""
    with connection(request.app, write=True) as conn:
        state = _load_campaign(conn, campaign_id)
        try:
            result = noesis_engine.switch_faction(state, body.faction_id)
        except noesis_engine.NoesisError as exc:
            raise _translate_error(exc) from None
        _save_campaign(conn, campaign_id, state)
        return {"result": result, "campaign": noesis_engine.build_campaign_view(campaign_id, state)}

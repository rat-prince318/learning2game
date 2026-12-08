"""Pure state machine, tactical battle engine & uploaded-course compiler for NOESIS MATRIX."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import json
import math
import re
from sqlite3 import Connection
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from ..models import KnowledgeItem
from ..activity import public_events
from ..question_language import LanguageError, accepts, localized_items
from .noesis_catalog import (
    ALLIES,
    BOSSES,
    DEFAULT_COURSE_TITLE,
    FACTIONS,
    get_builtin_chapters,
)
from .noesis_i18n import (
    DEFAULT_COURSE_TITLE_EN,
    is_formula_or_mechanism,
    localize_ally,
    localize_archetype,
    localize_boss,
    localize_faction,
    normalize_lang,
)
from .noesis_profiles import authoring_profile


class NoesisError(Exception):
    """Domain error translated cleanly into HTTP status codes by FastAPI routes."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _eff_lang(state: dict[str, Any] | None, lang: str | None = None) -> str:
    if lang is not None:
        return normalize_lang(lang)
    if state is not None:
        return normalize_lang(state.get("lang") or state.get("content_lang"))
    return "zh"


def _t(lang: str, zh: str, en: str) -> str:
    return en if normalize_lang(lang) == "en" else zh


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _chapter_map(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {ch["id"]: ch for ch in state["chapters"]}


def _find_chapter_and_node(
    state: dict[str, Any], chapter_id: str, node_id: str, lang: str | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    eff = _eff_lang(state, lang)
    chapters = _chapter_map(state)
    ch = chapters.get(chapter_id)
    if ch is None:
        raise NoesisError(404, _t(eff, f"找不到章节：{chapter_id}", f"Chapter not found: {chapter_id}"))
    for nd in ch["nodes"]:
        if nd["id"] == node_id:
            return ch, nd
    raise NoesisError(
        404,
        _t(eff, f"章节 {chapter_id} 中找不到知识节点：{node_id}", f"Node {node_id} not found in chapter {chapter_id}"),
    )


def _find_node_anywhere(
    state: dict[str, Any], node_id: str, lang: str | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    eff = _eff_lang(state, lang)
    for ch in state["chapters"]:
        for nd in ch["nodes"]:
            if nd["id"] == node_id:
                return ch, nd
    raise NoesisError(404, _t(eff, f"找不到知识节点：{node_id}", f"Node not found: {node_id}"))


def _find_question(node: dict[str, Any], question_id: str | None = None, lang: str = "zh") -> dict[str, Any]:
    questions = node.get("questions") or []
    if not questions:
        raise NoesisError(409, _t(lang, f"节点 {node['id']} 暂无可用题目。", f"Node {node['id']} has no available questions."))
    if question_id:
        for q in questions:
            if q["id"] == question_id:
                return q
        raise NoesisError(404, _t(lang, f"找不到题目：{question_id}", f"Question not found: {question_id}"))
    return questions[0]


def _public_question(q: dict[str, Any], *, node: dict[str, Any] | None = None) -> dict[str, Any]:
    """Project the active language edition without exposing the solution."""
    out = {
        "id": q["id"],
        "difficulty": q.get("difficulty", "medium"),
        "prompt": q["prompt"],
        "options": list(q["options"]),
        "hint": q.get("hint", ""),
    }
    if node is not None:
        out.update(node_id=node["id"], chapter_id=node["chapter_id"], topic=node["topic"], archetype=node["archetype"])
    return out


def _public_text(value: Any, limit: int = 1000) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _public_code(value: Any, default: str) -> str:
    return value if isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,47}", value) else default


_OMISSION_CODES = {
    "text_budget", "image_budget", "image_limit", "page_limit", "unreadable_image", "offline_image_not_analyzed",
    "insufficient_reviewed_nodes", "insufficient_local_source_pairs", "chapter_processing_failed",
    "invalid_image_observations", "invalid_chapter_structure", "invalid_repair_scope",
    "invalid_source_reference", "invalid_lesson_fields", "duplicate_topic", "insufficient_valid_questions",
    "incomplete_review", "question_review_failed", "source_audit_failed", "some_questions_rejected", "profile_mismatch",
    "review_not_completed", "missing_tool_call", "invalid_tool_call", "invalid_tool_arguments",
    "tool_step_limit", "request_budget_exhausted", "invalid_model_json", "model_output_truncated",
    "invalid_model_response", "model_request_rejected", "model_unavailable", "unavailable",
}


def _public_reason_codes(value: Any) -> list[str]:
    if not isinstance(value, str):
        return ["unavailable"]
    return list(dict.fromkeys(code if code in _OMISSION_CODES else "unavailable"
                              for code in (part.strip() for part in value.split(",")[:8]))) or ["unavailable"]


def _public_sources(value: Any, *, references: bool = False) -> list[dict[str, Any]]:
    """Keep source locators/quotes, never raw documents, pixels or answer keys."""
    fields = {"source_id", "quote", "kind"} if references else {
        "source_id", "label", "filename", "page", "kind", "sha256",
    }
    result = []
    for row in value if isinstance(value, list) else []:
        if not isinstance(row, dict) or not isinstance(row.get("source_id"), str):
            continue
        item = {}
        for field in fields:
            value = row.get(field)
            if field == "page":
                if type(value) is int and value >= 1:
                    item[field] = value
            elif isinstance(value, str):
                if field == "kind" and value not in {"text", "image"}:
                    continue
                item[field] = value[:2000 if field == "quote" else 400]
        result.append(item)
    return result


def _public_course_metadata(state: dict[str, Any]) -> dict[str, Any]:
    profile = state.get("authoring_profile")
    profile_id = profile.get("id") if isinstance(profile, dict) else None
    profile_faction = {"preview": "lumina", "study": "axiom", "review": "arbiter"}.get(profile_id)
    # Profile text is owned by the host; an authored payload cannot smuggle extra fields.
    public_profile = authoring_profile(profile_faction) if profile_faction else None
    traces = []
    for row in state.get("tool_calls", []) if isinstance(state.get("tool_calls"), list) else []:
        if not isinstance(row, dict) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", str(row.get("name", ""))):
            continue
        trace = {"name": row["name"], "origin": _public_code(row.get("origin"), "host"),
                 "status": _public_code(row.get("status"), "failed")}
        duration = row.get("duration_ms")
        if type(duration) in {int, float} and math.isfinite(duration) and duration >= 0:
            trace["duration_ms"] = duration
        for field in ("chapter", "repair_round"):
            if type(row.get(field)) is int and row[field] >= 0:
                trace[field] = row[field]
        traces.append(trace)
    omissions = []
    for row in state.get("omissions", []) if isinstance(state.get("omissions"), list) else []:
        if not isinstance(row, dict):
            continue
        reasons = _public_reason_codes(row.get("reason"))
        item = {"scope": _public_code(row.get("scope"), "source"),
                "label": _public_text(row.get("label"), 400),
                "reason": reasons[0], "reason_codes": reasons}
        if isinstance(row.get("source_id"), str):
            item["source_id"] = row["source_id"][:400]
        omissions.append(item)
    raw_summary = state.get("review_summary")
    summary = {}
    if isinstance(raw_summary, dict):
        for field in ("nodes_reviewed", "questions_reviewed", "nodes_accepted", "questions_accepted",
                      "nodes_rejected", "questions_rejected", "repair_rounds"):
            if type(raw_summary.get(field)) is int and raw_summary[field] >= 0:
                summary[field] = raw_summary[field]
        if "status" in raw_summary:
            summary["status"] = _public_code(raw_summary["status"], "legacy_unreviewed")
        codes = raw_summary.get("issue_codes")
        if isinstance(codes, list):
            summary["issue_codes"] = [_public_code(code, "unknown_issue") for code in codes[:100]]
    warnings = state.get("warnings")
    return {
        "generation_mode": _public_code(state.get("generation_mode"), "legacy"),
        "review_status": _public_code(state.get("review_status"), "legacy_unreviewed"),
        "authoring_profile": public_profile,
        "warnings": [_public_text(item) for item in warnings if isinstance(item, str)] if isinstance(warnings, list) else [],
        "omissions": omissions,
        "tool_calls": traces,
        "activity_events": public_events(state.get("activity_events", [])),
        "source_manifest": _public_sources(state.get("source_manifest")),
        "review_summary": summary,
    }


# =============================================================================
# DYNAMIC UPLOADED-COURSE COMPILER
# =============================================================================

_FORMULA_RE = re.compile(
    r"(=|\\\(|\$|∑|∫|softmax|loss|公式|定理|方程|函数|概率|方差|均值|余弦|矩阵|向量|比例|导数|梯度|\b(?:formula|theorem|equation|derivative|gradient|variance|matrix|matrices|probability)\b)",
    re.IGNORECASE,
)
_MECHANISM_RE = re.compile(
    r"(流程|步骤|架构|机制|管道|编码|解码|传播|算法|结构|切分|索引|检索|微调|循环|传递|代谢|合成|分裂|\b(?:mechanism|pipeline|algorithm|workflow|retrieval|encoding|decoding|process)\b)",
    re.IGNORECASE,
)
_CAUSAL_RE = re.compile(
    r"(导致|原因|误差|过拟合|幻觉|瓶颈|区别|失效|问题|退化|障碍|风险|影响|局限|病变|冲突|\b(?:cause|causal|risk|diagnosis|failure|hallucination|overfitting)\b)",
    re.IGNORECASE,
)
_TEXT_RE = re.compile(
    r"(语境|提示|阐释|修辞|引用|文本|表达|论述|总结|语义|翻译|文献|风格|\b(?:textual|rhetoric|interpretation|translation|citation|genre)\b)",
    re.IGNORECASE,
)


def infer_archetype(term: str, definition: str, knowledge_type: str | None = None, lang: str = "zh") -> str:
    combined = f"{term} {definition} {knowledge_type or ''}"
    if _FORMULA_RE.search(combined):
        raw = "公式与定理型"
    elif _MECHANISM_RE.search(combined):
        raw = "机制与流程型"
    elif _CAUSAL_RE.search(combined):
        raw = "因果与鉴别型"
    elif _TEXT_RE.search(combined):
        raw = "文本与阐释型"
    else:
        raw = "概念与辨析型"
    return localize_archetype(raw, lang)


def _layout_meso_nodes(count: int) -> list[list[float]]:
    if count <= 1:
        return [[0.0, 0.0]]
    if count == 2:
        return [[-0.55, 0.0], [0.55, 0.0]]
    if count == 3:
        return [[-0.72, -0.25], [-0.05, 0.35], [0.75, 0.0]]
    if count == 4:
        return [[-0.78, -0.35], [-0.22, 0.42], [0.24, -0.32], [0.82, 0.05]]
    if count == 5:
        return [[-0.82, -0.44], [-0.82, 0.44], [-0.18, -0.46], [0.22, 0.36], [0.84, 0.02]]
    if count == 6:
        return [
            [-0.82, -0.44],
            [-0.82, 0.44],
            [-0.22, -0.58],
            [-0.14, 0.38],
            [0.36, -0.18],
            [0.84, 0.04],
        ]
    # 7..10 nodes: clean 2-row topological spread ending with fortress on far right
    coords: list[list[float]] = []
    inner = count - 1
    cols = math.ceil(inner / 2)
    for i in range(inner):
        col = i // 2
        row = i % 2
        x = -0.84 + (col / max(1, cols - 1)) * 1.24 if cols > 1 else -0.35
        y = -0.48 if row == 0 else 0.48
        if col % 2 == 1:
            y *= 0.78
        coords.append([round(x, 2), round(y, 2)])
    coords.append([0.86, 0.02])
    return coords


def _assign_roles(count: int) -> list[str]:
    if count == 1:
        return ["fortress"]
    if count == 2:
        return ["beacon", "fortress"]
    if count == 3:
        return ["beacon", "mine", "fortress"]
    if count == 4:
        return ["beacon", "mine", "drill", "fortress"]
    if count == 5:
        return ["beacon", "beacon", "mine", "drill", "fortress"]
    return ["beacon", "beacon", "mine"] + ["drill"] * (count - 4) + ["fortress"]


def _facility_suffix(role: str, lang: str = "zh") -> str:
    if normalize_lang(lang) == "en":
        return {
            "beacon": " Beacon",
            "mine": " Mine",
            "drill": " Range",
            "fortress": " Fortress",
        }.get(role, " Node")
    return {
        "beacon": "先导信标",
        "mine": "算力矿场",
        "drill": "演武靶场",
        "fortress": "终枢要塞",
    }.get(role, "知识节点")


def _truncate(text: str, limit: int = 120) -> str:
    clean = " ".join(str(text).split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _dedupe_options(correct_text: str, distractors: list[str], seed: int, lang: str = "zh") -> tuple[list[str], int]:
    """Build 4 strictly distinct options and place correct_text deterministically."""
    clean_correct = _truncate(correct_text, 140)
    seen = {clean_correct.casefold()}
    chosen_distractors: list[str] = []
    fallbacks = (
        [
            "Used only for static archival storage without participating in the core mechanism",
            "Replaces every upstream representation and downstream verification step unconditionally",
            "Randomly discards structural constraints to force zero computational overhead",
            "Reverses the core causal relationship stated in the course material",
        ]
        if normalize_lang(lang) == "en"
        else [
            "仅用于静态数据归档，不参与核心机制与推理流程",
            "在任何场景下均完全替代上游表征与下游验证步骤",
            "通过随机丢弃全部核心结构来换取零计算开销",
            "与本课程所述原理相反，属于常见概念混淆表述",
        ]
    )
    for cand in distractors + fallbacks:
        c = _truncate(cand, 140)
        if c and c.casefold() not in seen:
            seen.add(c.casefold())
            chosen_distractors.append(c)
        if len(chosen_distractors) == 3:
            break
    correct_idx = seed % 4
    options = list(chosen_distractors)
    options.insert(correct_idx, clean_correct)
    return options, correct_idx


def _compile_node_questions(
    node_id: str,
    item: dict[str, Any],
    siblings: list[dict[str, Any]],
    index_seed: int,
    lang: str = "zh",
) -> list[dict[str, Any]]:
    eff = normalize_lang(lang)
    is_en = eff == "en"
    term = str(item["term"]).strip()
    definition = str(item["definition"]).strip()
    source_ref = str(item.get("source_ref") or ("Course Material" if is_en else "课程资料")).strip()
    questions: list[dict[str, Any]] = []

    # Question 1: reuse verified exam_question in requested language if present!
    exam_q = item.get("exam_question")
    lang_key = "en" if is_en else "zh"
    if isinstance(exam_q, dict) and isinstance(exam_q.get(lang_key), dict):
        wq = exam_q[lang_key]
        raw_opts = [str(o).strip() for o in (wq.get("options") or []) if str(o).strip()]
        c_idx = int(exam_q.get("correct_index", 0))
        if len(raw_opts) >= 3 and 0 <= c_idx < len(raw_opts):
            if len(raw_opts) == 3:
                pad_cand = (
                    "None of the three statements above aligns with the course material"
                    if is_en
                    else "以上三项均与课程原始表述完全无关"
                )
                if pad_cand.casefold() in {o.casefold() for o in raw_opts}:
                    pad_cand = (
                        f"None of the options captures the core mechanism of {term}"
                        if is_en
                        else f"上述说法均未体现「{term}」的核心要点"
                    )
                raw_opts.append(pad_cand)
            questions.append({
                "id": f"{node_id}-q1",
                "difficulty": "medium",
                "prompt": str(
                    wq.get("prompt")
                    or (f"Which statement most accurately characterizes '{term}'?" if is_en else f"关于「{term}」，以下哪项表述最准确？")
                ).strip(),
                "options": raw_opts[:4],
                "correct": c_idx,
                "hint": str(
                    wq.get("hint")
                    or (f"Review how {term} is defined in the source passage." if is_en else f"回顾「{term}」在原文中的核心界定。")
                ).strip(),
                "explanation": str(
                    wq.get("explanation")
                    or (f"According to {source_ref}, {term}: {definition}" if is_en else f"依据 {source_ref}，{term}：{definition}")
                ).strip(),
            })

    sibling_defs = [str(s["definition"]).strip() for s in siblings if str(s["term"]).strip() != term]
    sibling_terms = [str(s["term"]).strip() for s in siblings if str(s["term"]).strip() != term]

    if not questions:
        opts1, corr1 = _dedupe_options(definition, sibling_defs, index_seed, eff)
        questions.append({
            "id": f"{node_id}-q1",
            "difficulty": "easy",
            "prompt": (
                f"According to the course material, which statement most accurately defines '{term}'?"
                if is_en
                else f"根据课程资料，对核心概念「{term}」最准确的表述是哪一项？"
            ),
            "options": opts1,
            "correct": corr1,
            "hint": (
                f"Focus on the defining function or condition of '{term}' and rule out sibling concepts."
                if is_en
                else f"先定位「{term}」最本质的功能或定义关键词，排除属于其他概念的描述。"
            ),
            "explanation": (
                f"Source ({source_ref}) states for {term}: {definition}"
                if is_en
                else f"原文（{source_ref}）指出，{term}：{definition}"
            ),
        })

    # Question 2: reverse recognition / application distinction question
    if sibling_terms:
        opts2, corr2 = _dedupe_options(
            term,
            sibling_terms,
            index_seed + 1,
            eff,
        )
        prompt2 = (
            f"A concept in the course notes is described as: \"{_truncate(definition, 120)}\". Which core concept does this describe?"
            if is_en
            else f"某知识点在课程资料中被描述为：「{_truncate(definition, 120)}」。这一描述对应哪一个核心概念？"
        )
        hint2 = (
            f"Identify the key mechanism words and contrast them against {sibling_terms[0]}."
            if is_en
            else f"抓住描述中的关键机制词，与同章节其他概念（如 {sibling_terms[0]}）加以区分。"
        )
    else:
        example_text = str(
            item.get("example")
            or (f"Apply '{term}' within its valid assumptions to analyze the problem" if is_en else f"在实际课程应用中准确运用「{term}」解决对应问题")
        ).strip()
        opts2, corr2 = _dedupe_options(
            f"Grounded application of {term}: {_truncate(example_text, 90)}"
            if is_en
            else f"围绕「{term}」的界定：{_truncate(example_text, 90)}",
            (
                [
                    f"Ignore every precondition of {term} and apply unrelated formulas blindly",
                    f"Assume {term} has zero connection to any other concept in the course",
                    f"Treat {term} as an unconditional identity regardless of domain bounds",
                ]
                if is_en
                else [
                    f"完全忽略「{term}」的前提条件，直接套用无关结论",
                    f"认为「{term}」仅在理论中存在、与课程其余概念毫无关联",
                    f"将「{term}」简化为无条件成立的绝对恒等式",
                ]
            ),
            index_seed + 1,
            eff,
        )
        prompt2 = (
            f"When applying '{term}', which judgment best aligns with the course material ({source_ref})?"
            if is_en
            else f"在理解与应用「{term}」时，以下哪项判断最符合课程资料（{source_ref}）的要求？"
        )
        hint2 = (
            f"Check both the core definition and application boundary of '{term}'."
            if is_en
            else f"结合「{term}」的核心定义与典型应用语境进行辨析。"
        )

    questions.append({
        "id": f"{node_id}-q2",
        "difficulty": "medium",
        "prompt": prompt2,
        "options": opts2,
        "correct": corr2,
        "hint": hint2,
        "explanation": (
            f"This corresponds directly to '{term}' ({source_ref}): {_truncate(definition, 140)}"
            if is_en
            else f"该描述精准对应「{term}」（出处：{source_ref}）：{_truncate(definition, 140)}"
        ),
    })
    return questions


def build_campaign_from_materials(
    conn: Connection,
    material_ids: list[str],
    faction_id: str,
    course_title: str | None = None,
    *,
    lang: str = "zh",
) -> dict[str, Any]:
    """Compile extracted KnowledgeItems from uploaded SQLite materials into a full Noesis campaign."""
    eff = normalize_lang(lang)
    is_en = eff == "en"
    if not material_ids:
        raise NoesisError(422, _t(eff, "请至少选择一份已上传的课程资料（material_ids）。", "Select at least one uploaded course material (material_ids)."))
    if faction_id not in FACTIONS:
        raise NoesisError(422, _t(eff, f"未知阵营：{faction_id}", f"Unknown faction: {faction_id}"))

    unique_ids = list(dict.fromkeys(material_ids))
    placeholders = ",".join("?" for _ in unique_ids)
    rows = conn.execute(
        f"SELECT id, original_name, result_json FROM materials WHERE id IN ({placeholders})",
        unique_ids,
    ).fetchall()
    by_id = {row["id"]: row for row in rows}
    missing = [mid for mid in unique_ids if mid not in by_id]
    if missing:
        raise NoesisError(404, _t(eff, f"找不到指定资料：{', '.join(missing)}", f"Materials not found: {', '.join(missing)}"))

    material_buckets: list[tuple[str, list[dict[str, Any]]]] = []
    seen_keys: set[str] = set()
    for mid in unique_ids:
        row = by_id[mid]
        if not row["result_json"]:
            raise NoesisError(409, _t(eff, f"资料 {row['original_name']} 尚未完成知识点提取，请稍后再试。", f"Material {row['original_name']} is still being analyzed. Try again shortly."))
        parsed = json.loads(row["result_json"])
        raw_items = parsed.get("knowledge") or []
        # The general upload service may already have a reviewed bilingual exam sheet.
        # Reuse that wording; translate only missing teaching text, preserving the original citation.
        valid_items = [it for it in raw_items if isinstance(it, dict) and it.get("term") and it.get("definition")]
        if any(not accepts(it.get(key), eff) for it in valid_items for key in ("term", "definition", "example")):
            try:
                translated = asyncio.run(localized_items([KnowledgeItem.model_validate(it) for it in valid_items], eff))
            except (LanguageError, ValidationError):
                raise NoesisError(422, _t(eff,
                    "这份旧资料缺少完整译文。请在游戏的课程导入面板上传源文件，选择中文重新生成。",
                    "This saved material has no verified English edition. Import the source file in the game and choose English.",
                )) from None
            valid_items = [entry.model_dump() for entry in translated]
        bucket: list[dict[str, Any]] = []
        for it in valid_items:
            dedupe_key = str(it["term"]).strip().casefold()
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)
            enriched = dict(it)
            enriched["_material_name"] = row["original_name"]
            bucket.append(enriched)
        if bucket:
            material_buckets.append((row["original_name"], bucket))

    all_items = [it for _, b in material_buckets for it in b]
    if not all_items:
        raise NoesisError(422, _t(eff, "所选资料中没有可用的结构化知识点。", "The selected materials contain no usable structured concepts."))

    # Cluster into up to 8 chapters (4-10 nodes per chapter when possible; 1-2 chapters for small files)
    raw_clusters: list[tuple[str, list[dict[str, Any]]]] = []
    for mat_name, items in material_buckets:
        stem = re.sub(r"\.[^.]+$", "", mat_name).strip() or mat_name
        if len(items) <= 10:
            raw_clusters.append((stem, items))
        else:
            chunk_size = 6 if len(items) <= 24 else max(6, math.ceil(len(items) / 8))
            chunk_size = min(10, chunk_size)
            for part_idx, start in enumerate(range(0, len(items), chunk_size), start=1):
                sub = items[start : start + chunk_size]
                label = (f"{stem} Part {part_idx}" if is_en else f"{stem} 区块 {part_idx}") if len(items) > chunk_size else stem
                raw_clusters.append((label, sub))

    # Merge tiny trailing chunk (<3 items) into previous if >1 cluster and prev <=7
    if len(raw_clusters) > 1 and len(raw_clusters[-1][1]) < 3 and len(raw_clusters[-2][1]) <= 7:
        prev_title, prev_items = raw_clusters[-2]
        raw_clusters[-2] = (prev_title, prev_items + raw_clusters[-1][1])
        raw_clusters.pop()

    # Cap at 8 chapters cleanly
    if len(raw_clusters) > 8:
        kept = raw_clusters[:8]
        overflow = [it for _, grp in raw_clusters[8:] for it in grp]
        kept[-1] = (kept[-1][0], (kept[-1][1] + overflow)[:10])
        raw_clusters = kept

    boss_cycle = ["cipher", "arbiter_boss", "architect"]
    chapters: list[dict[str, Any]] = []
    total_ch = len(raw_clusters)

    for ch_idx, (ch_title, items) in enumerate(raw_clusters, start=1):
        ch_id = f"up-ch-{ch_idx}"
        angle = ((ch_idx - 1) / max(1, total_ch)) * math.pi * 2 - math.pi * 0.72
        pos3d = [
            round(math.cos(angle) * 6.0, 2),
            0.3 if ch_idx % 2 == 1 else 0.8,
            round(math.sin(angle) * 4.4, 2),
        ]
        roles = _assign_roles(len(items))
        coords = _layout_meso_nodes(len(items))
        node_ids = [f"{ch_id}-n{i + 1}" for i in range(len(items))]

        nodes: list[dict[str, Any]] = []
        for idx, item in enumerate(items):
            nid = node_ids[idx]
            role = roles[idx]
            term = str(item["term"]).strip()
            definition = str(item["definition"]).strip()
            archetype = infer_archetype(term, definition, item.get("knowledge_type"), eff)
            siblings = [s for s in items if s is not item]
            if len(siblings) < 3:
                siblings = siblings + [s for s in all_items if s is not item and s not in siblings]

            # Build clean DAG prereqs
            if idx == 0 or (idx == 1 and role == "beacon"):
                prereq: list[str] = []
            elif role == "fortress":
                prereq = [node_ids[idx - 1]] if idx >= 1 else []
                if idx >= 2:
                    prereq = [node_ids[idx - 2], node_ids[idx - 1]]
            elif idx == 2 and roles[0] == "beacon":
                prereq = [node_ids[0]]
            elif idx == 3 and len(roles) > 1 and roles[1] == "beacon":
                prereq = [node_ids[1]]
            else:
                prereq = [node_ids[max(0, idx - 2)], node_ids[idx - 1]] if idx >= 2 else [node_ids[idx - 1]]
            prereq = list(dict.fromkeys(prereq))

            peer_term = str(siblings[0]["term"]).strip() if siblings else ("a related term" if is_en else "相近术语")
            source_label = f"{item['_material_name']} — {item.get('source_ref') or ('Main text' if is_en else '正文')}"
            if item.get("page"):
                source_label += f" (p.{item['page']})"

            evidence = str(item.get("evidence") or "").strip()
            if not accepts(evidence, eff):
                evidence = ""  # Source-language evidence remains available in the original material.
            core_text = definition if not evidence or evidence in definition else (f"{definition} (Source evidence: {evidence})" if is_en else f"{definition}（原文要点：{evidence}）")
            example_text = str(item.get("example") or "").strip() or (
                f"While reviewing {ch_title}, use the scenario in {source_label} to check that you can explain it precisely with {term}."
                if is_en else
                f"在复习「{ch_title}」时，可结合 {source_label} 中的场景检验能否用「{term}」准确解释现象并完成辨析。"
            )
            intuition_text = (
                f"Beginner anchor: think of {term} as the hub this section uses to solve its core problem: {_truncate(definition, 95)}"
                if is_en else
                f"零基础抓手：可以把「{term}」理解为本节处理对应问题的核心枢纽——{_truncate(definition, 95)}"
            )
            pitfall_text = (
                f"Exam trap: do not confuse {term} with {peer_term}; check the defining condition and valid scope before answering."
                if is_en else
                f"考场易混点：切勿将「{term}」与同课程中的「{peer_term}」混为一谈，答题时务必先核对其适用边界与核心定义。"
            )

            questions = _compile_node_questions(nid, item, siblings, ch_idx * 17 + idx, eff)
            nodes.append({
                "id": nid,
                "code": f"S{ch_idx}-{idx + 1:02d}",
                "chapter_id": ch_id,
                "name": f"{_truncate(term, 22 if is_en else 14)}{_facility_suffix(role, eff)}",
                "topic": term,
                "archetype": archetype,
                "role": role,
                "prereq": prereq,
                "pos2d": coords[idx],
                "manual": {
                    "intuition": intuition_text,
                    "core": core_text,
                    "example": example_text,
                    "pitfall": pitfall_text,
                    "source": source_label,
                },
                "questions": questions,
            })

        topics_preview = (", " if is_en else "、").join(n["topic"] for n in nodes[:4])
        chapters.append({
            "id": ch_id,
            "index": ch_idx,
            "code": f"SECTOR {ch_idx:02d}",
            "name": f"Sector {ch_idx}: {ch_title}" if is_en else f"第 {ch_idx} 星域：{ch_title}",
            "subtitle": f"Key concepts: {topics_preview}" if is_en else f"核心考点：{topics_preview}",
            "discipline": "Compiled Course Sector" if is_en else "上传课程编译星域",
            "boss_id": boss_cycle[(ch_idx - 1) % len(boss_cycle)],
            "boss_hp": min(22, 10 + (ch_idx - 1) * 2),
            "pos3d": pos3d,
            "prereq_chapters": [f"up-ch-{ch_idx - 1}"] if ch_idx > 1 else [],
            "nodes": nodes,
        })

    resolved_title = (course_title or "").strip()
    if not resolved_title:
        first_name = re.sub(r"\.[^.]+$", "", material_buckets[0][0]).strip()
        if is_en:
            resolved_title = f"{first_name} Campaign" if len(material_buckets) == 1 else f"{first_name} + {len(material_buckets) - 1} more sources"
        else:
            resolved_title = f"{first_name} 智域战役" if len(material_buckets) == 1 else f"{first_name} 等 {len(material_buckets)} 份资料联合星图"

    return create_campaign(
        faction_id=faction_id,
        chapters=chapters,
        course_title=resolved_title,
        course_source="uploaded",
        material_ids=unique_ids,
        content_lang=eff,
    )


# =============================================================================
# CAMPAIGN INITIALIZATION & ANTI-COLLAPSE STATS
# =============================================================================

def _make_rift_entry(chapter_id: str, node: dict[str, Any], question: dict[str, Any],
                     *, origin: str = "incorrect") -> dict[str, Any]:
    return {
        "id": f"rift-{node['id']}-{question['id']}",
        "node_id": node["id"],
        "chapter_id": chapter_id,
        "question_id": question["id"],
        "topic": node["topic"],
        "origin": origin,
        "missed_at": _now_iso() if origin == "incorrect" else None,
    }


def _record_weakness_rift(state: dict[str, Any], chapter_id: str, node: dict[str, Any], question: dict[str, Any]) -> bool:
    """Record a missed question into weakness_rifts (deduplicated by node_id + question_id)."""
    rifts = state["weakness_rifts"]
    for existing in rifts:
        if existing["node_id"] == node["id"] and existing["question_id"] == question["id"]:
            existing["origin"] = "incorrect"
            existing["missed_at"] = _now_iso()
            return False
    rifts.append(_make_rift_entry(chapter_id, node, question))
    return True


def create_campaign(
    faction_id: str,
    chapters: list[dict[str, Any]] | None = None,
    course_title: str | None = None,
    *,
    course_source: str = "builtin",
    material_ids: list[str] | None = None,
    content_lang: str = "zh",
) -> dict[str, Any]:
    """Create initial campaign state with genuine faction-specific starting advantages & rules."""
    lang = normalize_lang(content_lang)
    if faction_id not in FACTIONS:
        raise NoesisError(422, _t(lang, f"无效阵营 ID：{faction_id}。", f"Unknown faction: {faction_id}."))

    resolved_chapters = deepcopy(chapters) if chapters is not None else get_builtin_chapters(lang)
    if not resolved_chapters:
        raise NoesisError(422, _t(lang, "战役至少需要包含 1 个章节。", "A campaign needs at least one chapter."))

    resolved_title = (course_title or "").strip() or _t(lang, DEFAULT_COURSE_TITLE, DEFAULT_COURSE_TITLE_EN)

    node_progress: dict[str, dict[str, Any]] = {}
    chapter_status: dict[str, str] = {}
    for idx, ch in enumerate(resolved_chapters):
        chapter_status[ch["id"]] = "active" if idx == 0 else "locked"
        for nd in ch["nodes"]:
            node_progress[nd["id"]] = {
                "mastery": 0,
                "comprehended": False,
                "cleared": False,
                "attempts": 0,
                "correct": 0,
                "mine_harvests": 0,
            }

    weakness_rifts: list[dict[str, Any]] = []
    highlighted_nodes: list[str] = []

    first_ch = resolved_chapters[0]
    if faction_id == "lumina":
        # Preview flow: Ch 1 unlocked, 100 credits, Ch 1 beacons highlighted
        credits = 100
        highlighted_nodes = [nd["id"] for nd in first_ch["nodes"] if nd["role"] == "beacon"]
    elif faction_id == "axiom":
        # Study flow: Ch 1 unlocked, 120 credits, Ch 1 Node 1 starts at Lv.1 mastery
        credits = 120
        if first_ch["nodes"]:
            first_nd = first_ch["nodes"][0]
            node_progress[first_nd["id"]]["mastery"] = 1
            node_progress[first_nd["id"]]["comprehended"] = True
            node_progress[first_nd["id"]]["cleared"] = True
            highlighted_nodes = [
                nd["id"] for nd in first_ch["nodes"]
                if is_formula_or_mechanism(nd["archetype"])
            ][:2]
    else:
        # Arbiter review flow: Ch 1 & Ch 2 unlocked, 120 credits, 2 pre-seeded Weakness Rifts from Ch 1
        credits = 120
        if len(resolved_chapters) >= 2:
            chapter_status[resolved_chapters[1]["id"]] = "active"
        for nd in first_ch["nodes"][:2]:
            if nd["questions"]:
                weakness_rifts.append(_make_rift_entry(first_ch["id"], nd, nd["questions"][0], origin="starter"))
                highlighted_nodes.append(nd["id"])

    return {
        "faction_id": faction_id,
        "course_title": resolved_title,
        "course_source": course_source,
        "generation_mode": "built_in" if course_source == "builtin" else "offline",
        "review_status": "original" if course_source == "builtin" else "legacy_unreviewed",
        "authoring_profile": None,
        "warnings": [],
        "omissions": [],
        "tool_calls": [],
        "source_manifest": [],
        "content_lang": lang,
        "lang": lang,
        "material_ids": list(material_ids or []),
        "chapters": resolved_chapters,
        "chapter_status": chapter_status,
        "captured_chapters": [],
        "rival_invasions": [],
        "node_progress": node_progress,
        "highlighted_nodes": highlighted_nodes,
        "credits": credits,
        "reputation": 0,
        "unlocked_allies": [],
        "equipped_ally": None,
        "weakness_rifts": weakness_rifts,
        "active_battle": None,
        "last_battle_summary": None,
        "stats_log": {
            "battles_won": 0,
            "battles_lost": 0,
            "total_answers": 0,
            "correct_answers": 0,
            "rifts_cleared": 0,
            "mines_harvested": 0,
            "comprehended_count": 1 if faction_id == "axiom" else 0,
            "invasions_repelled": 0,
        },
        "created_at": _now_iso(),
    }


def switch_language(state: dict[str, Any], lang: str) -> None:
    """Change display text without recreating progress, rerolling questions or advancing a turn."""
    lang = normalize_lang(lang)
    previous = normalize_lang(state.get("content_lang"))
    if lang != previous and state.get("course_source", "builtin") == "builtin":
        state["chapters"] = get_builtin_chapters(lang)
        if state["course_title"] in (DEFAULT_COURSE_TITLE, DEFAULT_COURSE_TITLE_EN):
            state["course_title"] = _t(lang, DEFAULT_COURSE_TITLE, DEFAULT_COURSE_TITLE_EN)
        state["content_lang"] = lang
    state["lang"] = lang
    # Older uploaded saves can keep the source language while localizing every game control.
    for rift in state["weakness_rifts"]:
        _, node = _find_chapter_and_node(state, rift["chapter_id"], rift["node_id"])
        rift["topic"] = node["topic"]
    for battle in (state.get("active_battle"), state.get("settled_battle")):
        if not battle:
            continue
        ch, target = _find_chapter_and_node(state, battle["chapter_id"], battle["node_id"])
        battle["enemy"] = _enemy_profile(ch, target, battle["mode"], battle["is_boss"], lang)
        # Reuse the saved intent: a phase change can schedule an attack outside the usual cycle.
        battle["enemy_intent"] = _localize_intent(battle["enemy_intent"], lang)
        if battle.get("insight_hint"):
            _, node = _find_node_anywhere(state, battle["current_question_node_id"])
            question = _find_question(node, battle["current_question_id"], lang)
            battle["insight_hint"] = _insight_text(question, node, lang)
        if battle.get("passive_note"):
            battle["passive_note"] = _t(lang, "先知护盾已激活（+3 护盾）", "Foresight Shield grants 3 shield.")


def compute_stats(state: dict[str, Any]) -> dict[str, Any]:
    """Anti-collapse bounded player stat calculator.

    - Mastery per node strictly capped at 0..3.
    - atk strictly clamped in 2..6: base_atk + min(2, mastered_nodes // 3) + ally_bonus_atk
    - max_hp strictly clamped in 12..20: base_hp + captured_chapters + ally_bonus_hp
    """
    faction = FACTIONS[state["faction_id"]]
    progress = state["node_progress"]

    total_nodes = max(1, len(progress))
    mastery_sum = 0
    mastered_nodes = 0
    full_mastery_nodes = 0
    comprehended_nodes = 0
    for p in progress.values():
        m = max(0, min(3, int(p.get("mastery", 0))))
        p["mastery"] = m
        mastery_sum += m
        if m >= 1:
            mastered_nodes += 1
        if m >= 3:
            full_mastery_nodes += 1
        if p.get("comprehended"):
            comprehended_nodes += 1

    ally_id = state.get("equipped_ally")
    ally = ALLIES.get(ally_id) if ally_id else None
    ally_bonus_atk = int(ally["bonus_atk"]) if ally else 0
    ally_bonus_hp = int(ally["bonus_hp"]) if ally else 0

    captured_count = len(state.get("captured_chapters", []))
    raw_atk = int(faction["base_atk"]) + min(2, mastered_nodes // 3) + ally_bonus_atk
    raw_hp = int(faction["base_hp"]) + captured_count + ally_bonus_hp

    atk = max(2, min(6, raw_atk))
    max_hp = max(12, min(20, raw_hp))

    log = state["stats_log"]
    total_ans = int(log.get("total_answers", 0))
    corr_ans = int(log.get("correct_answers", 0))
    accuracy_pct = round((corr_ans / total_ans) * 100, 1) if total_ans > 0 else 100.0
    overall_mastery_pct = round((mastery_sum / (total_nodes * 3)) * 100, 1)

    return {
        "atk": atk,
        "max_hp": max_hp,
        "base_atk": int(faction["base_atk"]),
        "base_hp": int(faction["base_hp"]),
        "mastery_atk_bonus": min(2, mastered_nodes // 3),
        "ally_bonus_atk": ally_bonus_atk,
        "ally_bonus_hp": ally_bonus_hp,
        "mastered_nodes": mastered_nodes,
        "full_mastery_nodes": full_mastery_nodes,
        "comprehended_nodes": comprehended_nodes,
        "total_nodes": total_nodes,
        "captured_chapters": captured_count,
        "total_chapters": len(state["chapters"]),
        "overall_mastery_pct": overall_mastery_pct,
        "accuracy_pct": accuracy_pct,
    }


def _is_node_unlocked(state: dict[str, Any], chapter: dict[str, Any], node: dict[str, Any]) -> bool:
    ch_status = state["chapter_status"].get(chapter["id"], "locked")
    if ch_status == "locked":
        return False
    # Arbiter (review sprint) can jump into any node inside unlocked sectors immediately
    if state["faction_id"] == "arbiter":
        return True
    prereqs = node.get("prereq") or []
    if not prereqs:
        return True
    progress = state["node_progress"]
    for pid in prereqs:
        p = progress.get(pid)
        if not p:
            continue
        if not (p.get("comprehended") or p.get("mastery", 0) >= 1 or p.get("cleared")):
            return False
    return True


def _ensure_node_unlocked(state: dict[str, Any], chapter: dict[str, Any], node: dict[str, Any]) -> None:
    if not _is_node_unlocked(state, chapter, node):
        raise NoesisError(409, _t(_eff_lang(state), f"节点「{node['name']}」尚未解锁，请先研读或通关前置节点。", f"Study or clear the prerequisites to unlock {node['name']}."))


def _rift_origin(rift: dict[str, Any]) -> str:
    origin = rift.get("origin")
    return origin if origin in {"starter", "incorrect", "legacy"} else "legacy"


def next_recommendation(state: dict[str, Any]) -> dict[str, Any] | None:
    """Explain one available next step from recorded errors and the current study goal."""
    lang = _eff_lang(state)
    ranked_rifts = sorted(state["weakness_rifts"], key=lambda r: {
        "incorrect": 0, "legacy": 1, "starter": 2,
    }[_rift_origin(r)])
    for rift in ranked_rifts:
        try:
            chapter, node = _find_chapter_and_node(state, rift["chapter_id"], rift["node_id"])
            question = _find_question(node, rift["question_id"], lang)
        except NoesisError:
            continue
        origin = _rift_origin(rift)
        reasons = {
            "incorrect": _t(lang, "这道题有实际答错记录，先结合课程笔记复习。", "You answered this question incorrectly. Review its course notes first."),
            "starter": _t(lang, "这是复习学派的起始练习，用于检查本次准备情况。", "This is starter revision practice. Use it to check your preparation."),
            "legacy": _t(lang, "这是历史复习项，旧存档未记录加入原因。", "This is a saved review item. The older save did not record why it was added."),
        }
        return {"action": "review", "chapter_id": chapter["id"], "node_id": node["id"],
                "question_id": question["id"], "rift_id": rift["id"], "origin": origin,
                "reason": reasons[origin]}

    candidates = [(ch, node) for ch in state["chapters"] for node in ch["nodes"]
                  if _is_node_unlocked(state, ch, node) and node.get("questions")]
    if not candidates:
        return None
    progress = state["node_progress"]
    faction_id = state["faction_id"]
    if faction_id == "lumina":
        candidates.sort(key=lambda pair: (bool(progress[pair[1]["id"]]["comprehended"]),
                                           pair[1]["role"] != "beacon", progress[pair[1]["id"]]["attempts"]))
        ch, node = candidates[0]
        action = "train" if progress[node["id"]]["comprehended"] else "read"
        reason = (_t(lang, "先阅读尚未浏览的基础笔记，再用一道题检查理解。", "Read the foundation notes you have not viewed, then check your understanding with a question.")
                  if action == "read" else _t(lang, "该节点已开放练习，现在用一道题检查理解。", "This node is ready for practice. Try a question to check your understanding."))
    elif faction_id == "axiom":
        candidates.sort(key=lambda pair: (progress[pair[1]["id"]]["mastery"] >= 2,
                                           not is_formula_or_mechanism(pair[1]["archetype"]),
                                           progress[pair[1]["id"]]["attempts"]))
        ch, node = candidates[0]
        action = "train"
        reason = _t(lang, "按精学目标练习方法或机制，并对照笔记检查推理步骤。", "Practise the method or mechanism and check your reasoning against the notes.")
    else:
        candidates.sort(key=lambda pair: progress[pair[1]["id"]]["attempts"])
        ch, node = candidates[0]
        action = "train"
        reason = _t(lang, "当前没有待处理的复习项，优先检查尝试较少的知识点。", "There are no pending review items. Check a topic with fewer recorded attempts.")
    return {"action": action, "chapter_id": ch["id"], "node_id": node["id"],
            "question_id": None if action == "read" else node["questions"][0]["id"],
            "rift_id": None, "origin": "goal", "reason": reason}


def learning_statistics(state: dict[str, Any]) -> dict[str, Any]:
    """Recorded answer attempts are separate from purchased or gifted game levels."""
    log = state.get("stats_log") or {}
    total = max(0, int(log.get("total_answers", 0)))
    correct = max(0, min(total, int(log.get("correct_answers", 0))))
    return {"total_answers": total, "correct_answers": correct, "incorrect_answers": total - correct,
            "attempt_accuracy_pct": round(100 * correct / total, 1) if total else None}


# =============================================================================
# DYNAMIC FACTION QUEST GENERATOR
# =============================================================================

def compute_quests(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return 3 contextual quests tailored to the player's active faction."""
    lang = _eff_lang(state)
    faction_id = state["faction_id"]
    progress = state["node_progress"]
    active_chapters = [
        ch for ch in state["chapters"]
        if state["chapter_status"].get(ch["id"]) == "active"
    ]
    focus_ch = active_chapters[0] if active_chapters else state["chapters"][0]
    captured_count = len(state["captured_chapters"])
    rifts_count = len(state["weakness_rifts"])
    rifts_cleared = int(state["stats_log"].get("rifts_cleared", 0))
    comprehended_in_ch = sum(1 for nd in focus_ch["nodes"] if progress[nd["id"]]["comprehended"])
    trained_lv2 = sum(1 for p in progress.values() if p["mastery"] >= 2)
    trained_lv3 = sum(1 for p in progress.values() if p["mastery"] >= 3)
    beacons_in_ch = [nd for nd in focus_ch["nodes"] if nd["role"] == "beacon"]
    beacons_done = sum(1 for nd in beacons_in_ch if progress[nd["id"]]["comprehended"])

    if faction_id == "lumina":
        beacon_target = max(1, len(beacons_in_ch))
        return [
            {
                "id": "q-lumina-prestudy",
                "tag": _t(lang, "预习先导", "Preview"),
                "title": _t(lang, f"点亮 {focus_ch['code']} 预习信标", f"Light the beacons in {focus_ch['code']}"),
                "desc": _t(lang, f"在「{focus_ch['name']}」完成 {beacon_target} 座先导信标的四段式精读，解锁中枢路线。", f"Study all {beacon_target} beacons in {focus_ch['name']} to open the route to the hub."),
                "current": min(beacons_done, beacon_target),
                "target": beacon_target,
                "completed": beacons_done >= beacon_target,
                "reward": _t(lang, "+25 算力 / 座", "25 credits per beacon"),
            },
            {
                "id": "q-lumina-overview",
                "tag": _t(lang, "知识全图", "Field Study"),
                "title": _t(lang, f"建立 {focus_ch['code']} 直觉框架", f"Survey {focus_ch['code']}"),
                "desc": _t(lang, f"完成当前星域至少 {min(4, len(focus_ch['nodes']))} 个节点的四段精读，触发先知护盾优势。", f"Read the field manual at {min(4, len(focus_ch['nodes']))} nodes in this sector."),
                "current": min(comprehended_in_ch, min(4, len(focus_ch["nodes"]))),
                "target": min(4, len(focus_ch["nodes"])),
                "completed": comprehended_in_ch >= min(4, len(focus_ch["nodes"])),
                "reward": _t(lang, "首战 +3 先知护盾", "3 shield on first contact"),
            },
            {
                "id": "q-lumina-fortress",
                "tag": _t(lang, "星域攻略", "Sector Assault"),
                "title": _t(lang, f"攻克 {focus_ch['code']} 章节要塞", f"Capture the fortress in {focus_ch['code']}"),
                "desc": _t(lang, "善用『全知透视』排除错项并击败章节 Boss，开启下一星域航道。", "Use Omni-Insight to eliminate an option. Defeat the boss to open the next sector."),
                "current": min(captured_count, focus_ch["index"]),
                "target": focus_ch["index"],
                "completed": state["chapter_status"].get(focus_ch["id"]) == "captured",
                "reward": _t(lang, "+90 算力 & Max HP +1", "90 credits and +1 max HP"),
            },
        ]

    if faction_id == "axiom":
        training_target = min(3, len(progress))
        has_mine = any(node["role"] == "mine" for chapter in state["chapters"] for node in chapter["nodes"])
        return [
            {
                "id": "q-axiom-mastery",
                "tag": _t(lang, "体系精研", "Training"),
                "title": _t(lang, "推演精炼至 Lv.2", f"Train {training_target} nodes to Level 2"),
                "desc": _t(lang, f"通过演武训练将 {training_target} 个核心知识点提升至 Lv.2，推进节点等级。", f"Train at {training_target} nodes until each reaches Level 2."),
                "current": min(trained_lv2, training_target),
                "target": training_target,
                "completed": trained_lv2 >= training_target,
                "reward": _t(lang, "ATK 成长 +1", "Attack growth +1"),
            },
            {
                "id": "q-axiom-ally",
                "tag": _t(lang, "阵列扩编", "Recruitment"),
                "title": _t(lang, "开采矿场并招募战术盟友" if has_mine else "答题积累算力并招募盟友", "Recruit a squadmate"),
                "desc": (_t(lang, "在算力矿场采集资源，通过 2 题招募试炼将至少 1 位盟友编入小队。", "Collect credits at a mine and answer both trial questions to recruit an ally.")
                         if has_mine else _t(lang, "答对训练题积累算力，通过 2 题招募试炼将至少 1 位盟友编入小队。", "Earn credits by answering training questions and pass both trial questions to recruit an ally.")),
                "current": min(len(state["unlocked_allies"]), 1),
                "target": 1,
                "completed": len(state["unlocked_allies"]) >= 1,
                "reward": _t(lang, "解锁盟友协战技", "Unlock ally assist"),
            },
            {
                "id": "q-axiom-overdrive",
                "tag": _t(lang, "定理破盾", "Shield Break"),
                "title": _t(lang, f"击破 {focus_ch['code']} 要塞防线", f"Break through {focus_ch['code']}"),
                "desc": _t(lang, "积蓄能量释放『定理超载』粉碎 Boss 护盾，占领当前星域。", "Build energy, then use Theorem Overdrive to break the boss’s shield and capture the sector."),
                "current": min(captured_count, focus_ch["index"]),
                "target": focus_ch["index"],
                "completed": state["chapter_status"].get(focus_ch["id"]) == "captured",
                "reward": _t(lang, "+90 算力 & 解锁新星域", "90 credits and access to a new sector"),
            },
        ]

    # Arbiter (review sprint)
    rift_target = max(2, rifts_cleared + rifts_count) if rifts_count > 0 else max(2, rifts_cleared)
    return [
        {
            "id": "q-arbiter-rifts",
            "tag": _t(lang, "斩魔冲刺", "Rift Hunt"),
            "title": _t(lang, "完成全部复习裂隙", "Complete every review rift"),
            "desc": _t(lang, "复习列表区分起始练习与实际错题，每次完成可获双倍声望。", "The review list distinguishes starter practice from recorded errors. Each cleared rift earns double reputation."),
            "current": rifts_cleared,
            "target": min(rift_target, rifts_cleared + max(0, rifts_count)),
            "completed": rifts_count == 0 and rifts_cleared >= 2,
            "reward": _t(lang, "双倍声望 +50 / 裂隙", "50 reputation per rift"),
        },
        {
            "id": "q-arbiter-lv3",
            "tag": _t(lang, "考场满级", "Mastery"),
            "title": _t(lang, "将核心考点推至 Lv.3 满级", "Master two nodes"),
            "desc": _t(lang, "将至少 2 个节点提升至游戏内 Lv.3 上限，继续用实际答题记录检查练习表现。", "Train at least two nodes to game Level 3 and use your recorded answers to check practice performance."),
            "current": min(trained_lv3, 2),
            "target": 2,
            "completed": trained_lv3 >= 2,
            "reward": _t(lang, "高连击暴击收割", "Combo critical strikes"),
        },
        {
            "id": "q-arbiter-sweep",
            "tag": _t(lang, "要塞肃清", "Fortress Sweep"),
            "title": _t(lang, f"速攻 {focus_ch['code']} 要塞或击退反扑", f"Take the fortress in {focus_ch['code']} or repel an invasion"),
            "desc": _t(lang, "以连击 2+ 必暴击与『逆熵处决』穿透击杀 Boss，稳固已占领星域。", "Build a combo of two for a critical hit. Use Entropy Execution to break through the boss’s defenses."),
            "current": captured_count,
            "target": max(1, min(2, len(state["chapters"]))),
            "completed": captured_count >= max(1, min(2, len(state["chapters"]))),
            "reward": _t(lang, "+90 算力 & +60 声望", "90 credits and 60 reputation"),
        },
    ]


# =============================================================================
# STRATEGIC ACTIONS (COMPREHEND / TRAIN / MINE / RIFT / RECRUIT / SQUAD / SWITCH)
# =============================================================================

def comprehend_node(state: dict[str, Any], chapter_id: str, node_id: str) -> dict[str, Any]:
    ch, nd = _find_chapter_and_node(state, chapter_id, node_id)
    _ensure_node_unlocked(state, ch, nd)
    prog = state["node_progress"][node_id]

    already = bool(prog["comprehended"])
    reward_credits = 0
    reward_rep = 0
    if not already:
        prog["comprehended"] = True
        state["stats_log"]["comprehended_count"] += 1
        reward_credits = 25 if state["faction_id"] == "lumina" else 15
        reward_rep = 15 if state["faction_id"] == "lumina" else 10
        state["credits"] += reward_credits
        state["reputation"] += reward_rep

    return {
        "node_id": node_id,
        "chapter_id": chapter_id,
        "already_comprehended": already,
        "reward_credits": reward_credits,
        "reward_reputation": reward_rep,
        "manual": deepcopy(nd["manual"]),
    }


def train_node(
    state: dict[str, Any],
    chapter_id: str,
    node_id: str,
    question_id: str | None = None,
    choice_index: int | None = None,
) -> dict[str, Any]:
    ch, nd = _find_chapter_and_node(state, chapter_id, node_id)
    _ensure_node_unlocked(state, ch, nd)
    prog = state["node_progress"][node_id]
    old_mastery = int(prog["mastery"])

    # Mode A: Answer-based drill training
    if choice_index is not None:
        q = _find_question(nd, question_id, _eff_lang(state))
        if not (0 <= choice_index < len(q["options"])):
            raise NoesisError(422, _t(_eff_lang(state), "选项索引超出范围（0..3）。", "Choose an option from 0 to 3."))
        state["last_answer"] = {"node_id": nd["id"], "question_id": q["id"]}
        prog["attempts"] += 1
        state["stats_log"]["total_answers"] += 1
        correct = choice_index == q["correct"]
        if correct:
            prog["correct"] += 1
            prog["comprehended"] = True
            state["stats_log"]["correct_answers"] += 1
            at_cap = old_mastery >= 3
            prog["mastery"] = min(3, old_mastery + 1)
            reward_credits = 20 if not at_cap else 10
            reward_rep = 15 if not at_cap else 5
            state["credits"] += reward_credits
            state["reputation"] += reward_rep
            return {
                "node_id": node_id,
                "chapter_id": chapter_id,
                "correct": True,
                "correct_index": q["correct"],
                "explanation": q["explanation"],
                "old_mastery": old_mastery,
                "new_mastery": prog["mastery"],
                "at_cap": at_cap,
                "reward_credits": reward_credits,
                "reward_reputation": reward_rep,
            }
        _record_weakness_rift(state, chapter_id, nd, q)
        return {
            "node_id": node_id,
            "chapter_id": chapter_id,
            "correct": False,
            "correct_index": q["correct"],
            "explanation": q["explanation"],
            "old_mastery": old_mastery,
            "new_mastery": old_mastery,
            "at_cap": old_mastery >= 3,
            "reward_credits": 0,
            "reward_reputation": 0,
            "rift_created": True,
        }

    # Mode B: Direct training drill (spends 20 credits unless Lv.0 & comprehended)
    if old_mastery >= 3:
        return {
            "node_id": node_id,
            "chapter_id": chapter_id,
            "correct": None,
            "old_mastery": 3,
            "new_mastery": 3,
            "at_cap": True,
            "credits_spent": 0,
            "message": _t(_eff_lang(state), "该节点已达 Lv.3 精通上限（防数值崩坏封顶）。", "This node has reached Level 3, the highest mastery level."),
        }

    cost = 0 if (old_mastery == 0 and prog["comprehended"]) else 20
    if state["credits"] < cost:
        raise NoesisError(400, _t(_eff_lang(state), f"算力点不足，直接演练需要 {cost} 算力（当前 {state['credits']}），可先答对题目或开采算力矿场。", f"Training costs {cost} credits. You have {state['credits']}. Earn credits by answering questions or visiting a mine."))
    state["credits"] -= cost
    prog["comprehended"] = True
    prog["mastery"] = min(3, old_mastery + 1)
    state["reputation"] += 10
    return {
        "node_id": node_id,
        "chapter_id": chapter_id,
        "correct": None,
        "old_mastery": old_mastery,
        "new_mastery": prog["mastery"],
        "at_cap": False,
        "credits_spent": cost,
        "reward_reputation": 10,
    }


def mine_node(
    state: dict[str, Any],
    chapter_id: str,
    node_id: str,
    question_id: str | None = None,
    choice_index: int | None = None,
) -> dict[str, Any]:
    ch, nd = _find_chapter_and_node(state, chapter_id, node_id)
    _ensure_node_unlocked(state, ch, nd)
    if nd["role"] != "mine":
        raise NoesisError(400, _t(_eff_lang(state), "请前往算力矿场开采资源。", f"Choose a mine to collect credits. The selected node is a {nd['role']}."))

    prog = state["node_progress"][node_id]
    mastery = int(prog["mastery"])
    correct: bool | None = None
    explanation: str | None = None
    correct_index: int | None = None

    if choice_index is not None:
        q = _find_question(nd, question_id, _eff_lang(state))
        if not (0 <= choice_index < len(q["options"])):
            raise NoesisError(422, _t(_eff_lang(state), "选项索引超出范围（0..3）。", "Choose an option from 0 to 3."))
        state["last_answer"] = {"node_id": nd["id"], "question_id": q["id"]}
        prog["attempts"] += 1
        state["stats_log"]["total_answers"] += 1
        correct = choice_index == q["correct"]
        correct_index = q["correct"]
        explanation = q["explanation"]
        if correct:
            prog["correct"] += 1
            prog["comprehended"] = True
            state["stats_log"]["correct_answers"] += 1
            yield_credits = 60 + mastery * 15
        else:
            _record_weakness_rift(state, chapter_id, nd, q)
            yield_credits = 15
    else:
        prog["comprehended"] = True
        yield_credits = 50 + mastery * 15

    prog["mine_harvests"] = int(prog.get("mine_harvests", 0)) + 1
    state["credits"] += yield_credits
    state["reputation"] += 10
    state["stats_log"]["mines_harvested"] += 1

    return {
        "node_id": node_id,
        "chapter_id": chapter_id,
        "correct": correct,
        "correct_index": correct_index,
        "explanation": explanation,
        "credits_gained": yield_credits,
        "total_credits": state["credits"],
        "harvest_count": prog["mine_harvests"],
    }


def clear_rift(
    state: dict[str, Any],
    rift_id: str | None = None,
    node_id: str | None = None,
    question_id: str | None = None,
    choice_index: int | None = None,
) -> dict[str, Any]:
    rifts = state["weakness_rifts"]
    target_idx: int | None = None
    for idx, r in enumerate(rifts):
        if rift_id and r["id"] == rift_id:
            target_idx = idx
            break
        if node_id and r["node_id"] == node_id and (question_id is None or r["question_id"] == question_id):
            target_idx = idx
            break
    if target_idx is None and rift_id is None and node_id is None and rifts:
        target_idx = 0
    if target_idx is None:
        raise NoesisError(404, _t(_eff_lang(state), "找不到指定的薄弱心魔裂隙。", "That weakness rift could not be found."))

    rift = rifts[target_idx]
    ch, nd = _find_chapter_and_node(state, rift["chapter_id"], rift["node_id"])
    q = _find_question(nd, question_id or rift["question_id"], _eff_lang(state))

    if choice_index is not None:
        if not (0 <= choice_index < len(q["options"])):
            raise NoesisError(422, _t(_eff_lang(state), "选项索引超出范围（0..3）。", "Choose an option from 0 to 3."))
        state["last_answer"] = {"node_id": nd["id"], "question_id": q["id"]}
        state["node_progress"][nd["id"]]["attempts"] += 1
        state["stats_log"]["total_answers"] += 1
        if choice_index != q["correct"]:
            _record_weakness_rift(state, ch["id"], nd, q)
            return {
                "cleared": False,
                "correct": False,
                "rift_id": rift["id"],
                "node_id": nd["id"],
                "correct_index": q["correct"],
                "explanation": q["explanation"],
                "remaining_rifts": len(rifts),
            }
        state["node_progress"][nd["id"]]["correct"] += 1
        state["stats_log"]["correct_answers"] += 1

    rifts.pop(target_idx)
    prog = state["node_progress"][nd["id"]]
    prog["comprehended"] = True
    prog["mastery"] = min(3, int(prog["mastery"]) + 1)

    base_rep = 25
    rep_gained = base_rep * 2 if state["faction_id"] == "arbiter" else base_rep
    credits_gained = 35
    state["credits"] += credits_gained
    state["reputation"] += rep_gained
    state["stats_log"]["rifts_cleared"] += 1

    return {
        "cleared": True,
        "correct": True if choice_index is not None else None,
        "rift_id": rift["id"],
        "node_id": nd["id"],
        "chapter_id": ch["id"],
        "correct_index": q["correct"],
        "explanation": q["explanation"],
        "credits_gained": credits_gained,
        "reputation_gained": rep_gained,
        "double_reputation": state["faction_id"] == "arbiter",
        "new_mastery": prog["mastery"],
        "remaining_rifts": len(rifts),
    }


def recruit_ally(state: dict[str, Any], ally_id: str, answers: list[int] | None = None) -> dict[str, Any]:
    ally = localize_ally(ALLIES[ally_id], _eff_lang(state)) if ally_id in ALLIES else None
    if ally is None:
        raise NoesisError(404, _t(_eff_lang(state), f"找不到可招募盟友：{ally_id}", f"Recruitable ally not found: {ally_id}"))
    if ally["faction_origin"] == state["faction_id"]:
        raise NoesisError(400, _t(_eff_lang(state), f"「{ally['name']}」已是你当前阵营的指挥官，请选择中立或跨阵营客座盟友。", f"{ally['name']} already leads your faction. Choose a neutral ally or a commander from another faction."))
    if ally_id in state["unlocked_allies"]:
        raise NoesisError(409, _t(_eff_lang(state), f"盟友「{ally['name']}」已在你的编队名单中。", f"{ally['name']} is already on your roster."))

    cost = int(ally["cost"])
    if state["credits"] < cost:
        raise NoesisError(400, _t(_eff_lang(state), f"招募「{ally['name']}」需要 {cost} 算力（当前仅 {state['credits']}）。", f"Recruiting {ally['name']} costs {cost} credits. You have {state['credits']}."))

    trial_results: list[dict[str, Any]] = []
    if answers is not None:
        trial_qs = ally["trial_questions"]
        if len(answers) != len(trial_qs):
            raise NoesisError(422, _t(_eff_lang(state), f"招募试炼需要提交 {len(trial_qs)} 道题的答案。", f"Answer all {len(trial_qs)} recruitment questions."))
        all_passed = True
        for q, ans in zip(trial_qs, answers):
            state["stats_log"]["total_answers"] += 1
            ok = ans == q["correct"]
            if ok:
                state["stats_log"]["correct_answers"] += 1
            else:
                all_passed = False
            trial_results.append({
                "question_id": q["id"],
                "correct": ok,
                "correct_index": q["correct"],
                "explanation": q["explanation"],
            })
        if not all_passed:
            return {
                "recruited": False,
                "passed": False,
                "ally_id": ally_id,
                "credits_spent": 0,
                "trial_results": trial_results,
                "message": _t(_eff_lang(state), "招募试炼未全部通过，未扣除算力，请复盘解析后再次挑战！", "Read the explanations and try the trial again. You keep all your credits."),
            }

    state["credits"] -= cost
    state["unlocked_allies"].append(ally_id)
    if state["equipped_ally"] is None:
        state["equipped_ally"] = ally_id
    state["reputation"] += 30

    return {
        "recruited": True,
        "passed": True,
        "ally_id": ally_id,
        "ally": deepcopy(ally),
        "credits_spent": cost,
        "auto_equipped": state["equipped_ally"] == ally_id,
        "trial_results": trial_results,
    }


def equip_squad(state: dict[str, Any], ally_id: str | None) -> dict[str, Any]:
    if ally_id is not None:
        if ally_id not in ALLIES:
            raise NoesisError(404, _t(_eff_lang(state), f"找不到盟友：{ally_id}", f"Ally not found: {ally_id}"))
        if ally_id not in state["unlocked_allies"]:
            raise NoesisError(400, _t(_eff_lang(state), f"尚未招募「{ALLIES[ally_id]['name']}」，无法编入出战小队。", f"Recruit {localize_ally(ALLIES[ally_id], 'en')['name']} before adding them to your squad."))
        if ALLIES[ally_id]["faction_origin"] == state["faction_id"]:
            raise NoesisError(400, _t(_eff_lang(state), "无法将当前阵营指挥官设为客座副官。", "Choose an ally from outside your faction to serve as a guest commander."))
    state["equipped_ally"] = ally_id
    return {
        "equipped_ally": ally_id,
        "stats": compute_stats(state),
    }


def switch_faction(state: dict[str, Any], faction_id: str) -> dict[str, Any]:
    if faction_id not in FACTIONS:
        raise NoesisError(422, _t(_eff_lang(state), f"无效阵营 ID：{faction_id}", f"Unknown faction: {faction_id}"))
    if state.get("active_battle") is not None:
        raise NoesisError(409, _t(_eff_lang(state), "战斗进行中无法切换阵营，请先完成或撤退当前战斗。", "Finish the battle or retreat before switching factions."))

    prev_faction = state["faction_id"]
    state["faction_id"] = faction_id

    # Avoid commander cloning if equipped cross-faction commander matches new faction
    if state["equipped_ally"] and ALLIES[state["equipped_ally"]]["faction_origin"] == faction_id:
        state["equipped_ally"] = None

    # Apply signature unlock affordances when switching into Arbiter
    if faction_id == "arbiter":
        if len(state["chapters"]) >= 2 and state["chapter_status"].get(state["chapters"][1]["id"]) == "locked":
            state["chapter_status"][state["chapters"][1]["id"]] = "active"
        if not state["weakness_rifts"]:
            ch0 = state["chapters"][0]
            for nd in ch0["nodes"][:2]:
                if nd["questions"]:
                    state["weakness_rifts"].append(_make_rift_entry(ch0["id"], nd, nd["questions"][0], origin="starter"))
    elif faction_id == "lumina":
        ch0 = state["chapters"][0]
        state["highlighted_nodes"] = [nd["id"] for nd in ch0["nodes"] if nd["role"] == "beacon"]
    elif faction_id == "axiom":
        ch0 = state["chapters"][0]
        if ch0["nodes"] and state["node_progress"][ch0["nodes"][0]["id"]]["mastery"] == 0:
            state["node_progress"][ch0["nodes"][0]["id"]]["mastery"] = 1
            state["node_progress"][ch0["nodes"][0]["id"]]["comprehended"] = True

    return {
        "previous_faction": prev_faction,
        "faction_id": faction_id,
        "faction": localize_faction(FACTIONS[faction_id], _eff_lang(state)),
    }


# =============================================================================
# TACTICAL TURN-BASED BATTLE ENGINE
# =============================================================================

# The key identifies an attack across languages, including old saves made before key existed.
_INTENTS = {
    "overload": ("heavy_strike", 5, "熵增重击 OVERLOAD", "二阶段重击造成 5 点伤害。举盾可减伤。", "Overload", "A phase-two hit for 5 damage. Defend to absorb part of the impact."),
    "spectrum": ("disrupt", 2, "频谱干扰 DISRUPT", "造成 2 点伤害并抽取 1 点能量。", "Spectrum Disruption", "Deals 2 damage and drains 1 energy."),
    "matrix": ("fortify", 0, "矩阵硬化 FORTIFY", "敌方获得 3 点护盾。", "Matrix Fortification", "The enemy gains 3 shield."),
    "pulse": ("normal_attack", 2, "逻辑脉冲 PULSE", "逻辑脉冲造成 2 点伤害。", "Logic Pulse", "A pulse deals 2 damage."),
    "slash": ("heavy_strike", 4, "重型斩击 HEAVY STRIKE", "重击造成 4 点伤害。答对防御题可获得 4 点护盾。", "Heavy Strike", "A charged strike deals 4 damage. Defend with a correct answer to gain 4 shield."),
    "fortify": ("fortify", 0, "护盾重构 FORTIFY", "敌方获得 3 点护盾。", "Rebuild Shield", "The enemy gains 3 shield."),
    "disrupt": ("disrupt", 2, "熵能扰动 DISRUPT", "造成 2 点伤害并抽取 1 点能量。", "Energy Disruption", "Deals 2 damage and drains 1 energy."),
    "beam": ("normal_attack", 2, "巡逻射线 BEAM", "哨兵射线造成 2 点伤害。", "Patrol Beam", "The sentinel fires a beam for 2 damage."),
    "shield": ("fortify", 0, "屏障充能 SHIELD", "敌方获得 3 点护盾。", "Charge Barrier", "The enemy gains 3 shield."),
    "burst": ("heavy_strike", 4, "聚焦重击 BURST", "聚焦攻击造成 4 点伤害。", "Focused Burst", "A focused attack deals 4 damage."),
}


def _intent(key: str, lang: str) -> dict[str, Any]:
    action, damage, zh_label, zh_desc, en_label, en_desc = _INTENTS[key]
    return {"key": key, "type": action, "dmg": damage,
            "label": _t(lang, zh_label, en_label), "desc": _t(lang, zh_desc, en_desc)}


def _localize_intent(intent: dict[str, Any], lang: str) -> dict[str, Any]:
    key = intent.get("key")
    if key not in _INTENTS:
        key = next((key for key, entry in _INTENTS.items() if intent.get("label") in (entry[2], entry[4])), None)
    return _intent(key, lang) if key else intent


def _make_enemy_intent(turn: int, phase: int, is_boss: bool, lang: str = "zh") -> dict[str, Any]:
    if not is_boss:
        cycle = ("beam", "shield", "burst")
    elif phase >= 2:
        cycle = ("overload", "spectrum", "matrix")
    else:
        cycle = ("pulse", "slash", "fortify", "disrupt")
    return _intent(cycle[(turn - 1) % len(cycle)], lang)


def _build_question_pool(chapter: dict[str, Any], node: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Return ordered (node, question) pool prioritizing target node, then chapter siblings."""
    pool: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for q in node["questions"]:
        pool.append((node, q))
    for other in chapter["nodes"]:
        if other["id"] == node["id"]:
            continue
        for q in other["questions"]:
            pool.append((other, q))
    return pool


def _pick_next_question(
    chapter: dict[str, Any],
    node: dict[str, Any],
    asked_ids: list[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    pool = _build_question_pool(chapter, node)
    asked_set = set(asked_ids)
    for nd, q in pool:
        if q["id"] not in asked_set:
            return nd, q
    # All asked: wrap cleanly without repeating the immediately last question
    last_id = asked_ids[-1] if asked_ids else None
    for nd, q in pool:
        if q["id"] != last_id:
            return nd, q
    return pool[0]


def _pick_wrong_index(question: dict[str, Any], already_eliminated: list[int]) -> int | None:
    correct = int(question["correct"])
    for idx in range(len(question["options"])):
        if idx != correct and idx not in already_eliminated:
            return idx
    return None


def _enemy_profile(ch: dict, node: dict, mode: str, is_boss: bool, lang: str) -> dict:
    boss = localize_boss(BOSSES[ch["boss_id"]], lang)
    enemy = {key: boss[key] for key in ("id", "name", "title", "portrait", "theme", "quote")}
    if mode == "invasion":
        enemy["name"] += _t(lang, " [逆袭体]", " [Invader]")
    elif not is_boss:
        enemy["name"] = _t(lang, f"{node['name']}守卫", f"{node['name']} Guard") + f" [{boss['id'].upper()}]"
    return enemy


def _insight_text(question: dict, node: dict, lang: str) -> str:
    hint = question.get("hint") or ""
    intuition = node["manual"].get("intuition") or ""
    if not hint or not intuition:
        return hint or intuition
    return _t(lang, f"{hint}（直觉提示：{intuition}）", f"{hint} Study note: {intuition}")


def start_battle(
    state: dict[str, Any],
    chapter_id: str,
    node_id: str,
    mode: str = "standard",
) -> dict[str, Any]:
    ch, nd = _find_chapter_and_node(state, chapter_id, node_id)
    if mode not in ("standard", "boss", "invasion"):
        raise NoesisError(422, _t(_eff_lang(state), f"无效战斗模式：{mode}", f"Unknown battle mode: {mode}"))
    if mode == "invasion":
        if chapter_id not in state["rival_invasions"]:
            raise NoesisError(409, _t(_eff_lang(state), f"章节 {chapter_id} 当前没有敌军反扑警报。", f"Sector {chapter_id} has no active invasion."))
    else:
        _ensure_node_unlocked(state, ch, nd)

    stats = compute_stats(state)
    is_boss = nd["role"] == "fortress" or mode in ("boss", "invasion")
    enemy = _enemy_profile(ch, nd, mode, is_boss, _eff_lang(state))
    if is_boss:
        enemy_max_hp = int(ch["boss_hp"])
        enemy_shield = 3 if ch["index"] >= 4 else 2
    else:
        enemy_max_hp = max(6, int(ch["boss_hp"]) - 4)
        enemy_shield = 1 if nd["role"] == "drill" else 0

    # Lumina passive: 先知护盾（新知识点首战自带 3 点护盾）
    prog = state["node_progress"][node_id]
    initial_shield = 3 if (state["faction_id"] == "lumina" and prog["mastery"] == 0) else 0

    q_node, q = _pick_next_question(ch, nd, [])
    intent = _make_enemy_intent(1, 1, is_boss, _eff_lang(state))

    battle: dict[str, Any] = {
        "battle_id": uuid4().hex[:12],
        "status": "ongoing",
        "mode": mode,
        "chapter_id": chapter_id,
        "node_id": node_id,
        "is_boss": is_boss,
        "enemy": enemy,
        "enemy_hp": enemy_max_hp,
        "enemy_max_hp": enemy_max_hp,
        "enemy_shield": enemy_shield,
        "enemy_phase": 1,
        "enemy_intent": intent,
        "player_hp": stats["max_hp"],
        "player_max_hp": stats["max_hp"],
        "player_shield": initial_shield,
        "energy": 1,
        "max_energy": 4,
        "combo": 0,
        "resonance": 0,
        "turn": 1,
        "ally_cooldown": 0,
        "current_question_id": q["id"],
        "current_question_node_id": q_node["id"],
        "asked_question_ids": [q["id"]],
        "eliminated_indices": [],
        "insight_hint": None,
        "insight_used_this_turn": False,
        "insight_armed": False,
        "free_hint_used": False,
        "passive_note": _t(_eff_lang(state), "先知护盾已激活（+3 护盾）", "Foresight Shield grants 3 shield.") if initial_shield > 0 else None,
    }
    state["settled_battle"] = None
    state["active_battle"] = battle
    return sanitize_battle(state, battle)


def use_battle_insight(state: dict[str, Any], mode: str = "hint") -> dict[str, Any]:
    """Optional pre-answer tactical ability: reveal intuition hint + eliminate 1 wrong option.

    - mode="hint": any faction, costs 1 energy (first scan per battle is FREE for Lumina!).
    - mode="omni_insight": Lumina faction, costs 2 energy, immediately reveals intuition & eliminates
      1 wrong option AND arms Omni-Insight so this turn's answer executes the full ultimate bonus
      (+3 HP, +2 dmg) without double-charging energy!
    """
    battle = state.get("active_battle")
    if not battle or battle["status"] != "ongoing":
        raise NoesisError(409, _t(_eff_lang(state), "当前没有进行中的战斗。", "There is no battle in progress."))
    if mode not in ("hint", "omni_insight"):
        raise NoesisError(422, _t(_eff_lang(state), "mode 必须为 hint 或 omni_insight。", "Use hint or omni_insight as the insight mode."))

    faction_id = state["faction_id"]
    q_ch, q_nd = _find_node_anywhere(state, battle["current_question_node_id"])
    _ = q_ch
    q = _find_question(q_nd, battle["current_question_id"], _eff_lang(state))

    cutin = None
    energy_spent = 0

    if mode == "omni_insight":
        if faction_id != "lumina":
            raise NoesisError(400, _t(_eff_lang(state), "只有启明先驱（lumina）可发动『全知透视』预瞄终结技。", "Omni-Insight is available to the Lumina Vanguard."))
        if battle["insight_armed"]:
            raise NoesisError(409, _t(_eff_lang(state), "本回合已激活『全知透视』，请直接作答。", "Omni-Insight is already active. Choose your answer."))
        if battle["energy"] < 2:
            raise NoesisError(400, _t(_eff_lang(state), f"全知透视需要 2 点能量（当前仅 {battle['energy']}）。", f"Omni-Insight costs 2 energy. You have {battle['energy']}."))
        battle["energy"] -= 2
        energy_spent = 2
        battle["insight_armed"] = True
        faction = localize_faction(FACTIONS["lumina"], _eff_lang(state))
        cutin = {
            "portrait": faction["portrait"],
            "en": faction["ultimate_en"],
            "cn": faction["ultimate_name"],
            "theme": faction["theme"],
        }
    else:
        if battle["insight_used_this_turn"]:
            raise NoesisError(409, _t(_eff_lang(state), "本回合已使用过洞察扫描，请直接选择答案。", "You have already scanned this turn. Choose your answer."))
        is_free = faction_id == "lumina" and not battle["free_hint_used"]
        cost = 0 if is_free else 1
        if battle["energy"] < cost:
            raise NoesisError(400, _t(_eff_lang(state), f"洞察扫描需要 {cost} 点能量（当前仅 {battle['energy']}）。", f"The scan costs {cost} energy. You have {battle['energy']}."))
        battle["energy"] -= cost
        energy_spent = cost
        if is_free:
            battle["free_hint_used"] = True

    wrong_idx = _pick_wrong_index(q, battle["eliminated_indices"])
    if wrong_idx is not None:
        battle["eliminated_indices"].append(wrong_idx)
    battle["insight_used_this_turn"] = True
    battle["insight_hint"] = _insight_text(q, q_nd, _eff_lang(state))

    return {
        "mode": mode,
        "energy_spent": energy_spent,
        "eliminated_index": wrong_idx,
        "eliminated_indices": list(battle["eliminated_indices"]),
        "insight_hint": battle["insight_hint"],
        "insight_armed": battle["insight_armed"],
        "cutin": cutin,
        "battle": sanitize_battle(state, battle),
    }


def resolve_battle_turn(
    state: dict[str, Any],
    action: str,
    choice_index: int,
) -> dict[str, Any]:
    """Execute one tactical battle turn and return rich multi-stage `turn_events` & updated battle."""
    battle = state.get("active_battle")
    if not battle or battle["status"] != "ongoing":
        raise NoesisError(409, _t(_eff_lang(state), "当前没有进行中的战斗。", "There is no battle in progress."))
    if action not in ("standard", "defend", "ultimate", "ally_assist"):
        raise NoesisError(422, _t(_eff_lang(state), f"无效战术动作：{action}，可选 standard / defend / ultimate / ally_assist。", f"Unknown action: {action}. Choose standard, defend, ultimate or ally_assist."))

    ch, target_nd = _find_chapter_and_node(state, battle["chapter_id"], battle["node_id"])
    _, q_nd = _find_node_anywhere(state, battle["current_question_node_id"])
    q = _find_question(q_nd, battle["current_question_id"], _eff_lang(state))

    if not (0 <= choice_index < len(q["options"])):
        raise NoesisError(422, _t(_eff_lang(state), "选项索引超出范围（0..3）。", "Choose an option from 0 to 3."))

    faction_id = state["faction_id"]
    faction = localize_faction(FACTIONS[faction_id], _eff_lang(state))
    stats = compute_stats(state)
    pre_armed_lumina = bool(battle.get("insight_armed")) and faction_id == "lumina"

    # Effective action: if Lumina pre-armed Omni-Insight via /battle/insight, treat standard/ultimate seamlessly
    effective_action = "ultimate" if (pre_armed_lumina and action in ("standard", "ultimate")) else action

    # Validate resources BEFORE applying turn
    if effective_action == "ultimate" and not pre_armed_lumina:
        if battle["energy"] < 2:
            raise NoesisError(400, _t(_eff_lang(state), f"阵营终结技需要 2 点能量（当前仅 {battle['energy']}）。", f"Your ultimate costs 2 energy. You have {battle['energy']}."))
    if effective_action == "ally_assist":
        if not state.get("equipped_ally"):
            raise NoesisError(400, _t(_eff_lang(state), "尚未编入出战盟友，无法发动盟友协战。", "Equip an ally to use an assist."))
        if battle["ally_cooldown"] > 0:
            raise NoesisError(409, _t(_eff_lang(state), f"盟友协战冷却中（还需 {battle['ally_cooldown']} 回合）。", f"Ally assist is on cooldown for {battle['ally_cooldown']} more turns."))
        if battle["energy"] < 1:
            raise NoesisError(400, _t(_eff_lang(state), f"盟友协战需要 1 点能量（当前仅 {battle['energy']}）。", f"Ally assist costs 1 energy. You have {battle['energy']}."))

    # Spend active skill energy
    if effective_action == "ultimate" and not pre_armed_lumina:
        battle["energy"] -= 2
    elif effective_action == "ally_assist":
        battle["energy"] -= 1
        battle["ally_cooldown"] = 2

    is_correct = choice_index == int(q["correct"])
    state["last_answer"] = {"node_id": q_nd["id"], "question_id": q["id"]}
    state["node_progress"][q_nd["id"]]["attempts"] += 1
    state["stats_log"]["total_answers"] += 1

    steps: list[dict[str, Any]] = []
    damage_dealt = 0
    shield_broken = False
    phase_changed = False
    ally_triggered: dict[str, Any] | None = None
    healed = 0
    shield_gained = 0
    cutin: dict[str, Any] | None = None
    carry_next_insight = False
    rift_purified = False
    piercing = False

    if is_correct:
        state["node_progress"][q_nd["id"]]["correct"] += 1
        state["stats_log"]["correct_answers"] += 1
        battle["combo"] += 1

        base_dmg = int(stats["atk"])
        passive_bonus = 0
        if faction_id == "axiom":
            if is_formula_or_mechanism(q_nd["archetype"]):
                passive_bonus += 1
            battle["resonance"] += 1
            if battle["resonance"] >= 2:
                passive_bonus += battle["resonance"] // 2
        elif faction_id == "arbiter":
            if battle["combo"] >= 2:
                passive_bonus += 2

        total_dmg = base_dmg + passive_bonus

        if effective_action == "standard":
            battle["energy"] = min(battle["max_energy"], battle["energy"] + 1)
        elif effective_action == "defend":
            total_dmg = max(1, total_dmg // 2)
            battle["player_shield"] += 4
            shield_gained += 4
            battle["energy"] = min(battle["max_energy"], battle["energy"] + 1)
        elif effective_action == "ultimate":
            cutin = {
                "portrait": faction["portrait"],
                "en": faction["ultimate_en"],
                "cn": faction["ultimate_name"],
                "theme": faction["theme"],
            }
            steps.append({"stage": "cutin", "cutin": cutin})
            if faction_id == "lumina":
                total_dmg = total_dmg + 2
                before_hp = battle["player_hp"]
                battle["player_hp"] = min(battle["player_max_hp"], battle["player_hp"] + 3)
                healed += battle["player_hp"] - before_hp
                carry_next_insight = True
            elif faction_id == "axiom":
                if battle["enemy_shield"] > 0:
                    battle["enemy_shield"] = 0
                    shield_broken = True
                total_dmg = total_dmg * 2
            else:  # arbiter: ATK + combo*2 + shield piercing massive dmg
                total_dmg = int(stats["atk"]) + battle["combo"] * 2 + int(battle["player_shield"])
                piercing = True
        elif effective_action == "ally_assist":
            ally = localize_ally(ALLIES[state["equipped_ally"]], _eff_lang(state))
            cutin = {
                "portrait": ally["portrait"],
                "en": ally["talent_en"],
                "cn": ally["talent_name"],
                "theme": faction["theme"],
            }
            ally_triggered = {
                "id": ally["id"],
                "name": ally["name"],
                "talent_name": ally["talent_name"],
                "portrait": ally["portrait"],
            }
            steps.append({"stage": "cutin", "cutin": cutin, "ally": ally_triggered})
            if ally["id"] == "sora":
                before_hp = battle["player_hp"]
                battle["player_hp"] = min(battle["player_max_hp"], battle["player_hp"] + 4)
                healed += battle["player_hp"] - before_hp
                if state["weakness_rifts"]:
                    state["weakness_rifts"].pop(0)
                    state["stats_log"]["rifts_cleared"] += 1
                    rift_purified = True
            elif ally["id"] == "orion":
                battle["player_shield"] += 5
                shield_gained += 5
                total_dmg += 2
                piercing = True
            elif ally["id"] == "cmd_lumina":
                before_hp = battle["player_hp"]
                battle["player_hp"] = min(battle["player_max_hp"], battle["player_hp"] + 3)
                healed += battle["player_hp"] - before_hp
                battle["player_shield"] += 3
                shield_gained += 3
                carry_next_insight = True
            elif ally["id"] == "cmd_axiom":
                if battle["enemy_shield"] > 0:
                    removed = min(battle["enemy_shield"], 4)
                    battle["enemy_shield"] -= removed
                    if battle["enemy_shield"] == 0:
                        shield_broken = True
                total_dmg += 3
            elif ally["id"] == "cmd_arbiter":
                total_dmg += 4
                battle["combo"] += 1
                piercing = True
            elif ally["id"] == "vera":
                total_dmg += 3
                battle["energy"] = min(battle["max_energy"], battle["energy"] + 1)
                piercing = True

        # Apply damage to enemy (shield first unless piercing)
        damage_dealt = total_dmg
        if piercing:
            battle["enemy_hp"] = max(0, battle["enemy_hp"] - total_dmg)
        else:
            rem = total_dmg
            if battle["enemy_shield"] > 0:
                absorbed = min(battle["enemy_shield"], rem)
                battle["enemy_shield"] -= absorbed
                rem -= absorbed
                if battle["enemy_shield"] == 0:
                    shield_broken = True
            if rem > 0:
                battle["enemy_hp"] = max(0, battle["enemy_hp"] - rem)

        steps.append({
            "stage": "player_attack",
            "action": effective_action,
            "damage_dealt": damage_dealt,
            "shield_broken": shield_broken,
            "healed": healed,
            "shield_gained": shield_gained,
            "piercing": piercing,
            "rift_purified": rift_purified,
        })
    else:
        # Wrong answer: break combo, record weakness rift; defend still braces for +2 shield
        battle["combo"] = 0
        battle["resonance"] = 0
        _record_weakness_rift(state, q_nd["chapter_id"], q_nd, q)
        if effective_action == "defend":
            battle["player_shield"] += 2
            shield_gained += 2
        steps.append({
            "stage": "player_miss",
            "action": effective_action,
            "shield_gained": shield_gained,
            "rift_recorded": True,
        })

    # Boss Phase-2 transition when enemy_hp <= enemy_max_hp // 2 and still alive
    if (
        battle["enemy_hp"] > 0
        and battle["is_boss"]
        and battle["enemy_phase"] == 1
        and battle["enemy_hp"] <= battle["enemy_max_hp"] // 2
    ):
        battle["enemy_phase"] = 2
        battle["enemy_shield"] += 3
        phase_changed = True
        steps.append({
            "stage": "phase_shift",
            "new_phase": 2,
            "boss_shield_gained": 3,
            "banner": _t(_eff_lang(state), f"{battle['enemy']['name']} 进入二阶段暴走！展开 3 点逻辑壁垒！", f"{battle['enemy']['name']} enters phase two and gains 3 shield!"),
        })

    # Enemy intent execution (if enemy still alive)
    executed_intent: dict[str, Any] | None = None
    player_damage_taken = 0
    energy_drained = 0

    if battle["enemy_hp"] > 0:
        intent = deepcopy(battle["enemy_intent"])
        executed_intent = intent
        itype = intent["type"]
        if itype == "fortify":
            battle["enemy_shield"] += 3
        else:
            raw_enemy_dmg = int(intent.get("dmg", 2))
            if battle["player_shield"] > 0:
                blocked = min(battle["player_shield"], raw_enemy_dmg)
                battle["player_shield"] -= blocked
                raw_enemy_dmg -= blocked
            player_damage_taken = raw_enemy_dmg
            battle["player_hp"] = max(0, battle["player_hp"] - player_damage_taken)
            if itype == "disrupt":
                before_e = battle["energy"]
                battle["energy"] = max(0, battle["energy"] - 1)
                energy_drained = before_e - battle["energy"]

        steps.append({
            "stage": "enemy_intent",
            "intent": intent,
            "player_damage_taken": player_damage_taken,
            "energy_drained": energy_drained,
        })

    # Evaluate Victory / Defeat / Next Turn
    victory_rewards: dict[str, Any] | None = None
    invasion_triggered: str | None = None

    if battle["enemy_hp"] <= 0:
        battle["status"] = "victory"
        state["stats_log"]["battles_won"] += 1
        prog = state["node_progress"][target_nd["id"]]
        prog["cleared"] = True
        prog["comprehended"] = True
        prog["mastery"] = min(3, int(prog["mastery"]) + 1)

        if battle["mode"] == "invasion":
            credits_gain = 70
            rep_gain = 40
            if ch["id"] in state["rival_invasions"]:
                state["rival_invasions"].remove(ch["id"])
            state["stats_log"]["invasions_repelled"] += 1
        elif target_nd["role"] == "fortress":
            credits_gain = 90
            rep_gain = 60
        else:
            credits_gain = 40
            rep_gain = 25

        state["credits"] += credits_gain
        state["reputation"] += rep_gain

        unlocked_chapters: list[str] = []
        chapter_captured = False
        if target_nd["role"] == "fortress" and battle["mode"] != "invasion":
            if ch["id"] not in state["captured_chapters"]:
                state["captured_chapters"].append(ch["id"])
                state["chapter_status"][ch["id"]] = "captured"
                chapter_captured = True
            # Unlock dependent chapters whose prerequisites are all captured
            captured_set = set(state["captured_chapters"])
            for candidate in state["chapters"]:
                if state["chapter_status"].get(candidate["id"]) == "locked":
                    prereqs = candidate.get("prereq_chapters") or []
                    if all(pid in captured_set for pid in prereqs):
                        state["chapter_status"][candidate["id"]] = "active"
                        unlocked_chapters.append(candidate["id"])
            # Trigger a Rival Invasion alert on an earlier captured chapter once 2+ chapters are captured
            if len(state["captured_chapters"]) >= 2 and not state["rival_invasions"]:
                target_inv = state["captured_chapters"][0]
                if target_inv != ch["id"]:
                    state["rival_invasions"].append(target_inv)
                    invasion_triggered = target_inv

        victory_rewards = {
            "credits_gained": credits_gain,
            "reputation_gained": rep_gain,
            "new_mastery": prog["mastery"],
            "chapter_captured": chapter_captured,
            "unlocked_chapters": unlocked_chapters,
            "invasion_triggered": invasion_triggered,
        }
        steps.append({"stage": "victory", "rewards": victory_rewards})
        final_snapshot = sanitize_battle(state, battle)
        state["last_battle_summary"] = {
            "battle_id": battle["battle_id"],
            "status": "victory",
            "chapter_id": ch["id"],
            "node_id": target_nd["id"],
            "rewards": victory_rewards,
        }
        state["settled_battle"] = battle
        state["active_battle"] = None

    elif battle["player_hp"] <= 0:
        battle["status"] = "defeat"
        state["stats_log"]["battles_lost"] += 1
        consolation = 15
        state["credits"] += consolation
        victory_rewards = {"credits_gained": consolation, "reputation_gained": 0}
        steps.append({"stage": "defeat", "consolation_credits": consolation})
        final_snapshot = sanitize_battle(state, battle)
        state["last_battle_summary"] = {
            "battle_id": battle["battle_id"],
            "status": "defeat",
            "chapter_id": ch["id"],
            "node_id": target_nd["id"],
        }
        state["settled_battle"] = battle
        state["active_battle"] = None

    else:
        # Advance to next turn
        battle["turn"] += 1
        if battle["ally_cooldown"] > 0 and effective_action != "ally_assist":
            battle["ally_cooldown"] = max(0, battle["ally_cooldown"] - 1)
        battle["insight_used_this_turn"] = False
        battle["insight_armed"] = False
        battle["eliminated_indices"] = []
        battle["insight_hint"] = None

        # Next enemy intent (if phase just shifted to 2, enrage immediately with heavy_strike!)
        if phase_changed:
            battle["enemy_intent"] = _make_enemy_intent(1, 2, battle["is_boss"], _eff_lang(state))
        else:
            battle["enemy_intent"] = _make_enemy_intent(battle["turn"], battle["enemy_phase"], battle["is_boss"], _eff_lang(state))

        next_nd, next_q = _pick_next_question(ch, target_nd, battle["asked_question_ids"])
        battle["current_question_id"] = next_q["id"]
        battle["current_question_node_id"] = next_nd["id"]
        battle["asked_question_ids"].append(next_q["id"])

        # Carry-over intuition + 1 eliminated option from Lumina ultimate / cmd_lumina assist
        if carry_next_insight:
            w_idx = _pick_wrong_index(next_q, [])
            if w_idx is not None:
                battle["eliminated_indices"].append(w_idx)
            battle["insight_hint"] = _insight_text(next_q, next_nd, _eff_lang(state))

        final_snapshot = sanitize_battle(state, battle)

    turn_events = {
        "player_action": effective_action,
        "correct": is_correct,
        "correct_index": int(q["correct"]),
        "damage_dealt": damage_dealt,
        "shield_broken": shield_broken,
        "phase_changed": phase_changed,
        "ally_triggered": ally_triggered,
        "enemy_intent_executed": executed_intent,
        "player_damage_taken": player_damage_taken,
        "healed": healed,
        "shield_gained": shield_gained,
        "cutin": cutin,
        "explanation": q["explanation"],
        "rift_purified": rift_purified,
        "energy_drained": energy_drained,
        "rewards": victory_rewards,
        "steps": steps,
    }

    return {
        "battle": final_snapshot,
        "enemy_intent": final_snapshot["enemy_intent"],
        "turn_events": turn_events,
    }


def retreat_battle(state: dict[str, Any]) -> dict[str, Any]:
    battle = state.get("active_battle")
    if not battle:
        raise NoesisError(409, _t(_eff_lang(state), "当前没有进行中的战斗可撤退。", "There is no active battle to retreat from."))
    battle_id = battle["battle_id"]
    state["active_battle"] = None
    state["last_battle_summary"] = {
        "battle_id": battle_id,
        "status": "retreated",
        "chapter_id": battle["chapter_id"],
        "node_id": battle["node_id"],
    }
    return {"retreated": True, "battle_id": battle_id}


def sanitize_battle(state: dict[str, Any], battle: dict[str, Any]) -> dict[str, Any]:
    """Return frontend-safe battle view (without leaking current question's correct index)."""
    _, q_nd = _find_node_anywhere(state, battle["current_question_node_id"])
    q = _find_question(q_nd, battle["current_question_id"], _eff_lang(state))
    return {
        "battle_id": battle["battle_id"],
        "status": battle["status"],
        "mode": battle["mode"],
        "chapter_id": battle["chapter_id"],
        "node_id": battle["node_id"],
        "is_boss": battle["is_boss"],
        "enemy": deepcopy(battle["enemy"]),
        "enemy_hp": battle["enemy_hp"],
        "enemy_max_hp": battle["enemy_max_hp"],
        "enemy_shield": battle["enemy_shield"],
        "enemy_phase": battle["enemy_phase"],
        "enemy_intent": deepcopy(battle["enemy_intent"]),
        "player_hp": battle["player_hp"],
        "player_max_hp": battle["player_max_hp"],
        "player_shield": battle["player_shield"],
        "energy": battle["energy"],
        "max_energy": battle["max_energy"],
        "combo": battle["combo"],
        "resonance": battle["resonance"],
        "turn": battle["turn"],
        "ally_cooldown": battle["ally_cooldown"],
        "eliminated_indices": list(battle["eliminated_indices"]),
        "insight_hint": battle["insight_hint"],
        "insight_used_this_turn": battle["insight_used_this_turn"],
        "insight_armed": battle["insight_armed"],
        "passive_note": battle.get("passive_note"),
        "current_question": _public_question(q, node=q_nd),
    }


# =============================================================================
# FULL CAMPAIGN VIEW PROJECTION
# =============================================================================

def build_campaign_view(campaign_id: str, state: dict[str, Any]) -> dict[str, Any]:
    """Build complete, frontend-ready JSON snapshot of the Noesis Matrix campaign."""
    stats = compute_stats(state)
    faction = localize_faction(FACTIONS[state["faction_id"]], _eff_lang(state))
    progress = state["node_progress"]
    rifts_by_node: dict[str, list[str]] = {}
    for r in state["weakness_rifts"]:
        rifts_by_node.setdefault(r["node_id"], []).append(r["id"])

    highlighted = set(state.get("highlighted_nodes") or [])
    invasions = set(state.get("rival_invasions") or [])

    chapters_view: list[dict[str, Any]] = []
    for ch in state["chapters"]:
        ch_id = ch["id"]
        ch_status = state["chapter_status"].get(ch_id, "locked")
        nodes_view: list[dict[str, Any]] = []
        mastery_sum = 0
        mastered_in_ch = 0
        for nd in ch["nodes"]:
            p = progress[nd["id"]]
            m = int(p["mastery"])
            mastery_sum += m
            if m >= 1:
                mastered_in_ch += 1
            unlocked = _is_node_unlocked(state, ch, nd)
            node_rifts = rifts_by_node.get(nd["id"], [])
            nodes_view.append({
                "id": nd["id"],
                "code": nd["code"],
                "chapter_id": ch_id,
                "name": nd["name"],
                "topic": nd["topic"],
                "archetype": nd["archetype"],
                "role": nd["role"],
                "prereq": list(nd["prereq"]),
                "pos2d": list(nd["pos2d"]),
                "unlocked": unlocked,
                "comprehended": bool(p["comprehended"]),
                "cleared": bool(p["cleared"]),
                "mastery": m,
                "has_rift": bool(node_rifts),
                "rift_ids": node_rifts,
                "recommended": nd["id"] in highlighted and not p["comprehended"],
                "manual": deepcopy(nd["manual"]),
                "source_refs": _public_sources(nd.get("source_refs"), references=True),
                "question_count": len(nd["questions"]),
                "questions": [_public_question(q, node=nd) for q in nd["questions"]],
            })

        total_ch_nodes = max(1, len(nodes_view))
        chapters_view.append({
            "id": ch_id,
            "index": ch["index"],
            "code": ch["code"],
            "name": ch["name"],
            "subtitle": ch["subtitle"],
            "discipline": ch["discipline"],
            "boss_id": ch["boss_id"],
            "boss": localize_boss(BOSSES[ch["boss_id"]], _eff_lang(state)),
            "boss_hp": ch["boss_hp"],
            "pos3d": list(ch["pos3d"]),
            "prereq_chapters": list(ch["prereq_chapters"]),
            "status": ch_status,
            "captured": ch_status == "captured",
            "invasion_active": ch_id in invasions,
            "mastered_count": mastered_in_ch,
            "node_count": len(nodes_view),
            "progress_pct": round((mastery_sum / (total_ch_nodes * 3)) * 100, 1),
            "nodes": nodes_view,
        })

    # Enrich weakness rifts with public question preview
    rifts_view: list[dict[str, Any]] = []
    for r in state["weakness_rifts"]:
        try:
            _, nd = _find_chapter_and_node(state, r["chapter_id"], r["node_id"])
            q = _find_question(nd, r["question_id"])
            q_pub = _public_question(q, node=nd)
        except NoesisError:
            q_pub = None
        rifts_view.append({
            "id": r["id"],
            "node_id": r["node_id"],
            "chapter_id": r["chapter_id"],
            "question_id": r["question_id"],
            "topic": r["topic"],
            "origin": _rift_origin(r),
            "missed_at": r.get("missed_at") if _rift_origin(r) == "incorrect" else None,
            "question": q_pub,
        })
    rifts_view.sort(key=lambda item: {"incorrect": 0, "legacy": 1, "starter": 2}[item["origin"]])

    # Available allies roster view (hiding correct indices in trial questions)
    roster_view: list[dict[str, Any]] = []
    unlocked_set = set(state["unlocked_allies"])
    for aid in ("sora", "orion", "vera", "cmd_lumina", "cmd_axiom", "cmd_arbiter"):
        a = localize_ally(ALLIES[aid], _eff_lang(state))
        is_own_cmd = a["faction_origin"] == state["faction_id"]
        roster_view.append({
            "id": a["id"],
            "name": a["name"],
            "portrait": a["portrait"],
            "role": a["role"],
            "cost": a["cost"],
            "talent_name": a["talent_name"],
            "talent_en": a["talent_en"],
            "assist_desc": a["assist_desc"],
            "bonus_atk": a["bonus_atk"],
            "bonus_hp": a["bonus_hp"],
            "faction_origin": a["faction_origin"],
            "unlocked": aid in unlocked_set,
            "equipped": state["equipped_ally"] == aid,
            "is_active_commander": is_own_cmd,
            "recruitable": (not is_own_cmd) and (aid not in unlocked_set),
            "trial_questions": [_public_question(tq) for tq in a["trial_questions"]],
        })

    eq_id = state.get("equipped_ally")
    equipped_info = next((a for a in roster_view if a["id"] == eq_id), None) if eq_id else None

    active_battle_view = (
        sanitize_battle(state, state["active_battle"])
        if state.get("active_battle") is not None
        else None
    )

    last_answer = None
    if answer := state.get("last_answer"):
        _, answered_node = _find_node_anywhere(state, answer["node_id"])
        answered_question = _find_question(answered_node, answer["question_id"])
        last_answer = {"question_id": answered_question["id"], "explanation": answered_question["explanation"]}

    return {
        "campaign_id": campaign_id,
        "lang": _eff_lang(state),
        "content_lang": normalize_lang(state.get("content_lang")),
        "faction_id": state["faction_id"],
        "faction": faction,
        "course_title": state["course_title"],
        "course_source": state.get("course_source", "builtin"),
        "material_ids": list(state.get("material_ids") or []),
        "credits": state["credits"],
        "reputation": state["reputation"],
        "stats": stats,
        "unlocked_allies": list(state["unlocked_allies"]),
        "equipped_ally": eq_id,
        "equipped_ally_info": equipped_info,
        "allies": roster_view,
        "chapters": chapters_view,
        "weakness_rifts": rifts_view,
        "rival_invasions": list(state["rival_invasions"]),
        "quests": compute_quests(state),
        "active_battle": active_battle_view,
        "last_answer": last_answer,
        "last_battle_summary": deepcopy(state.get("last_battle_summary")),
        "stats_log": deepcopy(state["stats_log"]),
        "learning_statistics": learning_statistics(state),
        "next_recommendation": next_recommendation(state),
        **_public_course_metadata(state),
    }

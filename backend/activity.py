"""Content-free, best-effort activity events shared by the two learning games."""
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter, time
from uuid import uuid4
from functools import wraps
import math
import re


MAX_EVENTS = 2400
TERMINAL = {"completed", "failed", "awaiting_confirmation"}
TOOLS = set("""read_course_material transcribe_scanned_pages extract_verified_exam_problems
extract_knowledge_points extract_glossary_pairs analyze_diagram verify_sources_and_deduplicate
read_material analyze_image extract_knowledge design_matching_plan generate_matching_config
validate_matching_config repair_matching_config generate_learning_feedback author_basketball_shots
repair_basketball_shots blind_review_hoops verify_shot_evidence render_shot_formulas
read_course_sources analyze_course_figure author_course_chapter review_course_chapter
repair_course_chapter check_course_structure_and_quotes blind_solve_course_questions
audit_original_course_evidence build_source_glossary parse_course_files map_course_units
save_course check_output model_response confirm_plan unknown_tool
recommend_game_type rule_recommend_game_type design_rpg_plan rule_design_rpg_plan plan_course_lessons
generate_rpg_config rule_generate_rpg_config check_rpg_config validate_rpg_config repair_rpg_config
translate_lesson translate_lesson_offline teach_course_idea author_one_course_exercise
author_course_lesson audit_course_evidence solve_course_exercises polish_course_wording
write_rpg_feedback rule_write_rpg_feedback""".split())
COUNTS = set("""files pages sources images knowledge_count selected_count node_count question_count
accepted_nodes failed_nodes actual_pair_count candidate_pair_count repair_count issue_count
reviews_count warnings_count chapters_published chapters_requested nodes_published questions_published""".split())
CODES = set("""no_images offline_image_not_analyzed model_output_truncated model_unavailable
model_timeout model_request_rejected invalid_model_json invalid_model_response missing_tool_call
invalid_tool_call invalid_tool_arguments invalid_repair_scope invalid_source_reference quote_not_found
unknown_source unknown_quote_id missing_quote_id wrong_source_kind invalid_lesson_fields
duplicate_topic insufficient_valid_questions question_review_failed source_audit_failed profile_mismatch
review_not_completed tool_step_limit request_budget_exceeded chapter_budget_exceeded
invalid_image_observations invalid_chapter_structure incomplete_review some_questions_rejected
tool_execution_failed game_quality invalid_model_structure model_call_limit tool_call_limit
insufficient_reviewed_nodes interrupted awaiting_confirmation""".split())
CODES.add("request_budget_exhausted")
_context = ContextVar("activity_context", default={})
_parent = ContextVar("activity_parent", default=None)


def safe_summary(value):
    if not isinstance(value, dict):
        return {}
    result = {k: v for k, v in value.items() if k in COUNTS and type(v) is int and 0 <= v <= 1000000}
    for key in ("passed", "semantic_checked", "repair_applied"):
        if type(value.get(key)) is bool:
            result[key] = value[key]
    codes = value.get("issue_codes", [])
    if isinstance(codes, list):
        result["issue_codes"] = list(dict.fromkeys(c for c in codes if isinstance(c, str) and c in CODES))[:24]
        if not result["issue_codes"]:
            result.pop("issue_codes")
    return result


def public_event(value):
    if not isinstance(value, dict) or not isinstance(value.get("tool"), str) or value["tool"] not in TOOLS:
        return None
    result = {"tool": value["tool"]}
    for key in ("span_id", "parent_span_id"):
        v = value.get(key)
        if isinstance(v, str) and re.fullmatch(r"[a-f0-9]{24}", v):
            result[key] = v
    if "span_id" not in result:
        return None
    for key in ("seq", "chapter", "repair_round"):
        v = value.get(key)
        if type(v) is int and 0 <= v <= 1000000:
            result[key] = v
    for key in ("at_ms", "duration_ms"):
        v = value.get(key)
        if type(v) in (int, float) and math.isfinite(v) and v >= 0:
            result[key] = v
    allowed = {"state": {"running", "waiting", "succeeded", "failed", "skipped", "interrupted"},
               "kind": {"tool", "model", "confirmation"}, "origin": {"host", "model"},
               "mode": {"live", "offline", "demo", "unconfigured"},
               "stage": {"material", "planning", "generation", "feedback", "parsing", "mapping", "authoring", "compiling", "validating"}}
    for key, choices in allowed.items():
        if isinstance(value.get(key), str) and value[key] in choices:
            result[key] = value[key]
    for key in ("summary", "input"):
        result[key] = safe_summary(value.get(key))
    if isinstance(value.get("code"), str) and value["code"] in CODES:
        result["code"] = value["code"]
    return result


def public_events(values):
    if not isinstance(values, list):
        return []
    return [item for value in values[:MAX_EVENTS] if (item := public_event(value))]


@contextmanager
def context(sink=None, **fields):
    token = _context.set({**_context.get(), **fields, **({"sink": sink} if sink is not None else {})})
    parent_token = _parent.set(None)
    try:
        yield
    finally:
        _parent.reset(parent_token)
        _context.reset(token)


def emit(record):
    try:
        cfg = _context.get()
        item = public_event({**cfg, **record, "at_ms": round(time() * 1000)})
        if item and cfg.get("sink"):
            cfg["sink"](item)
    except Exception:
        # A diagnostic consumer must never change a business result or retry policy.
        pass


class Span:
    def __init__(self, tool, *, kind="tool", origin="host", input=None, **fields):
        parent = _parent.get()
        self.record = {"span_id": uuid4().hex[:24], "tool": tool if tool in TOOLS else "unknown_tool",
                       "kind": kind, "origin": origin, "input": input or {}, **fields}
        if parent:
            self.record["parent_span_id"] = parent.record["span_id"]
        self.summary = {}
        self.closed = False

    def __enter__(self):
        self.started = perf_counter()
        self.token = _parent.set(self)
        emit({**self.record, "state": "waiting" if self.record["kind"] == "model" else "running"})
        return self

    def finish(self, state="succeeded", code=None):
        if self.closed:
            return
        self.closed = True
        emit({**self.record, "state": state, "summary": self.summary, "code": code,
              "duration_ms": round((perf_counter() - self.started) * 1000, 2)})
        _parent.reset(self.token)

    def __exit__(self, typ, value, tb):
        self.finish("failed" if typ else "succeeded", getattr(value, "code", "tool_execution_failed") if typ else None)


def current():
    return _parent.get()


def observed_model(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        with Span("model_response", kind="model"):
            return fn(*args, **kwargs)
    return wrapper


def skipped(tool, code, **fields):
    emit({"span_id": uuid4().hex[:24], "tool": tool, "kind": "tool", "origin": "host",
          "state": "skipped", "code": code, **fields})


class AgentEvents:
    """Adapt A's existing callbacks; never inspect its prompts, arguments or answers."""
    def __init__(self, live):
        self.live = live
        self.spans = []

    def __call__(self, event):
        name = event.get("event")
        if name in {"tool_started", "model_request"}:
            if name == "model_request" and not self.live:
                return
            tool = event.get("tool", "model_response")
            span = Span(tool, origin="model" if self.live and name == "tool_started" else "host",
                        kind="model" if name == "model_request" else "tool", stage=event.get("stage"))
            span.__enter__()
            self.spans.append(span)
        elif name in {"tool_finished", "model_finished"}:
            if name == "model_finished" and not self.live:
                return
            if self.spans:
                span = self.spans.pop()
                span.summary.update(safe_summary(event.get("result_summary")))
                span.finish("succeeded" if event.get("ok", True) else "failed", event.get("error_code"))
        elif name in {"stage_failed", "stage_finished"}:
            while self.spans:
                self.spans.pop().finish("interrupted", event.get("error_code", "interrupted"))


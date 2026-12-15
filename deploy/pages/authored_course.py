"""Validate lessons in the browser worker and save a playable local course atomically."""

import json
from pathlib import PureWindowsPath
from typing import Literal
from uuid import uuid4

from pydantic import Field, model_validator

from backend.db import connection
from backend.games import store_game
from backend.models import (
    GameConfigInternal, KnowledgeItem, MatchingPair, MatchingPlan, MaterialResult,
    StrictModel, UserPreferences,
)
from backend.rpg.expedition_routes import ExpeditionStart, _open
from backend.rpg.games import store_rpg_game
from backend.rpg.lesson_author import LearningUnit, _publication
from backend.rpg.models import (
    Explanation, HintText, LessonExercise, OptionText, QuestionText, ReferenceText,
    RPGPreferences, TermText,
)
from backend.rpg.noesis_engine import create_campaign
from backend.rpg.noesis_ingest import _assign_chapter_layout
from backend.rpg.offline import assemble_plan, local_plan


class Exercise(StrictModel):
    prompt: QuestionText
    options: list[OptionText] = Field(min_length=4, max_length=4)
    answer: int = Field(strict=True, ge=0, le=3)
    hint: HintText
    explanation: Explanation

    @model_validator(mode="after")
    def check_options(self):
        if len({s.casefold().strip() for s in self.options}) != 4:
            raise ValueError("duplicate options")
        return self

    def adapted(self, key_name):
        return {**self.model_dump(exclude={"answer"}), key_name: self.answer}


class Lesson(StrictModel):
    term: TermText
    definition: Explanation
    example: Explanation
    quote: str = Field(min_length=1, max_length=1000)
    source_ref: ReferenceText
    questions: list[Exercise] = Field(min_length=1, max_length=4)

    def knowledge(self):
        return KnowledgeItem(knowledge_id=uuid4().hex, term=self.term, definition=self.definition,
                             example=self.example, evidence=self.quote, source_ref=self.source_ref)

    def study_unit(self):
        note = self.definition
        if note != self.example and len(note) + len(self.example) < 1200:
            note += "\n" + self.example
        exercises = [LessonExercise(**q.adapted("correct_index")) for q in self.questions]
        return LearningUnit(title=self.term, note=note, questions=exercises)


class Course(StrictModel):
    title: TermText
    game: Literal["court", "lantern", "chronicle", "noesis"]
    language: Literal["zh", "en"]
    faction_id: Literal["lumina", "axiom", "arbiter"] = "lumina"
    lessons: list[Lesson] = Field(min_length=2, max_length=48)


def _plan(db, mid, plan, prefs, kind):
    pid = uuid4().hex
    db.execute(
        """INSERT INTO plans(id,material_id,game_type,confirmed_at,config_json,preferences_json,scope_json)
           VALUES(?,?,?,CURRENT_TIMESTAMP,?,?,?)""",
        (pid, mid, kind, plan.model_dump_json(), prefs.model_dump_json(), json.dumps(plan.knowledge_ids)),
    )
    return pid


def _court(db, mid, course, items):
    prefs = UserPreferences(question_language=course.language, pair_count=len(items))
    plan = MatchingPlan(title=course.title, knowledge_ids=[item.knowledge_id for item in items],
                        difficulty=prefs.difficulty, question_language=course.language)
    pid = _plan(db, mid, plan, prefs, "matching")
    pairs = []
    for item, lesson in zip(items, course.lessons, strict=True):
        q = lesson.questions[0]
        pairs.append(MatchingPair(
            pair_id=uuid4().hex, knowledge_id=item.knowledge_id, study_term=item.term,
            left=q.prompt, right=q.options[q.answer], hint=q.hint, explanation=q.explanation,
            distractors=[opt for i, opt in enumerate(q.options) if i != q.answer], source_ref=item.source_ref,
        ))
    gid = store_game(db, GameConfigInternal(title=course.title, pairs=pairs), pid)
    db.execute("UPDATE plans SET game_id=? WHERE id=?", (gid, pid))
    return {"game_id": gid}


def _expedition(db, mid, course, items):
    books = []
    for start in range(0, len(items), 8):
        group = items[start:start + 8]
        prefs = RPGPreferences(theme="fantasy", challenge_count=len(group), scene_count=min(4, len(group)),
                               question_language=course.language)
        plan = assemble_plan(prefs, group, local_plan(prefs, group), []).model_copy(update={"title": course.title})
        units = {item.knowledge_id: course.lessons[start + i].study_unit() for i, item in enumerate(group)}
        result, repairs = _publication(units, group, plan, None)
        if repairs or not result.config:
            raise ValueError("invalid questions")
        pid = _plan(db, mid, plan, prefs, "rpg_quest")
        game_id = store_rpg_game(db, result.config, pid)
        db.execute("UPDATE plans SET game_id=? WHERE id=?", (game_id, pid))
        books.append(game_id)
    run = _open(db, ExpeditionStart(game_ids=books, source_material_ids=[mid], eight_chapters=True,
                                    hero_class="vanguard", kit="trail"))
    return {"session_id": run.session_id}


def _matrix(db, course):
    nodes = [{
        "topic": lesson.term,
        "manual": {"intuition": lesson.definition, "core": lesson.quote,
                   "example": lesson.example, "source": lesson.source_ref,
                   "pitfall": lesson.questions[-1].explanation},
        "questions": [q.adapted("correct") for q in lesson.questions],
    } for lesson in course.lessons]
    # Distribute nodes evenly so the final sector always has room for a guardian.
    count = (len(nodes) + 5) // 6
    chapters = []
    for i in range(count):
        group = nodes[i * len(nodes) // count:(i + 1) * len(nodes) // count]
        raw = {"chapter_name": course.title if count == 1 else f"{course.title} {i + 1}",
               "subtitle": " / ".join(n["topic"] for n in group[:3]), "nodes": group}
        chapters.append(_assign_chapter_layout(i + 1, count, raw, course.language))
    state = create_campaign(course.faction_id, chapters, course.title,
                            course_source="uploaded", content_lang=course.language)
    cid = "nm-" + uuid4().hex[:16]
    state.update(campaign_id=cid, lang=course.language)
    db.execute("INSERT INTO noesis_campaigns(id,faction_id,course_title,state_json) VALUES(?,?,?,?)",
               (cid, course.faction_id, course.title, json.dumps(state, ensure_ascii=False)))
    return {"campaign_id": cid}


def publish(app, body):
    """Create only the selected game. Any validation error rolls back the entire import."""
    try:
        course = Course.model_validate(body)
        with connection(app, write=True) as db:
            if course.game == "noesis":
                return _matrix(db, course)
            mid = uuid4().hex
            items = [lesson.knowledge() for lesson in course.lessons]
            db.execute("INSERT INTO materials(id,original_name,path,media_type,result_json) VALUES(?,?,?,?,?)",
                       (mid, PureWindowsPath(course.title).name, "local/" + mid, "text/plain",
                        MaterialResult(knowledge=items).model_dump_json()))
            return (_court if course.game == "court" else _expedition)(db, mid, course, items)
    except ValueError as exc:
        en = isinstance(body, dict) and body.get("language") == "en"
        raise ValueError("Check the lesson language and use distinct, plain-text terms and definitions."
                         if en else "请核对课程语言，确保术语和释义各不相同，并使用纯文本。") from exc

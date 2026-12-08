"""Study goals, honest practice evidence and safe public provenance for Noesis."""

from copy import deepcopy
import json

import pytest

from backend.rpg import noesis_engine as engine
from backend.rpg.noesis_profiles import authoring_profile


def small_course(faction="lumina", *, lang="en"):
    chapter = deepcopy(engine.get_builtin_chapters(lang)[0])
    chapter["nodes"] = chapter["nodes"][:2]
    chapter["nodes"][0]["role"] = "beacon"
    chapter["nodes"][0]["prereq"] = []
    chapter["nodes"][1]["role"] = "fortress"
    chapter["nodes"][1]["prereq"] = [chapter["nodes"][0]["id"]]
    chapter["prereq_chapters"] = []
    return engine.create_campaign(faction, [chapter], course_source="uploaded", content_lang=lang)


def test_existing_faction_selection_has_distinct_host_owned_teaching_goals():
    profiles = [authoring_profile(f) for f in ("lumina", "axiom", "arbiter")]
    assert [p["id"] for p in profiles] == ["preview", "study", "review"]
    assert len({p["objective"] for p in profiles}) == 3
    assert len({p["question_focus"] for p in profiles}) == 3
    assert profiles[0]["difficulty_levels"] == ["easy", "medium"]
    assert profiles[2]["difficulty_levels"] == ["medium", "hard"]
    profiles[0]["difficulty_levels"].append("invented")
    assert "invented" not in authoring_profile("lumina")["difficulty_levels"]
    with pytest.raises(ValueError):
        authoring_profile("invented")


def test_imported_goal_survives_faction_language_changes_and_json_roundtrip():
    state = small_course()
    state["authoring_profile"] = authoring_profile("lumina")
    state["generation_mode"] = "live"
    state["review_status"] = "reviewed"
    authored = deepcopy(state["chapters"])
    engine.switch_faction(state, "arbiter")
    engine.switch_language(state, "zh")
    saved = json.loads(json.dumps(state))
    view = engine.build_campaign_view("saved", saved)
    assert view["faction_id"] == "arbiter"
    assert view["authoring_profile"]["id"] == "preview"
    assert saved["chapters"] == authored
    assert view["generation_mode"] == "live" and view["review_status"] == "reviewed"
    assert all(r["origin"] == "starter" for r in view["weakness_rifts"])
    assert view["learning_statistics"]["total_answers"] == 0


def test_starter_practice_becomes_real_error_once_and_takes_priority(monkeypatch):
    state = small_course("arbiter")
    assert all(r["origin"] == "starter" and r["missed_at"] is None for r in state["weakness_rifts"])
    initial = engine.build_campaign_view("test", state)
    assert initial["next_recommendation"]["origin"] == "starter"
    target = deepcopy(state["weakness_rifts"][1])
    _, node = engine._find_node_anywhere(state, target["node_id"])
    question = engine._find_question(node, target["question_id"])
    monkeypatch.setattr(engine, "_now_iso", lambda: "2026-12-08T12:00:00Z")
    engine.clear_rift(state, rift_id=target["id"], choice_index=(question["correct"] + 1) % 4)
    view = engine.build_campaign_view("test", state)
    assert len(view["weakness_rifts"]) == 2
    actual = next(r for r in view["weakness_rifts"] if r["id"] == target["id"])
    assert actual["origin"] == "incorrect" and actual["missed_at"] == "2026-12-08T12:00:00Z"
    assert view["weakness_rifts"][0]["id"] == target["id"]
    assert view["next_recommendation"]["rift_id"] == target["id"]
    assert view["next_recommendation"]["origin"] == "incorrect"
    assert view["learning_statistics"] == {"total_answers": 1, "correct_answers": 0,
                                           "incorrect_answers": 1, "attempt_accuracy_pct": 0.0}
    engine.clear_rift(state, rift_id=target["id"], choice_index=question["correct"])
    assert engine.next_recommendation(state)["rift_id"] != target["id"]
    assert engine.learning_statistics(state)["attempt_accuracy_pct"] == 50.0


def test_legacy_save_does_not_gain_a_fabricated_review_or_wrong_answer():
    state = small_course("arbiter")
    for field in ("generation_mode", "review_status", "authoring_profile", "warnings",
                  "omissions", "tool_calls", "source_manifest"):
        state.pop(field, None)
    for rift in state["weakness_rifts"]:
        rift.pop("origin")
        rift["missed_at"] = "2026-01-01T00:00:00Z"
    view = engine.build_campaign_view("legacy", state)
    assert view["generation_mode"] == "legacy"
    assert view["review_status"] == "legacy_unreviewed"
    assert view["authoring_profile"] is None
    assert all(r["origin"] == "legacy" and r["missed_at"] is None for r in view["weakness_rifts"])
    assert view["next_recommendation"]["origin"] == "legacy"
    assert all("origin" not in r for r in state["weakness_rifts"])
    assert view["learning_statistics"]["attempt_accuracy_pct"] is None


def test_public_provenance_projects_known_fields_without_private_payloads():
    state = small_course()
    node = state["chapters"][0]["nodes"][0]
    state["authoring_profile"] = {**authoring_profile("lumina"), "providerraw": "PRIVATE"}
    state["source_manifest"] = [{"source_id": "s1", "label": "Slide 1", "filename": "course.pptx",
                                  "page": 1, "kind": "image", "sha256": "a" * 64,
                                  "image_b64": "PRIVATE", "text": "PRIVATE", "correct": 2}]
    node["source_refs"] = [{"source_id": "s1", "kind": "image", "quote": "The arrow points east.",
                             "correct": 2, "explanation": "PRIVATE", "providerraw": "PRIVATE"}]
    state["tool_calls"] = [{"name": "analyze_image", "origin": "model", "status": "ok",
                             "duration_ms": 12.5, "chapter": 1, "repair_round": 0,
                             "arguments": {"api_key": "PRIVATE"}, "response": {"correct": 2}}]
    state["omissions"] = [{"scope": "source", "label": "Slide 2", "reason": "image_limit",
                            "source_id": "s2", "traceback": "PRIVATE"}]
    state["review_summary"] = {"nodes_reviewed": 2, "questions_reviewed": 4,
                                 "issue_codes": ["ambiguous_answer"], "raw": "PRIVATE"}
    view = engine.build_campaign_view("safe", state)
    assert "PRIVATE" not in json.dumps(view)
    assert view["source_manifest"][0]["page"] == 1
    assert view["chapters"][0]["nodes"][0]["source_refs"] == [
        {"source_id": "s1", "kind": "image", "quote": "The arrow points east."}]
    assert view["tool_calls"][0]["origin"] == "model"
    assert "correct" not in view["chapters"][0]["nodes"][0]["questions"][0]
    assert view["review_summary"]["questions_reviewed"] == 4
    view["source_manifest"][0]["label"] = "Changed"
    assert state["source_manifest"][0]["label"] == "Slide 1"


def test_omissions_keep_known_multiple_codes_and_hide_unknown_provider_text():
    state = small_course()
    state["omissions"] = [
        {"scope": "node", "label": "A topic", "reason": "invalid_source_reference,question_review_failed,profile_mismatch"},
        {"scope": "chapter", "label": "1", "reason": "Authorization: PRIVATE"},
        {"scope": "source", "label": "Figure", "reason": "offline_image_not_analyzed"},
    ]
    items = engine.build_campaign_view("test", state)["omissions"]
    assert items[0]["reason"] == "invalid_source_reference"
    assert items[0]["reason_codes"] == ["invalid_source_reference", "question_review_failed", "profile_mismatch"]
    assert items[1]["reason_codes"] == ["unavailable"]
    assert items[2]["reason_codes"] == ["offline_image_not_analyzed"]
    assert "PRIVATE" not in json.dumps(items)


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_two_node_study_course_has_reachable_quest_and_honest_answer_statistics(lang):
    state = small_course("axiom", lang=lang)
    quest, recruitment, _ = engine.compute_quests(state)
    assert quest["target"] == 2
    assert "矿场" not in recruitment["desc"] and "mine" not in recruitment["desc"]
    assert state["node_progress"][state["chapters"][0]["nodes"][0]["id"]]["mastery"] == 1
    assert engine.learning_statistics(state)["attempt_accuracy_pct"] is None
    for node in state["chapters"][0]["nodes"]:
        engine.comprehend_node(state, node["chapter_id"], node["id"])
        while state["node_progress"][node["id"]]["mastery"] < 2:
            engine.train_node(state, node["chapter_id"], node["id"])
    assert engine.compute_quests(state)[0]["completed"] is True
    assert engine.learning_statistics(state)["total_answers"] == 0
    node = state["chapters"][0]["nodes"][0]
    question = node["questions"][0]
    engine.train_node(state, node["chapter_id"], node["id"], question["id"], question["correct"])
    assert engine.learning_statistics(state)["total_answers"] == 1
    assert engine.learning_statistics(state)["correct_answers"] == 1


def test_current_goal_recommends_notes_or_practice_without_model_requests():
    preview = small_course("lumina")
    study = small_course("axiom")
    assert engine.next_recommendation(preview)["action"] == "read"
    assert engine.next_recommendation(study)["action"] == "train"
    original = engine.build_campaign_view("builtin", engine.create_campaign("lumina", content_lang="en"))
    assert original["generation_mode"] == "built_in"
    assert original["review_status"] == "original"
    assert original["authoring_profile"] is None

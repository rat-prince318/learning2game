"""Exercise the upload language contract from multipart input through the persisted campaign."""
from __future__ import annotations

import json
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from backend.rpg import noesis_course_language as language

from backend.main import create_app
from backend.rpg import noesis_ingest as ingest


def finish(client, job_id, lang):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        response = client.get(f"/rpg/noesis/ingest/{job_id}", params={"lang": lang})
        assert response.status_code == 200
        job = response.json()
        if job["status"] != "running":
            return job
        sleep(0.02)
    raise AssertionError("Test import did not finish")


def test_chinese_source_english_manual_resumes_after_quiz_repair(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(ingest, "resolve_llm_config", lambda: {"provider": "stub"})
    manual = {
        "intuition": "Retrieval brings relevant text into view.",
        "core": "Ground each claim in a retrieved passage.",
        "example": "Quote the provision that sets the filing deadline.",
        "pitfall": "A matching keyword alone does not establish the claim.",
        "source": "seminar.txt, section 1",
    }

    def generate(cfg, system, user_content, **kwargs):
        calls.append(system)
        if "node_quizzes" in system:
            return {"node_quizzes": [{"node_index": 0, "questions": [
                {"prompt": "What makes a claim verifiable?", "options": ["A quotation", "A guess", "A logit", "A token"],
                 "correct": 0, "hint": manual["core"], "explanation": manual["example"]},
                {"prompt": "What supports a filing deadline?", "options": ["A statute", "A header", "A color", "A typeface"],
                 "correct": 0, "hint": manual["core"], "explanation": manual["example"]},
            ]}]}
        assert "检索" in user_content
        # A mixed-language inline question is dropped and repaired in the requested language.
        return {"chapter_name": "Retrieval", "subtitle": "Checking legal evidence", "discipline": "Law",
                "nodes": [{"topic": "Retrieval", "facility_name": "Archive", "manual": manual,
                           "archetype": "Text & Interpretation",
                           "questions": [{"prompt": "检索到相关的法条后应当做什么？", "options": ["一", "二", "三", "四"],
                                          "correct": 0, "hint": "核验引文来源再回答。", "explanation": "检查原始证据。"}]}]}

    monkeypatch.setattr(ingest, "_call_llm_json", generate)
    with TestClient(create_app(data_dir=tmp_path, demo=True)) as client:
        job = client.post("/rpg/noesis/ingest", data={"lang": "en", "course_title": "Seminar"},
                          files={"files": ("seminar.txt", "用检索增强回答时应核对原始法条。".encode(), "text/plain")}).json()
        done = finish(client, job["job_id"], "en")
        assert done["status"] == "completed", done["error"]
        assert done["detected_genre"] == "Lecture notes"
        assert done["questions_authored"] == 2
        assert done["message"].startswith("Imported")
        zh = finish(client, job["job_id"], "zh")
        assert zh["message"].startswith("已导入") and zh["detected_genre"] == "课程讲义"
        assert done["campaign"]["course_title"] == "Seminar"
        view = client.get(f"/rpg/noesis/campaigns/{done['campaign_id']}?lang=en").json()
        assert view["content_lang"] == "en"
        node = view["chapters"][0]["nodes"][0]
        assert node["manual"] == manual
        assert node["questions"][1]["prompt"] == "What supports a filing deadline?"
        assert "correct" not in node["questions"][0]
        assert len(calls) == 2 and all("English" in system for system in calls)


def test_offline_saves_grounded_glossary_and_reports_cross_language_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest, "resolve_llm_config", lambda: None)
    definitions = ("Recall: Fraction of all relevant items retrieved.\n"
                   "Precision: Fraction of retrieved items that are relevant.\n"
                   "Specificity: Fraction of real negatives correctly excluded.\n"
                   "Accuracy: Fraction of examples classified correctly.")
    with TestClient(create_app(data_dir=tmp_path, demo=True)) as client:
        for lang in ("en", "zh"):
            first = client.post("/rpg/noesis/ingest", data={"lang": lang},
                                files={"files": ("metrics.txt", definitions.encode(), "text/plain")}).json()
            job = finish(client, first["job_id"], lang)
            if lang == "en":
                assert job["status"] == "completed", job
                assert job["nodes_extracted"] == 4 and job["questions_authored"] == 8
            else:
                assert job["status"] == "failed" and job["campaign_id"] is None
                assert "模型" in job["error"]
                assert "course model" in finish(client, first["job_id"], "en")["error"]



@pytest.mark.parametrize("text,lang,label,ok", [
    ("力量", "en", True, False),
    ("This sentence was written in English and contains one Han character 例", "zh", False, False),
    ("Read the passage “子曰：学而时习之” and identify the speaker.", "en", False, True),
    ("Lu Xun (鲁迅) wrote the story.", "en", False, True),
    ("Santiago Ramón y Cajal", "zh", True, True),
    ("玛丽·居里", "zh", True, True),
    ("A scalar product is computed as \\(a · b = |a||b|\\cos\\theta\\).", "en", False, True),
    ("CuSO4·5H2O", "zh", True, True),
    ("1 kg · m/s", "en", True, True),
    ("RNA", "zh", True, True),
    ("\\(F = ma\\)", "zh", True, True),
    ("Net force · Key facts", "en", True, False),
    ("课题·专题：速度与速率", "zh", False, False),
    ("Its contribution is not merely large but dominant.", "en", False, False),
    ("作用力不是质量，而是相互作用的量度。", "zh", False, False),
    ("速度不能超过真空光速。", "zh", False, True),
    ("A triangle cannot have two right angles.", "en", False, True),
])
def test_field_language_and_direct_prose(text, lang, label, ok):
    assert language.matches_language(text, lang, label=label) is ok


def test_wrong_manual_style_and_short_untranslated_answer_are_regenerated(monkeypatch):
    calls = []
    def generate(cfg, system, user, **kwargs):
        calls.append(system)
        question = {"prompt": "What stays constant in an isolated system?", "options": ["Total energy", "Speed", "Density", "Mass flow"],
                    "correct": 0, "hint": "Track all forms of energy.", "explanation": "An isolated system conserves total energy."}
        if '"revisions"' in system:
            assert list(json.loads(user).values()) == [{"field": "core", "text": "It is not merely kinetic but also potential."}]
            return {"revisions": {"0": "The total includes both kinetic and potential energy."}}
        if "node_quizzes" in system:
            return {"node_quizzes": [{"node_index": 0, "questions": [question, dict(question, prompt="What does energy conservation constrain?")]}]}
        manual = {"core": "Its total energy stays constant.", "example": "A spring exchanges potential and kinetic energy.",
                  "intuition": "Energy can change form.", "pitfall": "Include the whole system.", "source": "《力学》·第 2 页"}
        if len(calls) == 1:
            manual["core"] = "It is not merely kinetic but also potential."
        return {"chapter_name": "Energy", "nodes": [{"topic": "Energy", "manual": manual,
                "questions": [dict(question, options=["势能", "Speed", "Density", "Mass flow"])]}]}

    monkeypatch.setattr(ingest, "_call_llm_json", generate)
    chapter = ingest._author_window({"provider": "stub"}, 1, 1, [{"text": "能量守恒", "label": "《力学》"}],
                                    ("Textbook", "Extract the relevant concepts."), "en")
    assert len(calls) == 3
    assert chapter["nodes"][0]["manual"]["source"] == "《力学》·第 2 页"
    assert chapter["nodes"][0]["questions"][0]["options"][0] == "Total energy"


def test_quiz_retry_keeps_accepted_questions_and_targets_only_unfinished_topics(monkeypatch):
    manual = {k: "A larger sample can reduce sampling error." for k in ("core", "example", "intuition", "pitfall")}
    good = {"prompt": "What happens to the sample mean?", "options": ["Less variation", "Higher bias", "More bias", "A larger population"],
            "correct": 0, "hint": "Consider repeated sampling.", "explanation": "Averaging reduces sampling variation."}
    bad = dict(good, options=["方差", "Higher bias", "More bias", "A larger population"])
    requests = []

    def generate(cfg, system, user, **kwargs):
        if "node_quizzes" not in system:
            return {"chapter_name": "Sampling", "nodes": [
                {"topic": "Mean", "manual": manual.copy(), "questions": [dict(good)]},
                {"topic": "Variance", "manual": manual.copy(),
                 "questions": [dict(good), dict(good, prompt="What measures dispersion?")]},
            ]}
        requests.append(json.loads(user))
        candidate = bad if len(requests) == 1 else dict(good, prompt="Why take a larger sample?")
        return {"node_quizzes": [{"node_index": 0, "questions": [dict(good), candidate]}]}

    monkeypatch.setattr(ingest, "_call_llm_json", generate)
    chapter = ingest._author_window({"provider": "stub"}, 1, 1, [{"text": "Sample mean and sample variance", "label": "Notes"}],
                                    ("Lecture notes", "Study sampling."), "en")
    assert [list(row["node_index"] for row in batch) for batch in requests] == [[0], [0]]
    assert requests[1][0]["already_accepted"] == [good["prompt"]]
    assert [q["prompt"] for q in chapter["nodes"][0]["questions"]] == [good["prompt"], "Why take a larger sample?"]



def test_rewording_keeps_exact_equations_evidence_and_signed_quantities():
    before = r'The observation is not merely “stable” but steady at -5 °C when \(x=3\).'
    good = r'The observation reads “stable” and remains steady at -5 °C when \(x=3\).'
    assert language.valid_rewording(before, good, "en", False)
    for changed in (good.replace("-5 °C", "5 °C"), good.replace("°C", "°F"), good.replace("x=3", "y=3"),
                    good.replace("“stable”", "“unstable”")):
        assert not language.valid_rewording(before, changed, "en", False)

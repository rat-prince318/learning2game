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
    from noesis_model_fixture import install_provider
    def malformed(stage, payload, result):
        if stage == "author":
            result["nodes"][0]["questions"][0]["options"][0] = "中文答案"
        return result
    instances = install_provider(monkeypatch, transform=malformed)
    with TestClient(create_app(data_dir=tmp_path, demo=True)) as client:
        client.app.state.mode = "live"
        job = client.post("/rpg/noesis/ingest", data={"lang": "en", "course_title": "Seminar"},
                          files={"files": ("seminar.txt", "用检索增强回答时应核对原始法条和引文的出处。".encode(), "text/plain")}).json()
        done = finish(client, job["job_id"], "en")
        assert done["status"] == "completed", done
        assert done["questions_authored"] == 4 and done["generation_mode"] == "model"
        assert done["review_summary"]["repair_rounds"] == 1
        assert done["message"].startswith("Imported")
        assert finish(client, job["job_id"], "zh")["message"].startswith("已导入")
        view = client.get(f"/rpg/noesis/campaigns/{done['campaign_id']}?lang=en").json()
        assert view["content_lang"] == "en"
        assert all("correct" not in q for ch in view["chapters"] for n in ch["nodes"] for q in n["questions"])
        names = [t["name"] for t in done["tool_calls"]]
        assert "repair_course_chapter" in names and "blind_solve_course_questions" in names
        assert any("English" in c["messages"][1]["content"] for c in instances[0].calls if c["tools"] is None)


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
                assert job["status"] == "failed" and job["campaign"] is None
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
    from noesis_model_fixture import install_provider, CONFIG
    def malformed(stage, payload, result):
        if stage == "author":
            result["nodes"][0]["manual"]["core"] = "It is not merely kinetic but also potential."
        return result
    install_provider(monkeypatch, transform=malformed)
    units = ingest.parse_document_pages("notes.txt", b"Recall measures the fraction of all relevant items retrieved.", "en")
    chapter = ingest._author_window(CONFIG, 1, 1, units, ("Lecture notes", "Read the sources."), "en")
    assert len(chapter["nodes"]) == 2
    assert chapter["_metadata"]["review_summary"]["repair_rounds"] == 1
    assert all("not merely" not in n["manual"]["core"] for n in chapter["nodes"])


def test_quiz_retry_keeps_accepted_questions_and_targets_only_unfinished_topics(monkeypatch):
    from noesis_model_fixture import install_provider, CONFIG
    repairs = []
    def malformed(stage, payload, result):
        if stage == "author":
            result["nodes"][0]["questions"][0]["correct"] = 1
        if stage == "repair":
            repairs.append(payload)
        return result
    install_provider(monkeypatch, transform=malformed)
    units = ingest.parse_document_pages("notes.txt", b"Recall measures the fraction of all relevant items retrieved.", "en")
    chapter = ingest._author_window(CONFIG, 1, 1, units, ("Lecture notes", "Read the sources."), "en")
    assert len(chapter["nodes"]) == 2
    assert len(repairs) == 1
    assert [n["topic"] for n in repairs[0]["failed_nodes"]] == ["Recall"]
    assert repairs[0]["approved_topics"] == ["Precision"]
    assert repairs[0]["failed_nodes"][0]["review_findings"]["questions"]
    assert all("review_findings" not in node for node in chapter["nodes"])


def test_rewording_keeps_exact_equations_evidence_and_signed_quantities():
    before = r'The observation is not merely “stable” but steady at -5 °C when \(x=3\).'
    good = r'The observation reads “stable” and remains steady at -5 °C when \(x=3\).'
    assert language.valid_rewording(before, good, "en", False)
    for changed in (good.replace("-5 °C", "5 °C"), good.replace("°C", "°F"), good.replace("x=3", "y=3"),
                    good.replace("“stable”", "“unstable”")):
        assert not language.valid_rewording(before, changed, "en", False)

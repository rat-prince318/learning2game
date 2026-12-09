import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.rpg import chronicle_review as review
from backend.rpg.noesis_provider import NoesisProvider
from rpg_play_scenario import play


PATH = "/rpg/chronicle/study-review"


def payload(deck, *, qindex=0, lang="zh"):
    _, questions, keys = deck
    q = questions[qindex]
    return {"language": lang, "collected": [q["note"]], "answers": [{
        "question": q["id"], "choice": keys[q["id"]][0], "affirmed": False,
        "ever_correct": False, "ever_missed": True,
    }]}


def model(monkeypatch):
    calls = []
    def reply(self, instructions, evidence, **kwargs):
        calls.append(evidence)
        return {"steps": [{"note_id": evidence["topics"][0]["note_id"],
                           "practice": "Compare the two inscriptions.", "self_check": "Identify each date."}]}
    monkeypatch.setattr(NoesisProvider, "json", reply)
    monkeypatch.setenv("LLM_API_KEY", "local-test")
    return calls


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_review_uses_the_course_and_true_false_judgment(tmp_path, monkeypatch, lang):
    calls = model(monkeypatch)
    monkeypatch.setenv("EDUGAME_MODE", "live")
    with TestClient(create_app(data_dir=tmp_path)) as client:
        body = payload(review.builtin_deck(lang), lang=lang)
        reply = client.post(PATH, json=body)
        assert reply.status_code == 200, reply.text
        assert reply.json()["steps"][0]["note_id"] == body["collected"][0]
        evidence = calls[0]
        assert evidence["language"] == lang and evidence["attempted_count"] == 1
        assert evidence["topics"][0]["latest_errors"] == 1
        row = evidence["topics"][0]["sample"][0]
        assert row["true_false_judgment"] is False and row["selected_or_proposed"] == row["correct_answer"]
        assert row["latest_correct"] is False
        body["answers"][0]["question"] = "a-question-from-another-course"
        assert client.post(PATH, json=body).status_code == 422
        assert len(calls) == 1


def test_invented_model_citation_is_rejected_and_manual_retry_succeeds(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUGAME_MODE", "live")
    model(monkeypatch)
    with TestClient(create_app(data_dir=tmp_path)) as client:
        body = payload(review.builtin_deck("zh"))
        valid = NoesisProvider.json
        monkeypatch.setattr(NoesisProvider, "json", lambda *a, **k: {"steps":[
            {"note_id":"made-up","practice":"P","self_check":"C"}]})
        assert client.post(PATH, json=body).status_code == 503
        monkeypatch.setattr(NoesisProvider, "json", valid)
        assert client.post(PATH, json=body).status_code == 200


def test_offline_review_never_calls_provider(tmp_path, monkeypatch):
    calls = model(monkeypatch)
    monkeypatch.setenv("EDUGAME_MODE", "offline")
    with TestClient(create_app(data_dir=tmp_path)) as client:
        reply = client.post(PATH, json=payload(review.builtin_deck("en")))
        assert reply.status_code == 503 and reply.json()["error"]["message"] == "live_mode_required"
        assert not calls


def test_uploaded_session_review_uses_its_own_lecture(play, monkeypatch):
    calls = model(monkeypatch)
    client = play.client
    session = client.post("/rpg/expeditions", json={"game_ids":[play.game_id],"eight_chapters":True}).json()["session_id"]
    q = client.get(f"/rpg/expeditions/{session}/story-course").json()["questions"][0]
    # The fixture uses a fixed course author; enable only the summary's live transport here.
    monkeypatch.setattr(client.app.state, "mode", "live")
    body = {"session_id":session, "language":"en", "collected":[q["note"]],
            "answers":[{"question":q["id"], "choice":1, "ever_correct":False, "ever_missed":True}]}
    assert client.post(PATH, json=body).status_code == 200
    assert calls[0]["topics"][0]["sample"][0]["prompt"] == q["prompt"]

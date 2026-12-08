"""The new campaign can use a lecture commissioned by the original workbench."""
from fastapi.testclient import TestClient

from backend.main import create_app
from rpg_play_scenario import play


def test_chronicle_uses_source_questions_and_keeps_grading_after_restart(play, tmp_path):
    client = play.client
    expedition = client.post("/rpg/expeditions", json={"game_ids": [play.game_id], "eight_chapters": True})
    assert expedition.status_code == 201, expedition.text
    path = "/rpg/expeditions/" + expedition.json()["session_id"]
    result = client.get(path + "/story-course")
    assert result.status_code == 200, result.text
    deck = result.json()
    notes = {n["id"]: n for n in deck["notes"]}
    questions = {q["prompt"]: q for q in deck["questions"]}
    assert notes and questions
    play.lifespan.close()
    with TestClient(create_app(data_dir=tmp_path)) as resumed:
        assert resumed.get(path + "/story-course").json() == deck
        for scene in play.scenes:
            for card in scene["challenges"]:
                question = questions[card["prompt"]]
                assert set(question) == {"id", "note", "prompt", "options"}
                note = notes[question["note"]]
                assert (note["source"], note["quote"]) == (card["source_ref"], card["evidence"])
                right = next(i for i, option in enumerate(card["options"]) if option["id"] == card["correct_option_id"])
                for i in range(len(question["options"])):
                    grade = resumed.post(path + "/story-answer", json={"question_id": question["id"], "choice": i})
                    assert grade.status_code == 200
                    assert grade.json() == {"correct": i == right, "explanation": card["explanation"]}
        bad = resumed.post(path + "/story-answer", json={"question_id": "unknown-question", "choice": 0})
        assert bad.status_code == 404

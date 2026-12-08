"""The new campaign can use a lecture commissioned by the original workbench."""
import json

from fastapi.testclient import TestClient

from backend.db import connection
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


def test_story_activity_reuses_scoped_tool_events_and_survives_restart(play, tmp_path):
    client = play.client
    run = client.post("/rpg/expeditions", json={"game_ids": [play.game_id]}).json()
    path = f"/rpg/expeditions/{run['session_id']}/story-activity"
    jobs = client.get(path).json()["jobs"]
    assert [job["kind"] for job in jobs] == ["extraction", "planning", "generation"]
    assert all(set(job) == {"job_id", "kind", "status", "mode", "activity_events", "tool_calls"} for job in jobs)
    spans = [event for job in jobs for event in job["activity_events"]]
    assert all(event["mode"] == "offline" for event in spans)
    assert not any(event["kind"] == "model" for event in spans)
    tools = {event["tool"] for event in spans if event["state"] == "succeeded"}
    assert {"read_course_material", "rule_design_rpg_plan", "rule_generate_rpg_config", "check_rpg_config"} <= tools
    generation = next(e for e in spans if e["tool"] == "rule_generate_rpg_config" and e["state"] == "succeeded")
    assert generation["summary"]["question_count"] == 3
    assert not any(e["tool"] == "unknown_tool" for e in spans)
    assert client.get("/rpg/expeditions/missing/story-activity").status_code == 404

    # A separate draft using the same material did not contribute to this expedition.
    with connection(client.app, write=True) as conn:
        first = conn.execute("SELECT resource_id FROM jobs WHERE id=?", (jobs[0]["job_id"],)).fetchone()
        conn.execute("INSERT INTO jobs(id,kind,status,mode,game_type,resource_id,result_json) "
                     "VALUES('other-draft','planning','awaiting_confirmation','offline','rpg_quest',?,?)",
                     (first[0], json.dumps({"plan_id": "other-plan"})))
        # Some older RPG jobs kept verification events and a separate service-return log.
        checks = [event for event in jobs[2]["activity_events"] if event["tool"] == "check_output"]
        conn.execute("UPDATE jobs SET activity_json=? WHERE id=?", (json.dumps(checks), jobs[2]["job_id"]))
        # Simulate a pre-event-log course and verify only the old public summary is exposed.
        old = [{"name": "rule_design_rpg_plan", "status": "ok", "duration_ms": 1.5, "raw": "private material"}]
        conn.execute("UPDATE jobs SET activity_json='[]', tools_json=? WHERE id=?", (json.dumps(old), jobs[1]["job_id"]))
    assert "private material" not in client.get(path).text
    play.lifespan.close()
    with TestClient(create_app(data_dir=tmp_path)) as resumed:
        replay = resumed.get(path).json()["jobs"]
        assert [job["job_id"] for job in replay] == [job["job_id"] for job in jobs]
        assert "rule_generate_rpg_config" in {c["name"] for c in replay[2]["legacy_tool_calls"]}
        assert all(c["name"] != "check_output" for c in replay[2]["legacy_tool_calls"])
        assert replay[1]["activity_events"] == []
        assert replay[1]["tool_calls"] == [{"name": "rule_design_rpg_plan", "status": "ok", "duration_ms": 1.5}]

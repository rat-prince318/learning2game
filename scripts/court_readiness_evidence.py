"""Collect an offline, synthetic API learning round from a small authored lesson.

The private answer map is used only by this test driver to construct known actions.
The returned evidence contains public API results, never the private map or tokens.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.db import connection
from backend.main import create_app


LESSON = """Evaporation: Liquid water changes into water vapour at its surface when molecules escape.
Condensation: Water vapour cools and changes into liquid droplets.
Melting: Solid ice absorbs heat and changes into liquid water.
Freezing: Liquid water loses heat and changes into solid ice.
"""


@contextmanager
def environment_overrides(values):
    """Restore only keys we touch; preserve unrelated Windows empty-valued keys."""
    previous = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _check(condition, message):
    if not condition:
        raise AssertionError(message)


def _json(response, status=200):
    response.raise_for_status()
    _check(response.status_code == status, f"Expected HTTP {status}, got {response.status_code}.")
    return response.json()


def _job(client, response, expected):
    receipt = _json(response, 202)
    result = _json(client.get("/jobs/" + receipt["job_id"]))
    _check(result["status"] == expected, f"The local {result['kind']} job did not reach {expected}.")
    _check(result["mode"] == "offline", "Evidence must come from the explicit offline service.")
    return result


def collect(data_dir: Path) -> dict:
    """Use a fresh temporary SQLite store and return an explicitly synthetic record."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="court-readiness-", dir=data_dir) as temporary:
        # Mode is resolved while creating the app; restore the caller's environment immediately.
        with environment_overrides({"EDUGAME_MODE": "offline", "EDUGAME_SERVICE_FACTORY": ""}):
            app = create_app(data_dir=Path(temporary), demo=False)
        _check(app.state.mode == "offline" and app.state.services.live is False,
               "The evidence driver must not use model services.")
        with TestClient(app) as client:
            upload = _job(client, client.post("/materials", files={
                "file": ("authored-water-lesson.txt", LESSON.encode("utf-8"), "text/plain"),
            }), "completed")
            mid = upload["result"]["material_id"]
            knowledge = _json(client.get(f"/materials/{mid}/knowledge"))
            profiles = {
                "beginner_preview": {"learner_level": "beginner", "goal": "preview", "difficulty": "easy",
                                     "pair_count": 4, "question_language": "en"},
                "familiar_distinction": {"learner_level": "familiar", "goal": "distinguish", "difficulty": "hard",
                                         "pair_count": 4, "question_language": "en"},
            }
            plans = {}
            for name, preferences in profiles.items():
                planned = _job(client, client.post("/matching-plans", json={
                    "material_id": mid, "preferences": preferences,
                }), "awaiting_confirmation")
                plan = planned["result"]["plan"]
                for key in ("learner_level", "goal", "difficulty", "question_language"):
                    _check(plan[key] == preferences[key], f"The plan lost the {key} preference.")
                plans[name] = {"preferences": preferences, "plan": plan, "tool_calls": planned["tool_calls"],
                               "plan_id": planned["result"]["plan_id"]}

            selected = plans["familiar_distinction"]
            generated = _job(client, client.post("/games", json={
                "plan_id": selected["plan_id"], "confirmed": True,
            }), "completed")
            gid = generated["result"]["game_id"]
            game = _json(client.get(f"/games/{gid}"))
            session = _json(client.post(f"/games/{gid}/sessions"), 201)
            sid = session["session_id"]
            with connection(app) as conn:
                row = conn.execute("SELECT card_map_json,internal_json FROM games WHERE id=?", (gid,)).fetchone()
                private_map = json.loads(row["card_map_json"])
                private_game = json.loads(row["internal_json"])
            answers = {pair_id: card_id for card_id, pair_id in private_map["right"].items()}
            knowledge_by_pair = {pair["pair_id"]: pair["knowledge_id"] for pair in private_game["pairs"]}
            balls = game["left_cards"]
            first = balls[0]["id"]
            first_pair = private_map["left"][first]
            correct = answers[first_pair]
            wrong = next(option for option in game["court_options"][first] if option != correct)
            actions = []

            def act(action, payload):
                result = _json(client.post(f"/sessions/{sid}/{action}", json=payload))
                actions.append({"action": action, "request": payload, "result": result})
                return result

            wrong_payload = {"event_id": "synthetic-wrong", "left_id": first, "right_id": wrong}
            first_result = act("attempts", wrong_payload)
            _check(first_result["correct"] is False, "The intended wrong answer was not rejected.")
            # A lost receipt must replay exactly, without recording a second mistake.
            _check(_json(client.post(f"/sessions/{sid}/attempts", json=wrong_payload)) == first_result,
                   "Replaying an event changed its result.")
            act("hints", {"event_id": "synthetic-hint", "left_id": first})
            restored = _json(client.get(f"/sessions/{sid}"))
            _check(restored["mistakes"] == 1 and restored["hints_by_left_id"][first] == 1,
                   "Restored mistakes and hint count do not match the recorded actions.")
            _check(not restored["matched_cards"], "The unanswered ball was incorrectly marked complete.")
            _check(act("attempts", {"event_id": "synthetic-correct", "left_id": first,
                                     "right_id": correct})["correct"] is True, "The correct answer was rejected.")
            for i, ball in enumerate(balls[1:], start=1):
                _check(act("attempts", {"event_id": f"synthetic-other-{i}", "left_id": ball["id"],
                                         "right_id": answers[private_map["left"][ball["id"]]]})["correct"] is True,
                       "An intended correct answer was rejected.")

            report = _json(client.post(f"/sessions/{sid}/finish"))
            _check(_json(client.get(f"/sessions/{sid}/report")) == report, "The saved report changed on reload.")
            _check((report["matched_pairs"], report["valid_attempts"], report["mistakes"]) == (4, 5, 1),
                   "Unexpected completion or answer totals.")
            _check(report["first_attempt_accuracy"] == .75 and report["overall_attempt_accuracy"] == .8
                   and report["completion_rate"] == 1, "Unexpected learning report rates.")
            weak_id = knowledge_by_pair[first_pair]
            _check(report["weak_knowledge_ids"] == [weak_id], "Practice should target the one assisted/error concept.")
            practice_job = _job(client, client.post(f"/sessions/{sid}/practice"), "awaiting_confirmation")
            practice = practice_job["result"]["plan"]
            _check(weak_id in practice["knowledge_ids"] and len(practice["knowledge_ids"]) == 2,
                   "Practice must retain the weak concept and exactly one contrast concept.")
            for key in ("learner_level", "goal", "difficulty", "question_language"):
                _check(practice[key] == selected["preferences"][key], f"Practice did not inherit {key}.")

            return {
                "provenance": {
                    "mode": "offline", "behavior": "synthetic_api_behavior", "human_participants": 0,
                    "model_requests": 0,
                    "limitations": ["Actions are scripted and use the private answer map only inside the driver.",
                                    "Local rules validate integration and preference retention; they do not measure model quality or learning gains."],
                },
                "inputs": {"filename": "authored-water-lesson.txt", "text": LESSON,
                           "sha256": hashlib.sha256(LESSON.encode("utf-8")).hexdigest(), "profiles": profiles},
                "knowledge": knowledge, "plans": plans,
                "generation": {"mode": generated["mode"], "tool_calls": generated["tool_calls"]},
                "game": game, "actions": actions, "restored_after_error_and_hint": restored, "report": report,
                "practice": {"plan": practice, "tool_calls": practice_job["tool_calls"]},
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="Parent for a temporary, automatically removed test store.")
    args = parser.parse_args()
    print(json.dumps(collect(args.data_dir), ensure_ascii=False, indent=2))

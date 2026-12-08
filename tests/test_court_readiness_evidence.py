import json

from scripts.court_readiness_evidence import collect


def test_synthetic_court_evidence_covers_recovery_feedback_scope_and_profile_retention(tmp_path):
    result = collect(tmp_path)
    assert result["provenance"]["behavior"] == "synthetic_api_behavior"
    assert result["provenance"]["human_participants"] == result["provenance"]["model_requests"] == 0
    assert result["report"]["valid_attempts"] == 5
    assert len(result["practice"]["plan"]["knowledge_ids"]) == 2
    assert result["plans"]["beginner_preview"]["plan"]["difficulty"] == "easy"
    assert result["plans"]["familiar_distinction"]["plan"]["difficulty"] == "hard"
    assert result["practice"]["plan"]["difficulty"] == "hard"
    assert "delete_token" not in json.dumps(result)
    assert "card_map_json" not in json.dumps(result)
    assert list(tmp_path.iterdir()) == []

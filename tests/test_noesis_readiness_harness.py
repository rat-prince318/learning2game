"""Offline checks for evidence reproducibility and deliberate credential loading."""

import hashlib
import json
import os
import subprocess

import pytest

from scripts import verify_noesis_readiness as evidence


def test_missing_configuration_blocks_both_cases_and_existing_output_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "ensure_sources", lambda: [("lesson.md", b"lesson"), ("figure.png", b"figure")])
    monkeypatch.setattr(evidence, "source_preflight", lambda _: {"parser_units": 2, "chapter_windows": 1})
    monkeypatch.setattr(evidence, "git_snapshot", lambda *args: {"commit": "test"})
    monkeypatch.setattr(evidence, "collect_court", lambda _: {"model_requests": 0})
    monkeypatch.setattr(evidence.noesis_ingest, "resolve_llm_config", lambda: None)
    offline_calls = []

    def offline_case(app, *args):
        assert app.state.mode == "offline"
        offline_calls.append(app)
        return {"status": "completed", "synthetic_round_status": "passed", "usage": {"requests": 0}}

    monkeypatch.setattr(evidence, "collect_case", offline_case)

    def forbidden(*args, **kwargs):
        raise AssertionError("A blocked case must never start a worker.")

    monkeypatch.setattr(evidence.noesis_ingest, "start_ingest_job", forbidden)
    output = tmp_path / "blocked"
    result = evidence.run(output, live=True)
    assert result["model_requests"] == 0
    assert len(offline_calls) == 1 and result["noesis_offline"]["synthetic_round_status"] == "passed"
    assert [case["status"] for case in result["cases"]] == ["blocked", "blocked"]
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["live_attempted"] is False
    monkeypatch.setattr(evidence, "explicit_environment", forbidden)
    with pytest.raises(ValueError, match="new directory"):
        evidence.run(output, live=True, env_file=tmp_path / "should-not-be-read.env")


def test_default_run_saves_real_offline_noesis_round_without_resolving_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "SOURCES", tmp_path / "sources")
    monkeypatch.setattr(evidence, "git_snapshot", lambda *args: {"commit": "test"})
    monkeypatch.setattr(evidence, "collect_court", lambda _: {"model_requests": 0})
    monkeypatch.setattr(evidence, "POLL_SECONDS", 0.01)

    def forbidden():
        raise AssertionError("Offline checks must not resolve model credentials.")

    monkeypatch.setattr(evidence.noesis_ingest, "resolve_llm_config", forbidden)
    output = tmp_path / "offline"
    result = evidence.run(output)
    assert result["model_requests"] == 0
    assert result["noesis_offline"] == {"status": "completed", "synthetic_round_status": "passed"}
    assert all(case["status"] == "not_requested" for case in result["cases"])
    record = json.loads((output / "offline_noesis" / "synthetic-round.json").read_text(encoding="utf-8"))
    assert record["final_learning_statistics"]["total_answers"] == 3
    assert record["final_learning_statistics"]["correct_answers"] == 2
    assert record["additional_model_requests"] == record["human_participants"] == 0


def test_environment_file_is_opt_in_and_existing_environment_wins(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    file = tmp_path / ".env"
    file.write_text("NOESIS_LLM_API_KEY=fictional-file-value\nNOESIS_LLM_MODEL='fictional-model'\n", encoding="utf-8")
    monkeypatch.setenv("NOESIS_LLM_API_KEY", "fictional-existing-value")
    monkeypatch.delenv("NOESIS_LLM_MODEL", raising=False)
    values, metadata = evidence.explicit_environment(None)
    assert values == {} and metadata == {"explicit_file_loaded": False}
    values, metadata = evidence.explicit_environment(file)
    assert values == {"NOESIS_LLM_MODEL": "fictional-model"}
    assert metadata["source"] == ".env" and metadata["existing_environment_takes_precedence"]
    assert os.environ["NOESIS_LLM_API_KEY"] == "fictional-existing-value"
    assert "fictional" not in json.dumps(metadata)
    assert capsys.readouterr() == ("", "")
    with pytest.raises(ValueError, match="inside this project"):
        evidence.explicit_environment(tmp_path.parent / "outside.env")


def test_snapshot_hashes_tracked_changes_and_untracked_code_without_reading_env(tmp_path, monkeypatch):
    def git(*args):
        result = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                                cwd=tmp_path, capture_output=True)
        assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
        return result

    git("init", "-q")
    for path, content in {"backend/old.py": "old = True\n", ".env": "PRIVATE=fictional\n"}.items():
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
    git("add", ".")
    git("-c", "user.name=Evidence Test", "-c", "user.email=evidence@example.invalid", "commit", "-qm", "fixture")
    (tmp_path / "backend" / "old.py").write_text("old = False\n", encoding="utf-8")
    (tmp_path / "backend" / "new.py").write_bytes(b"new = True\n")
    (tmp_path / "backend" / "credentials.txt").write_text("PRIVATE=fictional-two\n", encoding="utf-8")
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    snapshot = evidence.git_snapshot("backend/credentials.txt")
    assert snapshot["dirty"] is True
    assert [row["path"] for row in snapshot["code_files"]] == ["backend/new.py", "backend/old.py"]
    assert snapshot["code_files"][0]["sha256"] == hashlib.sha256(b"new = True\n").hexdigest()
    (tmp_path / ".env").write_text("PRIVATE=changed-secret\n", encoding="utf-8")
    assert evidence.git_snapshot("backend/credentials.txt")["tracked_diff_sha256"] == snapshot["tracked_diff_sha256"]
    assert "fictional" not in json.dumps(snapshot) and "changed-secret" not in json.dumps(snapshot)

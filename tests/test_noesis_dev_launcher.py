"""The launcher must never reuse a normal server for a developer session."""
import io
import json
from pathlib import Path
import socket
from unittest.mock import Mock

import pytest
import run as launcher


def test_ready_checks_mode_in_addition_to_checkout_identity(monkeypatch):
    monkeypatch.setattr(launcher, "urlopen", lambda *a, **kw: io.BytesIO(json.dumps(
        {"service": "learning2game", "launcher_id": "test", "noesis_dev": False}).encode()))
    assert launcher.ready("http://test/", "test", False)
    assert not launcher.ready("http://test/", "test", True)
    assert not launcher.ready("http://test/", "another", False)


def test_occupied_port_is_reused_only_for_matching_service(monkeypatch):
    with socket.socket() as bound:
        bound.bind(("127.0.0.1", 0))
        bound.listen()
        port = bound.getsockname()[1]
        monkeypatch.setattr(launcher, "ready", lambda url, identity, mode: mode is True)
        assert launcher.choose_port(port, "test", True) == (port, True)
        with pytest.raises(OSError, match="in use"):
            launcher.choose_port(port, "test", False)


@pytest.mark.parametrize("dev", [False, True])
def test_launcher_selects_page_and_overrides_inherited_flag(monkeypatch, dev, tmp_path):
    monkeypatch.setenv("EDUGAME_NOESIS_DEV", "1")
    monkeypatch.setattr(launcher.sys, "argv", ["run.py"] + (["--noesis-dev"] if dev else []))
    monkeypatch.setattr(launcher, "choose_port", lambda *a: (8044, False))
    monkeypatch.setattr(launcher, "prepare_python", lambda: Path("python"))
    monkeypatch.setattr(launcher, "ready", lambda *a: True)
    process = Mock()
    process.poll.return_value = None
    process.wait.return_value = 0
    popen = Mock(return_value=process)
    monkeypatch.setattr(launcher.subprocess, "Popen", popen)
    browser = Mock()
    monkeypatch.setattr(launcher.webbrowser, "open", browser)
    class ImmediateThread:
        def __init__(self, target, **kwargs):
            self.target = target
        def start(self):
            self.target()
    monkeypatch.setattr(launcher.threading, "Thread", ImmediateThread)
    assert launcher.main() == 0
    assert popen.call_args.kwargs["env"]["EDUGAME_NOESIS_DEV"] == ("1" if dev else "0")
    browser.assert_called_once_with("http://127.0.0.1:8044/" + ("rpg/noesis/?dev=1" if dev else ""))

"""Launch the classroom web app on this computer (Python 3.11+)."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.request import urlopen
import webbrowser


ROOT = Path(__file__).resolve().parent


def prepare_python():
    env = ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    files = (ROOT / "requirements.txt", ROOT / "PartA" / "pyproject.toml")
    fingerprint = hashlib.sha256(b"\0".join(p.read_bytes() for p in files)).hexdigest()
    stamp = env / ".edugame-agent-requirements"
    if not stamp.is_file() or stamp.read_text() != fingerprint:
        if subprocess.run([str(python), "-m", "pip", "--version"], capture_output=True).returncode:
            subprocess.run([str(python), "-m", "ensurepip", "--upgrade"], check=True)
        subprocess.run([str(python), "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", "requirements.txt"], cwd=ROOT, check=True)
        stamp.write_text(fingerprint)
    return python


def ready(url, launch_id, noesis_dev=None):
    try:
        with urlopen(url + "health", timeout=1) as response:
            health = json.load(response)
            return (health.get("service") == "edugame-agent" and health.get("launcher_id") == launch_id
                    and (noesis_dev is None or health.get("noesis_dev") is noesis_dev))
    except (URLError, TimeoutError, ValueError, OSError, AttributeError):
        return False


def choose_port(requested, launch_id, noesis_dev=None):
    # An RPG checkout and a basketball checkout can be running at the same time.
    candidates = [requested] if requested is not None else range(8000, 8050)
    first_free = None
    for port in candidates:
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                if ready(f"http://127.0.0.1:{port}/", launch_id, noesis_dev):
                    return port, True
            else:
                if first_free is None:
                    first_free = port
    if first_free is not None:
        return first_free, False
    raise OSError("The requested port is in use." if requested is not None else "Ports 8000 through 8049 are in use.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int)
    parser.add_argument("--no-browser", action="store_true")
    entry = parser.add_mutually_exclusive_group()
    entry.add_argument("--noesis-dev", action="store_true", help="Open the isolated NOESIS developer panel.")
    entry.add_argument("--chronicle-ending", action="store_true", help="Preview the Chronicle's closing book in a separate save slot.")
    parser.add_argument("--source-data-dir", type=Path, help="Read course campaigns from this normal data directory.")
    parser.add_argument("--dev-data-dir", type=Path, help="Store NOESIS test saves in this separate directory.")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.exit(2, "Please run with Python 3.11 or later.\n")
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("Choose a port from 1 to 65535.")
    if not args.noesis_dev and (args.source_data_dir or args.dev_data_dir):
        parser.error("Data directory overrides require --noesis-dev.")
    child_env = {**os.environ, "EDUGAME_NOESIS_DEV": "1" if args.noesis_dev else "0"}
    if args.source_data_dir:
        child_env["EDUGAME_NOESIS_DEV_SOURCE_DIR"] = str(args.source_data_dir.resolve())
    if args.dev_data_dir:
        child_env["EDUGAME_NOESIS_DEV_DATA_DIR"] = str(args.dev_data_dir.resolve())
    identity = [str(ROOT), "noesis-dev" if args.noesis_dev else "normal",
                *(child_env.get(key, "") for key in ("EDUGAME_DATA_DIR", "EDUGAME_MODE",
                  "EDUGAME_NOESIS_DEV_SOURCE_DIR", "EDUGAME_NOESIS_DEV_DATA_DIR"))]
    launch_id = hashlib.sha256("\0".join(identity).encode("utf-8")).hexdigest()[:24]
    try:
        port, reuse = choose_port(args.port, launch_id, args.noesis_dev)
    except OSError as exc:
        parser.exit(2, f"{exc} Choose another port with --port.\n")
    url = f"http://127.0.0.1:{port}/"
    page_url = url
    if args.noesis_dev:
        page_url += "rpg/noesis/?dev=1"
    elif args.chronicle_ending:
        page_url += "rpg/chronicle.html?lang=zh&preview=book"
    if reuse:
        print(f"EduGame Agent: {page_url}", flush=True)
        if not args.no_browser:
            webbrowser.open(page_url)
        return 0
    python = prepare_python()
    cmd = [str(python), "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1",
           "--port", str(port)]
    if (ROOT / ".env").is_file():
        cmd += ["--env-file", ".env"]
    process = subprocess.Popen(cmd, cwd=ROOT, env={**child_env, "EDUGAME_LAUNCH_ID": launch_id})

    def announce():
        while process.poll() is None:
            if ready(url, launch_id, args.noesis_dev):
                print(f"EduGame Agent: {page_url}", flush=True)
                if not args.no_browser:
                    webbrowser.open(page_url)
                return
            time.sleep(0.25)

    threading.Thread(target=announce, daemon=True).start()
    try:
        return process.wait()
    except KeyboardInterrupt:
        if process.poll() is None:
            process.terminate()
        process.wait()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

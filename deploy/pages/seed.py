"""Build offline sample sessions with the course's own FastAPI routes."""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import sqlite3
import sys
from uuid import NAMESPACE_URL, uuid5

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def result(response):
    response.raise_for_status()
    return response.json()


def completed(client, receipt, expected="completed"):
    task = result(client.get("/jobs/" + result(receipt)["job_id"]))
    if task["status"] != expected:
        raise RuntimeError(f"Offline sample {task['kind']}: {task['status']}, {task.get('error')}")
    return task["result"]


def build_samples(folder: Path):
    if (folder / "edugame.sqlite3").exists():
        raise FileExistsError("Sample generation needs a fresh directory.")
    folder.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(ROOT), str(ROOT / "PartA/src")]
    os.environ["EDUGAME_MODE"] = "offline"
    for key in ("EDUGAME_SERVICE_FACTORY", "EDUGAME_DATA_DIR", "EDUGAME_NOESIS_DEV"):
        os.environ.pop(key, None)
    from backend.main import create_app

    fieldbook = (ROOT / "public/rpg/world/fieldbook.js").read_text("utf-8")
    notes = ast.literal_eval(fieldbook.split("const notes = ", 1)[1].split(";\n", 1)[0])
    books = {}
    courts = {}
    with TestClient(create_app(data_dir=folder, demo=False)) as client:
        for lang, col in (("zh", 0), ("en", 2)):
            text = "\n".join(row[col] + "：" + row[col + 1] for row in notes)
            file = (f"fieldbook-{lang}.txt", text.encode(), "text/plain")
            receipt = client.post("/materials", files={"file": file})
            completed(client, receipt)
            for difficulty in ("easy", "medium", "hard"):
                outline = result(client.post("/rpg/expedition-outline", json={
                    "sources": [{"material_id": result(receipt)["material_id"]}],
                    "eight_chapters": True, "concepts_per_volume": 4, "scenes_per_volume": 4,
                    "difficulty": difficulty, "question_language": lang,
                }))
                ids = []
                for volume in outline["volumes"]:
                    plan = completed(client, client.post("/rpg/plans", json=volume["plan_request"]),
                                     "awaiting_confirmation")
                    game = completed(client, client.post("/rpg/games", json={
                        "plan_id": plan["plan_id"], "confirmed": True,
                    }))
                    ids.append(game["game_id"])
                if len(ids) != 8:
                    raise RuntimeError("The built-in fieldbook must contain eight chapters.")
                books[f"{lang}.{difficulty}"] = ids
            courts[lang] = result(client.get("/court/warmup", params={"language": lang}))["game_id"]

    db = sqlite3.connect(folder / "edugame.sqlite3")
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN")
        db.execute("PRAGMA defer_foreign_keys=ON")
        # Keep the warmup URLs stable across site updates and existing IndexedDB saves.
        for lang, old in courts.items():
            stable = uuid5(NAMESPACE_URL, f"edugame-agent/court-warmup-v1/{lang}").hex
            db.execute("UPDATE games SET id=?, public_json=replace(public_json, ?, ?) WHERE id=?",
                       (stable, old, stable, old))
            db.execute("UPDATE plans SET game_id=? WHERE game_id=?", (stable, old))
            courts[lang] = stable
        db.execute("DELETE FROM jobs")
        db.execute("DELETE FROM pending_file_deletions")
        db.execute("UPDATE materials SET delete_token_hash=NULL, path='/data/uploads/' || id || '.txt'")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Invalid offline sample links")
        db.commit()
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("VACUUM")
    finally:
        db.close()
    (folder / "samples.json").write_text(json.dumps({"books": books, "courts": courts}), "utf-8")


if __name__ == "__main__":
    build_samples(Path(sys.argv[1]).resolve())

"""Serve a deterministic authored course in a dedicated browser-test source store."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
import uvicorn

from backend.db import connection
from backend.main import app
from backend.rpg.noesis_engine import create_campaign


if __name__ == "__main__":
    with TestClient(app):
        state = create_campaign("lumina", course_source="uploaded", course_title="Imported browser fixture")
        state["credits"] = 654
        state["chapters"][0]["nodes"][0]["manual"]["source"] = "fixture-notes.pdf page 7"
        with connection(app, write=True) as conn:
            conn.execute("""INSERT OR REPLACE INTO noesis_campaigns(id,faction_id,course_title,state_json)
                VALUES(?,?,?,?)""", ("nm-browser-imported", "lumina", state["course_title"], json.dumps(state)))
    uvicorn.run(app, host="127.0.0.1", port=5193)

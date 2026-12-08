"""Noesis persistence and source links, independent of the older RPG workflows."""

import json
from sqlite3 import Connection


class SourceMaterialMissing(ValueError):
    """A source was deleted before its new campaign could be saved."""


def store_campaign(conn: Connection, campaign_id: str, state: dict,
                   delete_token_hash: str | None = None) -> None:
    """Save one campaign and its source links in the caller's transaction."""
    material_ids = list(dict.fromkeys(state.get("material_ids") or []))
    for material_id in material_ids:
        if not conn.execute("SELECT 1 FROM materials WHERE id=?", (material_id,)).fetchone():
            raise SourceMaterialMissing("A source material was deleted. Upload it again before creating this course.")
    conn.execute(
        """INSERT INTO noesis_campaigns(id,faction_id,course_title,state_json,delete_token_hash)
           VALUES(?,?,?,?,?)""",
        (campaign_id, state["faction_id"], state["course_title"],
         json.dumps(state, ensure_ascii=False), delete_token_hash),
    )
    conn.executemany(
        "INSERT INTO noesis_campaign_materials(campaign_id,material_id) VALUES(?,?)",
        [(campaign_id, material_id) for material_id in material_ids],
    )


def backfill_material_links(conn: Connection) -> None:
    """Index legacy source IDs without rewriting old campaign or gameplay state."""
    for campaign_id, saved in conn.execute("SELECT id,state_json FROM noesis_campaigns").fetchall():
        try:
            state = json.loads(saved)
        except (TypeError, ValueError):
            continue
        material_ids = state.get("material_ids") if isinstance(state, dict) else None
        if not isinstance(material_ids, list):
            continue
        for material_id in material_ids:
            if isinstance(material_id, str):
                conn.execute(
                    """INSERT OR IGNORE INTO noesis_campaign_materials(campaign_id,material_id)
                       SELECT ?,id FROM materials WHERE id=?""", (campaign_id, material_id),
                )

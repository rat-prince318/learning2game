"""Language editions must share one campaign, one turn and one answer key."""

import json
import re
import sqlite3

from fastapi.testclient import TestClient

from backend.db import connection
from backend.main import create_app
from backend.rpg import noesis_catalog as catalog, noesis_engine as engine, noesis_i18n as i18n


def assert_english(payload):
    assert not re.search(r"[\u3400-\u9fff]", json.dumps(payload, ensure_ascii=False))


def test_english_catalog_and_all_answer_keys():
    assert_english(catalog.get_catalog_payload("en"))
    for faction_id in catalog.FACTIONS:
        view = engine.build_campaign_view("test", engine.create_campaign(faction_id, content_lang="en"))
        assert_english(view)

    for ch in catalog.BUILTIN_CHAPTERS:
        translated_nodes = i18n.BUILTIN_CHAPTERS_EN[ch["id"]]["nodes"]
        for node in ch["nodes"]:
            localized = translated_nodes[node["id"]]["questions"]
            assert [(q["id"], q["correct"]) for q in localized] == [(q["id"], q["correct"]) for q in node["questions"]]
            assert all(len(set(q["options"])) == 4 for q in localized)

    for aid, ally in catalog.ALLIES.items():
        translated = i18n.ALLIES_EN[aid]["trial_questions"]
        assert [(q["id"], q["correct"]) for q in translated] == [(q["id"], q["correct"]) for q in ally["trial_questions"]]


def test_switching_old_save_in_combat_and_at_settlement(tmp_path):
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        root = "/rpg/noesis"
        state = client.post(root + "/campaigns", json={"course_title": "My course"}).json()
        cid = state["campaign_id"]
        url = f"{root}/campaigns/{cid}"
        node = state["chapters"][0]["nodes"][0]
        client.post(url + "/battle/start", json={"node_id": node["id"]}).raise_for_status()
        before = client.post(url + "/battle/insight", json={"mode": "hint"}).json()["battle"]

        # Legacy DB records predate the language field and a stable intent key.
        with connection(app, write=True) as conn:
            row = conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (cid,)).fetchone()
            saved = json.loads(row["state_json"])
            saved.pop("lang")
            saved.pop("content_lang")
            saved["active_battle"]["enemy_intent"].pop("key")
            conn.execute("UPDATE noesis_campaigns SET state_json=? WHERE id=?", (json.dumps(saved), cid))

        view = client.post(url + "/language", json={"lang": "en"}).json()
        assert_english(view)
        assert view["lang"] == view["content_lang"] == "en"
        assert view["course_title"] == "My course"
        after = view["active_battle"]
        for key in ("battle_id", "turn", "enemy_hp", "player_hp", "energy", "eliminated_indices"):
            assert before[key] == after[key]
        assert after["current_question"]["id"] == before["current_question"]["id"]
        assert after["insight_hint"] != before["insight_hint"]
        assert "correct" not in after["current_question"]
        assert view["last_answer"] is None
        assert client.get(url).json()["lang"] == "en"
        error = client.post(url + "/switch-faction", json={"faction_id": "axiom"})
        assert error.status_code == 409
        assert_english(error.json())

        answers = {q["id"]: q["correct"] for n in catalog.BUILTIN_CHAPTERS[0]["nodes"] for q in n["questions"]}
        while True:
            qid = after["current_question"]["id"]
            turn = client.post(url + "/battle/turn", json={"action": "standard", "choice_index": answers[qid]}).json()
            assert turn["turn_events"]["correct"]
            assert_english(turn)
            after = turn["battle"]
            if after["status"] == "victory":
                break
            assert after["status"] == "ongoing"
        stats = turn["campaign"]["stats_log"]
        zh = client.post(url + "/language", json={"lang": "zh"}).json()
        assert zh["stats_log"] == stats
        assert zh["active_battle"] is None
        assert zh["settled_battle"]["current_question"]["id"] == qid
        assert zh["settled_battle"]["battle_id"] == before["battle_id"]
        assert zh["last_answer"]["question_id"] == qid
        assert re.search(r"[\u3400-\u9fff]", zh["last_answer"]["explanation"])
        assert zh["last_answer"]["explanation"] != turn["turn_events"]["explanation"]


def test_uploaded_save_keeps_authored_text_and_grade_when_ui_changes():
    chapters = catalog.get_builtin_chapters()[:1]
    chapters[0]["nodes"][0]["topic"] = "用户自己上传的概念"
    state = engine.create_campaign("arbiter", chapters, "文件名", course_source="uploaded")
    node = chapters[0]["nodes"][0]
    q = node["questions"][0]
    engine.train_node(state, chapters[0]["id"], node["id"], q["id"], q["correct"])
    engine.switch_language(state, "en")
    view = engine.build_campaign_view("uploaded", state)
    assert view["lang"] == "en" and view["content_lang"] == "zh"
    assert view["chapters"][0]["nodes"][0]["topic"] == node["topic"]
    assert view["last_answer"] == {"question_id": q["id"], "explanation": q["explanation"]}
    assert_english(view["faction"])
    assert_english(view["allies"])
    assert view["weakness_rifts"][0]["topic"] == node["topic"]



def test_saved_material_uses_bilingual_exam_wording_when_creating_english_campaign():
    zh = {"term": "惯性", "definition": "物体保持原有运动状态的性质。",
          "prompt": "以下哪种描述符合惯性？", "options": ["维持运动状态", "改变质量", "产生热量", "改变形状"],
          "hint": "考虑合外力为零的运动。", "explanation": "合外力为零时速度保持不变。"}
    en = {"term": "Inertia", "definition": "A tendency to preserve the current state of motion.",
          "prompt": "Which statement describes inertia?",
          "options": ["Velocity stays constant at zero net force.", "Mass falls.", "Heat builds up.", "Shape changes."],
          "hint": "Consider a system with zero net force.", "explanation": "Velocity stays constant when net force is zero."}
    item = {"knowledge_id": "k1", "term": zh["term"], "definition": zh["definition"], "source_ref": "p. 3",
            "exam_question": {"zh": zh, "en": en, "correct_index": 0}}
    conn = sqlite3.connect(":memory:")
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE materials (id TEXT, original_name TEXT, result_json TEXT)")
        conn.execute("INSERT INTO materials VALUES (?, ?, ?)", ("mat", "mechanics.pdf", json.dumps({"knowledge": [item]})))
        state = engine.build_campaign_from_materials(conn, ["mat"], "lumina", lang="en")
    finally:
        conn.close()
    view = engine.build_campaign_view("imported", state)
    assert_english(view)
    node = view["chapters"][0]["nodes"][0]
    assert node["topic"] == "Inertia"
    assert node["questions"][0]["prompt"] == en["prompt"]
    grade = engine.train_node(state, node["chapter_id"], node["id"], node["questions"][0]["id"], 0)
    assert grade["correct"] and grade["explanation"] == en["explanation"]

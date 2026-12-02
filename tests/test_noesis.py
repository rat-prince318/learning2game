"""Comprehensive unit & API tests for NOESIS MATRIX (《智域矩阵》) backend engine."""

from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient

from backend.db import connection
from backend.main import create_app
from backend.models import ExamQuestion, ExamWording, KnowledgeItem, MaterialResult
from backend.rpg import noesis_catalog, noesis_engine


def _correct_choice(app, campaign_id: str, node_id: str, question_id: str) -> int:
    """Helper for tests: look up the true answer index directly from stored campaign state."""
    with connection(app) as conn:
        row = conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (campaign_id,)).fetchone()
    state = json.loads(row["state_json"])
    _, nd = noesis_engine._find_node_anywhere(state, node_id)
    q = noesis_engine._find_question(nd, question_id)
    return int(q["correct"])


def _wrong_choice(app, campaign_id: str, node_id: str, question_id: str) -> int:
    correct = _correct_choice(app, campaign_id, node_id, question_id)
    return (correct + 1) % 4


class _StubCourseExtractor:
    """Deterministic extractor returning 6 rich KnowledgeItems (including one ExamQuestion)."""

    def extract(self, path):
        exam_q = ExamQuestion(
            zh=ExamWording(
                term="卡尔曼滤波",
                definition="一种在存在高斯噪声的线性动态系统中递归估计最优状态的贝叶斯滤波算法。",
                prompt="卡尔曼滤波在每个时间步递归更新状态估计时，包含哪两个交替阶段？",
                options=[
                    "先验预测（Predict）与观测校正（Update）",
                    "随机丢弃与卷积池化",
                    "静态排序与贪心合并",
                    "仅做一次离线最小二乘拟合",
                ],
                hint="先用动力学模型推演下一时刻，再用传感器观测修正。",
                explanation="卡尔曼滤波通过预测步推演先验分布，再用卡尔曼增益融合新观测完成更新。",
            ),
            en=ExamWording(
                term="Kalman Filter",
                definition="A recursive Bayesian estimator for linear-Gaussian dynamical systems.",
                prompt="Which two alternating stages form each Kalman filter recursion step?",
                options=[
                    "Prior prediction and measurement update",
                    "Random dropout and max pooling",
                    "Static sorting and greedy merge",
                    "One-shot offline least squares",
                ],
                hint="Propagate with dynamics, then correct using sensor readings.",
                explanation="The Kalman filter alternates predict and update steps weighted by the Kalman gain.",
            ),
            correct_index=0,
        )
        return MaterialResult(
            knowledge=[
                KnowledgeItem(
                    knowledge_id="k-kf",
                    term="卡尔曼滤波",
                    definition="在存在高斯噪声的线性动态系统中递归估计最优状态的贝叶斯滤波算法，公式 \\(\\hat{x}_{k|k} = \\hat{x}_{k|k-1} + K_k y_k\\)。",
                    source_ref="第 1 章 p.3",
                    example="无人车融合 IMU 推算与 GPS 测量定位。",
                    page=3,
                    exam_question=exam_q,
                ),
                KnowledgeItem(
                    knowledge_id="k-pid",
                    term="PID 控制器",
                    definition="通过比例（P）、积分（I）与微分（D）三项误差加权组合实现闭环反馈控制的经典机制。",
                    source_ref="第 1 章 p.7",
                    example="无人机悬停高度闭环稳态调节。",
                    page=7,
                ),
                KnowledgeItem(
                    knowledge_id="k-slam",
                    term="SLAM 同步定位与建图",
                    definition="机器人在未知环境中一边估计自身位姿一边构建环境地图的在线联合推断流程。",
                    source_ref="第 1 章 p.12",
                    example="扫地机器人激光雷达实时绘制户型图。",
                    page=12,
                ),
                KnowledgeItem(
                    knowledge_id="k-astar",
                    term="A* 启发式路径规划",
                    definition="结合已走代价 \\(g(n)\\) 与启发式估计 \\(h(n)\\) 计算 \\(f(n)=g(n)+h(n)\\) 的最优图搜索算法。",
                    source_ref="第 1 章 p.18",
                    example="仓储 AGV 在栅格地图中寻找最短无碰撞路径。",
                    page=18,
                ),
                KnowledgeItem(
                    knowledge_id="k-ekf",
                    term="扩展卡尔曼滤波 EKF",
                    definition="通过对非线性状态转移与观测函数进行一阶泰勒线性化（雅可比矩阵）扩展卡尔曼滤波的方法。",
                    source_ref="第 1 章 p.22",
                    page=22,
                ),
                KnowledgeItem(
                    knowledge_id="k-drift",
                    term="里程计累计漂移误差",
                    definition="纯靠轮速计或 IMU 积分推算位姿导致误差随时间不断累积发散的问题，需要闭环检测校正。",
                    source_ref="第 1 章 p.27",
                    page=27,
                ),
            ]
        )


# =============================================================================
# 1. CATALOG INTEGRITY TESTS
# =============================================================================

def test_catalog_integrity_factions_allies_bosses_and_36_nodes(tmp_path):
    # Static Python structure verification
    assert set(noesis_catalog.FACTIONS.keys()) == {"lumina", "axiom", "arbiter"}
    for f in noesis_catalog.FACTIONS.values():
        assert f["portrait"].endswith(".png")
        assert ".svg" not in f["portrait"]
        assert f["base_hp"] >= 12
        assert f["base_atk"] >= 2

    assert {"sora", "orion", "cmd_lumina", "cmd_axiom", "cmd_arbiter"} <= set(noesis_catalog.ALLIES.keys())
    for ally in noesis_catalog.ALLIES.values():
        assert ally["portrait"].endswith(".png")
        assert len(ally["trial_questions"]) == 2
        for tq in ally["trial_questions"]:
            assert len(tq["options"]) == 4
            assert len(set(tq["options"])) == 4
            assert 0 <= tq["correct"] <= 3

    assert set(noesis_catalog.BOSSES.keys()) == {"cipher", "arbiter_boss", "architect"}
    for b in noesis_catalog.BOSSES.values():
        assert b["portrait"].endswith(".png")
        assert ".svg" not in b["portrait"]

    chapters = noesis_catalog.BUILTIN_CHAPTERS
    assert len(chapters) == 6
    seen_node_ids = set()
    seen_q_ids = set()
    found_attention_formula = False

    for idx, ch in enumerate(chapters, start=1):
        assert ch["id"] == f"ch-{idx}"
        assert ch["index"] == idx
        assert ch["code"] == f"SECTOR {idx:02d}"
        assert ch["boss_id"] in noesis_catalog.BOSSES
        assert len(ch["pos3d"]) == 3
        nodes = ch["nodes"]
        assert len(nodes) == 6
        roles = [n["role"] for n in nodes]
        assert roles.count("beacon") == 2
        assert roles.count("mine") == 1
        assert roles.count("drill") == 2
        assert roles[-1] == "fortress"

        coords = [tuple(n["pos2d"]) for n in nodes]
        assert len(set(coords)) == 6  # no overlapping positions
        for x, y in coords:
            assert -1.0 <= x <= 1.0 and -1.0 <= y <= 1.0

        for nd in nodes:
            assert nd["id"] not in seen_node_ids
            seen_node_ids.add(nd["id"])
            assert nd["archetype"] in noesis_catalog.ARCHETYPES
            manual = nd["manual"]
            for stage in ("intuition", "core", "example", "pitfall", "source"):
                assert stage in manual and len(manual[stage].strip()) >= 8
            if "softmax" in manual["core"] and "\\sqrt{d_k}" in manual["core"]:
                found_attention_formula = True
            qs = nd["questions"]
            assert len(qs) >= 2
            for q in qs:
                assert q["id"] not in seen_q_ids
                seen_q_ids.add(q["id"])
                assert q["difficulty"] in {"easy", "medium", "hard"}
                assert len(q["options"]) == 4
                assert len(set(q["options"])) == 4
                assert 0 <= q["correct"] <= 3
                assert len(q["hint"].strip()) >= 4
                assert len(q["explanation"].strip()) >= 6

    assert len(seen_node_ids) == 36
    assert len(seen_q_ids) >= 72
    assert found_attention_formula

    # HTTP GET /rpg/noesis/catalog check
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        res = client.get("/rpg/noesis/catalog")
        assert res.status_code == 200
        body = res.json()
        assert len(body["factions"]) == 3
        assert len(body["allies"]) == 6
        assert len(body["bosses"]) == 3
        assert body["builtin_course"]["chapter_count"] == 6
        assert body["builtin_course"]["node_count"] == 36


# =============================================================================
# 2. THREE FACTIONS MECHANICAL DIFFERENCES
# =============================================================================

def test_three_factions_create_distinct_campaigns(tmp_path):
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        lumina = client.post("/rpg/noesis/campaigns", json={"faction_id": "lumina"}).json()
        axiom = client.post("/rpg/noesis/campaigns", json={"faction_id": "axiom"}).json()
        arbiter = client.post("/rpg/noesis/campaigns", json={"faction_id": "arbiter"}).json()

        # Lumina: preview flow
        assert lumina["credits"] == 100
        assert lumina["stats"]["max_hp"] == 14
        assert lumina["stats"]["atk"] == 2
        assert lumina["chapters"][0]["status"] == "active"
        assert lumina["chapters"][1]["status"] == "locked"
        ch1_beacons = [n for n in lumina["chapters"][0]["nodes"] if n["role"] == "beacon"]
        assert all(n["recommended"] for n in ch1_beacons)
        assert len(lumina["weakness_rifts"]) == 0
        assert len(lumina["quests"]) == 3

        # Axiom: study flow
        assert axiom["credits"] == 120
        assert axiom["stats"]["max_hp"] == 12
        assert axiom["stats"]["atk"] == 2
        assert axiom["chapters"][0]["nodes"][0]["mastery"] == 1
        assert axiom["chapters"][0]["nodes"][0]["comprehended"] is True
        # Because l1-n1 is already Lv.1, l1-n3 (mine) is unlocked immediately
        assert axiom["chapters"][0]["nodes"][2]["unlocked"] is True

        # Arbiter: review sprint flow
        assert arbiter["credits"] == 120
        assert arbiter["stats"]["max_hp"] == 12
        assert arbiter["stats"]["atk"] == 3
        assert arbiter["chapters"][0]["status"] == "active"
        assert arbiter["chapters"][1]["status"] == "active"
        assert len(arbiter["weakness_rifts"]) == 2
        # Arbiter can jump straight into fortress or any node in unlocked chapters
        assert arbiter["chapters"][0]["nodes"][5]["unlocked"] is True

        # GET campaign persistence
        fetched = client.get(f"/rpg/noesis/campaigns/{lumina['campaign_id']}")
        assert fetched.status_code == 200
        assert fetched.json()["campaign_id"] == lumina["campaign_id"]


# =============================================================================
# 3. COMPREHEND -> TRAIN (LV.3 CAP) -> MINE -> RECRUIT -> SQUAD -> SWITCH
# =============================================================================

def test_strategic_progression_caps_and_recruitment(tmp_path):
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        camp = client.post("/rpg/noesis/campaigns", json={"faction_id": "lumina"}).json()
        cid = camp["campaign_id"]

        # Comprehend beacon 1 -> rewards 25 credits for Lumina and unlocks mine (l1-n3)
        r1 = client.post(f"/rpg/noesis/campaigns/{cid}/comprehend", json={"chapter_id": "ch-1", "node_id": "l1-n1"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["result"]["reward_credits"] == 25
        assert d1["campaign"]["credits"] == 125
        assert d1["campaign"]["chapters"][0]["nodes"][2]["unlocked"] is True

        # Idempotent repeat comprehend does not re-farm credits
        r1_dup = client.post(f"/rpg/noesis/campaigns/{cid}/comprehend", json={"node_id": "l1-n1"}).json()
        assert r1_dup["result"]["already_comprehended"] is True
        assert r1_dup["result"]["reward_credits"] == 0
        assert r1_dup["campaign"]["credits"] == 125

        # Train l1-n1 via correct answers up to Lv.3 cap and verify anti-collapse cap!
        for step in range(4):
            q_id = "l1-n1-q1" if step % 2 == 0 else "l1-n1-q2"
            ans = _correct_choice(app, cid, "l1-n1", q_id)
            tr = client.post(
                f"/rpg/noesis/campaigns/{cid}/train",
                json={"chapter_id": "ch-1", "node_id": "l1-n1", "question_id": q_id, "choice_index": ans},
            )
            assert tr.status_code == 200
            body = tr.json()
            assert body["result"]["correct"] is True
            assert body["result"]["new_mastery"] == min(3, step + 1)
            if step == 3:
                assert body["result"]["at_cap"] is True
                assert body["campaign"]["chapters"][0]["nodes"][0]["mastery"] == 3

        # Mine on non-mine node fails cleanly with 400
        bad_mine = client.post(f"/rpg/noesis/campaigns/{cid}/mine", json={"node_id": "l1-n1"})
        assert bad_mine.status_code == 400

        # Mine on l1-n3 (unlocked mine) yields credits
        before_credits = client.get(f"/rpg/noesis/campaigns/{cid}").json()["credits"]
        m_res = client.post(f"/rpg/noesis/campaigns/{cid}/mine", json={"chapter_id": "ch-1", "node_id": "l1-n3"})
        assert m_res.status_code == 200
        assert m_res.json()["result"]["credits_gained"] >= 50
        assert m_res.json()["campaign"]["credits"] > before_credits

        # Recruit Sora with wrong trial answer -> fails without spending credits
        credits_now = m_res.json()["campaign"]["credits"]
        fail_rec = client.post(
            f"/rpg/noesis/campaigns/{cid}/recruit",
            json={"ally_id": "sora", "answers": [0, 0]},
        )
        assert fail_rec.status_code == 200
        assert fail_rec.json()["result"]["recruited"] is False
        assert fail_rec.json()["campaign"]["credits"] == credits_now

        # Recruit Sora with correct trial answers ([1, 1]) -> succeeds & auto-equips
        sora_ans = [q["correct"] for q in noesis_catalog.ALLIES["sora"]["trial_questions"]]
        ok_rec = client.post(
            f"/rpg/noesis/campaigns/{cid}/recruit",
            json={"ally_id": "sora", "answers": sora_ans},
        )
        assert ok_rec.status_code == 200
        ok_body = ok_rec.json()
        assert ok_body["result"]["recruited"] is True
        assert ok_body["campaign"]["equipped_ally"] == "sora"
        # Sora gives +2 HP (Lumina base 14 + 2 = 16, within 12..20 cap)
        assert ok_body["campaign"]["stats"]["max_hp"] == 16

        # Cannot recruit own faction commander
        own_cmd = client.post(f"/rpg/noesis/campaigns/{cid}/recruit", json={"ally_id": "cmd_lumina"})
        assert own_cmd.status_code == 400

        # Unequip & re-equip squad
        un_eq = client.post(f"/rpg/noesis/campaigns/{cid}/squad", json={"ally_id": None}).json()
        assert un_eq["campaign"]["equipped_ally"] is None
        assert un_eq["campaign"]["stats"]["max_hp"] == 14

        re_eq = client.post(f"/rpg/noesis/campaigns/{cid}/squad", json={"ally_id": "sora"}).json()
        assert re_eq["campaign"]["equipped_ally"] == "sora"

        # Switch faction cleanly to arbiter
        sw = client.post(f"/rpg/noesis/campaigns/{cid}/switch-faction", json={"faction_id": "arbiter"})
        assert sw.status_code == 200
        sw_camp = sw.json()["campaign"]
        assert sw_camp["faction_id"] == "arbiter"
        assert sw_camp["chapters"][1]["status"] == "active"
        assert len(sw_camp["weakness_rifts"]) >= 2


# =============================================================================
# 4. TACTICAL BATTLE: INSIGHT, DEFEND, ULTIMATE, ALLY ASSIST, PHASE 2, RIFT, CAPTURE
# =============================================================================

def test_tactical_battle_full_flow_lumina_and_ally(tmp_path):
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        camp = client.post("/rpg/noesis/campaigns", json={"faction_id": "lumina"}).json()
        cid = camp["campaign_id"]

        # Recruit Sora directly (enough credits: 100 >= 80)
        rec = client.post(f"/rpg/noesis/campaigns/{cid}/recruit", json={"ally_id": "sora"})
        assert rec.status_code == 200 and rec.json()["result"]["recruited"] is True

        # Start battle on fresh node l1-n1 -> Lumina passive grants 3 shield!
        st = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/start",
            json={"chapter_id": "ch-1", "node_id": "l1-n1", "mode": "standard"},
        )
        assert st.status_code == 200
        b = st.json()["battle"]
        assert b["player_shield"] == 3
        assert b["energy"] == 1
        assert st.json()["enemy_intent"]["type"] in {"normal_attack", "heavy_strike", "fortify", "disrupt"}
        assert "correct" not in b["current_question"]

        # Pre-answer /battle/insight (free first hint for Lumina!)
        ins = client.post(f"/rpg/noesis/campaigns/{cid}/battle/insight", json={"mode": "hint"})
        assert ins.status_code == 200
        ins_body = ins.json()["insight"]
        assert ins_body["energy_spent"] == 0
        assert len(ins_body["eliminated_indices"]) == 1
        assert ins_body["insight_hint"]

        # Turn 1: Wrong answer -> creates a Weakness Rift, combo resets to 0
        cq = ins.json()["battle"]["current_question"]
        wrong_idx = _wrong_choice(app, cid, cq["node_id"], cq["id"])
        t1 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "standard", "choice_index": wrong_idx},
        ).json()
        assert t1["turn_events"]["correct"] is False
        assert t1["turn_events"]["damage_dealt"] == 0
        assert t1["turn_events"]["explanation"]
        assert len(t1["campaign"]["weakness_rifts"]) == 1

        # Turn 2: Defend with correct answer -> gains +4 shield & +1 energy (now energy == 2)
        cq2 = t1["battle"]["current_question"]
        corr2 = _correct_choice(app, cid, cq2["node_id"], cq2["id"])
        t2 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "defend", "choice_index": corr2},
        ).json()
        assert t2["turn_events"]["correct"] is True
        assert t2["turn_events"]["shield_gained"] == 4
        assert t2["battle"]["energy"] == 2

        # Turn 3: Ally Assist (Sora) -> heals + purifies the 1 weakness rift + emits cutin!
        cq3 = t2["battle"]["current_question"]
        corr3 = _correct_choice(app, cid, cq3["node_id"], cq3["id"])
        t3 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "ally_assist", "choice_index": corr3},
        ).json()
        assert t3["turn_events"]["correct"] is True
        assert t3["turn_events"]["ally_triggered"]["id"] == "sora"
        assert t3["turn_events"]["cutin"]["cn"] == "跨界诊疗"
        assert t3["turn_events"]["rift_purified"] is True
        assert len(t3["campaign"]["weakness_rifts"]) == 0

        # Retreat works cleanly if battle is still ongoing
        if t3["battle"]["status"] == "ongoing":
            ret = client.post(f"/rpg/noesis/campaigns/{cid}/battle/retreat")
            assert ret.status_code == 200
            assert ret.json()["campaign"]["active_battle"] is None


def test_boss_phase2_axiom_overdrive_arbiter_rifts_and_chapter_capture(tmp_path):
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        # Use Arbiter to test double-reputation rift clear + fortress boss capture + Phase 2
        camp = client.post("/rpg/noesis/campaigns", json={"faction_id": "arbiter"}).json()
        cid = camp["campaign_id"]
        assert len(camp["weakness_rifts"]) == 2

        # Clear first rift with correct answer -> double reputation (+50)
        rift = camp["weakness_rifts"][0]
        r_ans = _correct_choice(app, cid, rift["node_id"], rift["question_id"])
        rc = client.post(
            f"/rpg/noesis/campaigns/{cid}/rift-clear",
            json={"rift_id": rift["id"], "choice_index": r_ans},
        )
        assert rc.status_code == 200
        rc_body = rc.json()
        assert rc_body["result"]["cleared"] is True
        assert rc_body["result"]["double_reputation"] is True
        assert rc_body["result"]["reputation_gained"] == 50

        # Switch to Axiom after unlocking nodes or stay Arbiter to defeat Ch-1 fortress (l1-n6, boss_hp=10)
        # First let's fight Ch-1 fortress as Arbiter and observe Phase-2 transition + victory + Ch-2 unlocked
        st = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/start",
            json={"chapter_id": "ch-1", "node_id": "l1-n6", "mode": "boss"},
        ).json()
        b = st["battle"]
        assert b["is_boss"] is True
        assert b["enemy_hp"] == 10
        assert b["enemy_shield"] == 2
        assert b["enemy_phase"] == 1

        saw_phase_change = False
        saw_cutin = False
        for _ in range(10):
            cq = b["current_question"]
            ans = _correct_choice(app, cid, cq["node_id"], cq["id"])
            action = "ultimate" if b["energy"] >= 2 else "standard"
            turn = client.post(
                f"/rpg/noesis/campaigns/{cid}/battle/turn",
                json={"action": action, "choice_index": ans},
            ).json()
            ev = turn["turn_events"]
            if ev["phase_changed"]:
                saw_phase_change = True
            if ev["cutin"]:
                saw_cutin = True
            b = turn["battle"]
            if b["status"] == "victory":
                assert turn["campaign"]["chapters"][0]["captured"] is True
                assert turn["campaign"]["chapters"][0]["status"] == "captured"
                assert turn["campaign"]["stats"]["max_hp"] == 13  # base 12 + 1 captured chapter
                break
        assert b["status"] == "victory"
        assert saw_cutin is True
        # Note: Boss HP=10 -> Turn 1 standard dmg 3 (breaks 2 shield + 1 hp -> 9 hp), Turn 2 ultimate pierces or drops <=5 -> phase shift or kill!
        # Let's also verify Phase-2 explicitly on Ch-2 Boss (boss_hp=12) using standard hits!
        st2 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/start",
            json={"chapter_id": "ch-2", "node_id": "l2-n6", "mode": "boss"},
        ).json()
        b2 = st2["battle"]
        for _ in range(12):
            cq = b2["current_question"]
            ans = _correct_choice(app, cid, cq["node_id"], cq["id"])
            # Use defend on heavy_strike to survive easily and standard otherwise to trigger Phase 2 smoothly
            action = "defend" if b2["enemy_intent"]["type"] == "heavy_strike" else "standard"
            turn = client.post(
                f"/rpg/noesis/campaigns/{cid}/battle/turn",
                json={"action": action, "choice_index": ans},
            ).json()
            if turn["turn_events"]["phase_changed"]:
                saw_phase_change = True
            b2 = turn["battle"]
            if b2["status"] == "victory":
                # Capturing 2nd chapter unlocks Ch-3 AND triggers Rival Invasion on Ch-1!
                assert turn["campaign"]["chapters"][1]["captured"] is True
                assert turn["campaign"]["chapters"][2]["status"] == "active"
                assert "ch-1" in turn["campaign"]["rival_invasions"]
                assert turn["campaign"]["chapters"][0]["invasion_active"] is True
                break
        assert b2["status"] == "victory"
        assert saw_phase_change is True


def test_axiom_theorem_overdrive_breaks_all_enemy_shield(tmp_path):
    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        camp = client.post("/rpg/noesis/campaigns", json={"faction_id": "axiom"}).json()
        cid = camp["campaign_id"]
        # Comprehend l1-n2, l1-n3, l1-n4, l1-n5 to unlock fortress l1-n6
        for nid in ("l1-n2", "l1-n3", "l1-n4", "l1-n5"):
            res = client.post(f"/rpg/noesis/campaigns/{cid}/comprehend", json={"chapter_id": "ch-1", "node_id": nid})
            assert res.status_code == 200

        st = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/start",
            json={"chapter_id": "ch-1", "node_id": "l1-n6", "mode": "boss"},
        ).json()
        b = st["battle"]
        assert b["enemy_shield"] == 2
        # Turn 1 defend to build energy to 2 while keeping boss shield intact or partial
        cq1 = b["current_question"]
        t1 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "defend", "choice_index": _correct_choice(app, cid, cq1["node_id"], cq1["id"])},
        ).json()
        assert t1["battle"]["energy"] == 2
        # Turn 2: Axiom Theorem Overdrive -> shatters all enemy shield + 2x burst damage!
        cq2 = t1["battle"]["current_question"]
        t2 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "ultimate", "choice_index": _correct_choice(app, cid, cq2["node_id"], cq2["id"])},
        ).json()
        assert t2["turn_events"]["correct"] is True
        assert t2["turn_events"]["cutin"]["en"] == "THEOREM OVERDRIVE"
        assert t2["turn_events"]["damage_dealt"] >= 4
        assert t2["turn_events"]["shield_broken"] is True


# =============================================================================
# 5. UPLOADED MATERIAL COMPILATION (POST /materials -> POST /rpg/noesis/campaigns)
# =============================================================================

def test_uploaded_material_compilation_end_to_end(tmp_path):
    app = create_app(data_dir=tmp_path, services=_StubCourseExtractor(), demo=False)
    with TestClient(app) as client:
        upload = client.post(
            "/materials",
            files={"file": ("robotics_notes.txt", "机器人感知与控制核心讲义：卡尔曼滤波、PID、SLAM、A*。".encode("utf-8"))},
        )
        assert upload.status_code == 202, upload.text
        mat_id = upload.json()["material_id"]
        job = client.get(f"/jobs/{upload.json()['job_id']}").json()
        assert job["status"] == "completed"

        created = client.post(
            "/rpg/noesis/campaigns",
            json={
                "faction_id": "lumina",
                "course_source": "uploaded",
                "material_ids": [mat_id],
                "course_title": "机器人感知与控制实战",
            },
        )
        assert created.status_code == 201, created.text
        camp = created.json()
        assert camp["course_source"] == "uploaded"
        assert camp["course_title"] == "机器人感知与控制实战"
        assert camp["material_ids"] == [mat_id]
        assert len(camp["chapters"]) == 1
        nodes = camp["chapters"][0]["nodes"]
        assert len(nodes) == 6
        assert nodes[-1]["role"] == "fortress"

        # Verify every compiled node has 4-stage manual & >=2 valid 4-option questions, and exam_question was reused!
        reused_exam = False
        for nd in nodes:
            for stage in ("intuition", "core", "example", "pitfall", "source"):
                assert len(nd["manual"][stage].strip()) >= 6
            assert len(nd["questions"]) >= 2
            for q in nd["questions"]:
                assert len(q["options"]) == 4
                assert len(set(q["options"])) == 4
                if any("先验预测（Predict）" in opt for opt in q["options"]):
                    reused_exam = True
        assert reused_exam is True

        # Verify gameplay (comprehend + Lumina omni_insight + battle turn) works seamlessly on uploaded course
        cid = camp["campaign_id"]
        first_node = nodes[0]
        comp = client.post(f"/rpg/noesis/campaigns/{cid}/comprehend", json={"node_id": first_node["id"]})
        assert comp.status_code == 200

        st = client.post(f"/rpg/noesis/campaigns/{cid}/battle/start", json={"node_id": first_node["id"]}).json()
        cq = st["battle"]["current_question"]
        ans = _correct_choice(app, cid, cq["node_id"], cq["id"])
        # Turn 1 standard -> energy rises from 1 to 2
        turn = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "standard", "choice_index": ans},
        )
        assert turn.status_code == 200
        assert turn.json()["turn_events"]["correct"] is True
        assert turn.json()["turn_events"]["damage_dealt"] >= 2
        assert turn.json()["battle"]["energy"] == 2

        # Turn 2: Pre-answer Lumina Omni-Insight -> consumes 2 energy, eliminates 1 wrong option, emits cutin,
        # and arms ultimate bonus on the subsequent answer without double-charging!
        omni = client.post(f"/rpg/noesis/campaigns/{cid}/battle/insight", json={"mode": "omni_insight"})
        assert omni.status_code == 200
        omni_body = omni.json()
        assert omni_body["insight"]["insight_armed"] is True
        assert omni_body["insight"]["cutin"]["en"] == "OMNI-INSIGHT"
        assert len(omni_body["insight"]["eliminated_indices"]) == 1
        assert omni_body["battle"]["energy"] == 0

        cq2 = omni_body["battle"]["current_question"]
        ans2 = _correct_choice(app, cid, cq2["node_id"], cq2["id"])
        turn2 = client.post(
            f"/rpg/noesis/campaigns/{cid}/battle/turn",
            json={"action": "standard", "choice_index": ans2},
        )
        assert turn2.status_code == 200
        t2_ev = turn2.json()["turn_events"]
        assert t2_ev["player_action"] == "ultimate"
        assert t2_ev["correct"] is True
        assert t2_ev["damage_dealt"] >= 4  # base 2 + 2 omni bonus
        assert t2_ev["cutin"]["en"] == "OMNI-INSIGHT"


# =============================================================================
# 6. UNIVERSAL INGESTION PIPELINE & LIVE PROGRESS BAR POLLING
# =============================================================================

def test_noesis_ingest_pipeline_and_unkeyed_exam_resilience(tmp_path, monkeypatch):
    from backend.rpg import noesis_ingest
    import time

    # Simulate deterministic fast LLM responses to test full 4-stage pipeline + progress polling
    monkeypatch.setattr(
        noesis_ingest,
        "resolve_llm_config",
        lambda: {"provider": "stub", "base_url": "http://stub", "api_key": "k", "model": "m", "vision_model": "m"},
    )

    def _fake_llm(cfg, system, user_content, *, max_tokens=4500):
        if "node_quizzes" in system:
            return {
                "node_quizzes": [
                    {
                        "node_index": i,
                        "questions": [
                            {
                                "difficulty": "easy",
                                "prompt": f"一质量为 \\(m=2\\,\\text{{kg}}\\) 的简谐振子劲度系数 \\(k=8\\,\\text{{N/m}}\\)，角频率 \\(\\omega\\) 为多少？（节点 {i}）",
                                "options": ["2 rad/s", "4 rad/s", "16 rad/s", "0.5 rad/s"],
                                "correct": 0,
                                "hint": "利用 \\(\\omega = \\sqrt{k/m}\\) 计算。",
                                "explanation": "代入 \\(\\omega = \\sqrt{8/2} = 2\\,\\text{rad/s}\\)。",
                            },
                            {
                                "difficulty": "medium",
                                "prompt": f"简谐运动位移为最大振幅 \\(x_m\\) 处时，系统机械能分布满足？（节点 {i}）",
                                "options": [
                                    "动能为零，弹性势能达到最大值 \\(\\frac{1}{2}kx_m^2\\)",
                                    "动能最大，势能为零",
                                    "总机械能随时间衰减为零",
                                    "加速度为零",
                                ],
                                "correct": 0,
                                "hint": "在最大位移处瞬时速度为零。",
                                "explanation": "端点处 \\(v=0\\)，全部机械能转化为势能 \\(\\frac{1}{2}kx_m^2\\)。",
                            },
                        ],
                    }
                    for i in range(4)
                ]
            }
        return {
            "chapter_name": "简谐振动与机械能守恒",
            "subtitle": "回复力定律与相位动力学推导",
            "discipline": "大学物理",
            "nodes": [
                {
                    "topic": f"简谐运动动力学核心 {i + 1}",
                    "facility_name": f"谐振信标{i + 1}",
                    "archetype": "公式与定理型",
                    "manual": {
                        "intuition": "就像弹簧拉着滑块在平衡位置两侧来回对称摆动，偏离越远拉回来的力越大。",
                        "core": "满足胡克型回复力 \\(F = -kx\\)，运动方程为 \\(x(t) = x_m \\cos(\\omega t + \\phi)\\)，其中 \\(\\omega = \\sqrt{k/m}\\)。",
                        "example": "当 \\(m=2\\,\\text{kg}, k=8\\,\\text{N/m}\\) 时，角频率 \\(\\omega = 2\\,\\text{rad/s}\\)。",
                        "pitfall": "切勿漏掉回复力公式中的负号，负号代表力始终指向平衡位置。",
                        "source": "大学物理期末试卷与讲义 第 1 节",
                    },
                }
                for i in range(4)
            ],
        }

    monkeypatch.setattr(noesis_ingest, "_call_llm_json", _fake_llm)

    # Unkeyed exam text that previously triggered legacy exam_material rejection!
    unkeyed_exam_doc = (
        "2026年春季学期《大学物理（力学）》期中考试试卷（闭卷，无答案卷）\n"
        "一、选择题（每题 5 分）\n"
        "1. 弹簧振子做简谐运动，已知质量 m 与劲度系数 k，求周期 T 与最大弹性势能。\n\n"
        "二、计算题（每题 20 分）\n"
        "2. 推导单摆在小角度近似下的角频率公式，并说明大角度时等时性为何失效。"
    ).encode("utf-8")

    app = create_app(data_dir=tmp_path, demo=False)
    with TestClient(app) as client:
        resp = client.post(
            "/rpg/noesis/ingest",
            data={"faction_id": "axiom", "course_title": "大学物理力学"},
            files=[("files", ("physics_midterm_unkeyed.txt", unkeyed_exam_doc, "text/plain"))],
        )
        assert resp.status_code == 202, resp.text
        job = resp.json()
        job_id = job["job_id"]

        for _ in range(50):
            job = client.get(f"/rpg/noesis/ingest/{job_id}").json()
            if job["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)

        assert job["status"] == "completed", job
        assert job["percent"] == 100
        assert job["nodes_extracted"] == 4
        assert job["questions_authored"] == 8
        camp = job["campaign"]
        assert camp["faction_id"] == "axiom"
        assert "识别出试卷" not in json.dumps(camp, ensure_ascii=False)
        assert "·" not in camp["course_title"]

        # Verify persisted campaign can launch battle cleanly
        cid = camp["campaign_id"]
        n0 = camp["chapters"][0]["nodes"][0]["id"]
        st = client.post(f"/rpg/noesis/campaigns/{cid}/battle/start", json={"node_id": n0})
        assert st.status_code == 200


def test_seven_material_genres_detection_and_boilerplate_filter():
    from backend.rpg import noesis_ingest

    assert noesis_ingest._is_boilerplate_text("图书在版编目（CIP）数据\nISBN 978-7-300-12345-6\n版权所有，侵权必究") is True
    toc_page = "\n".join(f"第{i}章 核心内容 ...................... {i * 12}" for i in range(1, 9))
    assert noesis_ingest._is_boilerplate_text(toc_page) is True
    assert noesis_ingest._is_boilerplate_text("牛顿第二定律指出物体加速度与合外力成正比：F = ma。") is False

    assert noesis_ingest.detect_material_genre(["有机化学教案.docx"], [{"text": "教学目标与学情分析、板书设计"}])[0] == "课程教案"
    assert noesis_ingest.detect_material_genre(["法考刷题试题册.docx"], [{"text": "练习题 1.1"}])[0] == "专项试题册"
    assert noesis_ingest.detect_material_genre(["内科学期末考试试卷.pdf"], [{"text": "密封线内不要答题"}])[0] == "考场试卷"
    assert noesis_ingest.detect_material_genre(["L2_Transformer.pptx"], [{"text": "Self-Attention"}])[0] == "课堂课件"
    assert noesis_ingest.detect_material_genre(["高数考前速记笔记.md"], [{"text": "口诀速记"}])[0] == "学习笔记"
    assert noesis_ingest.detect_material_genre(["宏观经济学教材.pdf"], [{"text": "第一章 第一节"}])[0] == "系统教材"
    assert noesis_ingest.detect_material_genre(["力学导论.pdf"], [{"text": "简谐运动微分方程推导"}])[0] == "课程讲义"



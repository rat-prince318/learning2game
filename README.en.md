[简体中文](README.md)　/　[English](README.en.md)　|　[Project overview](https://github.com/rat-prince318/learning2game/blob/main/README.en.md)

# 🌌 Noesis Matrix

**EduGame Agent**　|　AIE1903　|　`feature/noesis-matrix`

Explore a handout as a star map. Each sector represents a chapter, and each node represents a concept. Choose where to go next. Read a knowledge card before tackling an unfamiliar idea, challenge a guardian to test your understanding, or return to a question you missed last time.

[![Choosing a chapter on the course star map](docs/media/noesis-3d-map.webp)](docs/media/noesis-matrix-demo.mp4)

[▶ Star map and combat gameplay (38 s)](docs/media/noesis-matrix-demo.mp4)　|　[▶ A missed question from first attempt to successful retry (12 s)](docs/media/noesis-rift-review.mp4)

## 🧭 Pick a topic on the star map

Choose **Noesis Matrix** on the home screen, pick a faction and launch the built-in course or import a handout. Factions emphasize preview, in-depth study or revision. Your choice at import time influences the explanations and questions the agent writes. Select a chapter to enter its sector, inspect the available nodes and their mastery levels, and choose a topic.

## 📚 Read a knowledge card in the codex

Consider a question about why a language model splits text into subwords. Open the tokenization card for an explanation in plain language, then examine how the mechanism works, an example and a common mistake. The fourth panel identifies the course source. When an imported item carries a citation, expand the excerpt to check the handout. Start practice or enter the node battle from the same workspace.

![A selected concept and its four explanation panels in the codex](docs/media/noesis-codex.webp)

## ⚔️ Recruit a party and challenge a guardian

Open the scholar roster, complete a recruitment trial and add the scholar to your party. In a node battle, read the guardian’s intent, choose an attack, guard or faction skill, then answer to resolve the turn. Party members can provide support. Return with a different lineup to try the same node again.

[![The party attacks after a question is answered in a node battle](docs/media/noesis-node-battle.gif)](docs/media/noesis-matrix-demo.mp4)

## 🔁 Retry a missed question in Weakness Rifts

In the recording, the player misses a subword-tokenization question during codex practice. Open Weakness Rifts and the same item is at the front of the queue, labeled **Recorded mistake**. Read the hint and answer again. A correct retry clears the item. Starter exercises and reviews inherited from older saves have their own labels.

[![The recorded subword question in the review queue, with four options and a hint](docs/media/noesis-rift-review.webp)](docs/media/noesis-rift-review.mp4)

## 🚀 Launch the game

Install Python 3.11 or later and run `python run.py` from the repository root. On Windows, double-clicking `start.cmd` does the same thing. Select **Noesis Matrix** from the home screen or open `/rpg/noesis/` on the server address printed by the launcher. The built-in course is ready to play. For model-assisted course creation, configure the server using the [environment example](.env.example), set `EDUGAME_MODE=live` and restart.

## 🛠 Developer mode

To reproduce a boss fight or inspect its rewards, create a test save from the built-in course or copy the questions and progress from an ordinary save. Run the command below or double-click `start-noesis-dev.cmd` on Windows. Open **DEV** at the upper right and collapse it with Esc.

```shell
python run.py --noesis-dev
```

![The developer scene panel open alongside the star map](docs/media/noesis-dev-panel.webp)

| What to verify | What to do | What to inspect |
| --- | --- | --- |
| A node battle | Pick a chapter and node, enter combat and execute a correct or incorrect answer | Damage, attempt count and mistake records for the turn |
| Rewards and unlocks | Force victory or defeat to settle the battle | Rewards, chapters and save state. The answer count stays unchanged |
| Growth and party setup | Adjust mastery, reputation or compute, then return to the same node | Compare health and attack under the normal growth rules |
| A question’s source | Select an item in the inspector and compare the answer, explanation and source | Export a test-state JSON containing answers and progress |

Test changes go into the separate `.local/noesis-dev` store. Reset restores the initial snapshot and preserves the current interface language. The source database is read-only. To select another source, append `--source-data-dir` and the directory containing `edugame.sqlite3` to the launcher command.

## 📘 Course requirements

| Course requirement | Evidence in this branch |
| --- | --- |
| Motivation and setting | Students preview unfamiliar material, test understanding and retry mistakes using their own handouts. |
| Users and personalization | Faction choice sets the import goal. Mastery and recorded mistakes help players choose a next stop. |
| System and tools | Reading, visual extraction, writing, review and repair produce sourced notes and questions. |
| Workflow | Import gathers evidence, writes items and reviews them. Gameplay and test snapshots reuse the results. |
| Implementation | The map, codex, party, battles and rifts share a course and save. A separate test database supports reproduction. |
| Results and analysis | Check a card against its source and revisit questions actually missed during play. |
| Limits and privacy | Complex figures may need manual review. Live import sends relevant content to the configured provider. Test exports contain answers. |

[Course import and acceptance evidence](docs/noesis-acceptance.md)　|　[Developer panel guide](docs/noesis-developer-mode.md)　|　[Browser test scenarios](tests/browser/noesis-dev.spec.js)

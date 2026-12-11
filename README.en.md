[简体中文](README.md)　/　[English](README.en.md)　|　[Project overview](https://github.com/rat-prince318/learning2game/blob/main/README.en.md)

# 🌌 Noesis Matrix Developer Mode

**EduGame Agent**　|　AIE1903　|　`noesis-dev-mode`

Does a wrong answer enter the review rift? Which rewards appear after a chapter boss falls? Developer mode copies a course into a test save. Jump to a node, play a real turn, and reset to the same starting state. Below, the scene panel sits alongside the test save’s star map.

[![Browser test capture of the star map with the developer scene panel open](docs/media/noesis-dev-panel.webp)](docs/media/noesis-matrix-demo.mp4)

[▶ Watch the player-facing map and combat (38 s)](docs/media/noesis-matrix-demo.mp4)

## 🚀 Launch this branch

From a checkout of this branch, install Python 3.11 or later and run the following in the repository root. The first launch installs dependencies. Keep the terminal open and use the address it prints.

```shell
python run.py --noesis-dev
```

On Windows you can also double-click `start-noesis-dev.cmd`. The built-in test course works without a model key.

## 🧭 Open the panel for the first time

Create a test with the built-in course, or copy an imported course from the ordinary saves list. The copy includes its questions and current progress. Once inside a scene, open **DEV** at the upper right and collapse it with Esc. Ordinary startup disables the developer endpoints. Appending `?dev=1` to the URL alone leaves them disabled.

| What to verify | What to do in the panel | Where to look |
| --- | --- | --- |
| Turn resolution at a particular guard | Select the chapter and node, enter a standard or boss battle, and execute a correct or incorrect answer | Inspect turn damage, attempt count and mistake records |
| Rewards and chapter unlocks | Force a victory or defeat to settle the battle | Inspect rewards, chapters and save state. A forced result leaves the answer count unchanged |
| Growth effects on combat | Adjust mastery, reputation or compute and re-enter the same node | Compare health and attack calculated by the normal growth rules |
| Evidence behind a generated item | Select a question in the inspector | Compare the answer, explanation and source. Export test state as JSON if needed |

## 💾 Repeat a test with the same course

The source database is read-only. Changes go into the separate `.local/noesis-dev` store. Reset restores the snapshot taken when the test save was created and preserves the current interface language. Existing questions are copied, so testers can repeatedly change faction, party or combat state. For a source elsewhere, append `--source-data-dir` and the path to the directory containing `edugame.sqlite3` to the launcher command.

## 📘 Course requirements in this branch

| Course requirement | Evidence in this branch |
| --- | --- |
| Motivation and setting | Developers and TAs can reproduce a node or settlement directly. |
| Users and personalization | Copy the selected course and its progress to revisit the same question and save. |
| System and tools | Snapshots, scene jumps, real turns and item inspection are separate controls. |
| Workflow | Model generation belongs to course import. Copy and reset reuse the stored results. |
| Implementation | A dedicated launcher, isolated database and browser panel form the test environment. |
| Results and analysis | Browser tests cover desktop and mobile, settlement, export, reset and source-save protection. |
| Limits and privacy | Exported JSON contains answers and progress and is intended for test review. |

## 🔗 Further reading

- [Developer panel guide](docs/noesis-developer-mode.md)
- [Browser test scenarios](tests/browser/noesis-dev.spec.js)
- [Backend tests](tests/test_noesis_dev.py)

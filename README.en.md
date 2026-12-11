[简体中文](README.md)　/　[English](README.en.md)　|　[Project overview](https://github.com/rat-prince318/learning2game/blob/main/README.en.md)

# 🗺️ The Lantern Road (Original Edition)

**EduGame Agent**　|　AIE1903　|　`feature/lantern-road-original`

Defeat the guard at Willow Ferry and you return to the spot where the fight began. Walk to the exit and collect supplies to leave the chapter. This branch covers the original eight-map expedition, from Willow Ferry to the rooftop finale, with camp equipment and companion support along the way.

[![Atlas of the eight overhead maps](docs/media/lantern-chapter-atlas.webp)](docs/media/lantern-first-crossing.mp4)

[▶ Watch the first checkpoint battle, return and chapter crossing](docs/media/lantern-first-crossing.mp4)

## 🚀 Launch this branch

From a checkout of this branch, install Python 3.11 or later and run the following in the repository root. The first launch installs dependencies. Keep the terminal open and use the address it prints.

```shell
python run.py
```

On Windows you can also double-click `start.cmd`. The built-in course is available locally. For live model calls, configure the server provider in `.env`, set `EDUGAME_MODE=live` and restart.

## 🧭 Find the original game

Start the service, expand **Other editions** under The Lantern Road on the home screen, and choose the original. You can also open `/rpg/` on the running server. Choose a class and answer language, then bring one to eight files or use the built-in courier handbook.

1. **Explore.** Move with WASD or the arrows and interact with F. The gold objective and edge arrow point to the next stop. At the port, visit the lighthouse to check the depth and light the beacon before returning to the dock.
2. **Fight.** Pick an attack, guard or class skill, select an answer, then click the opponent. An ordinary patrol takes at least three rounds. Inspect the explanation after a mistake. The battle distinguishes source, application and tactical questions.
3. **Equip.** Open the pack with E. At camp, resupply, change equipment and choose a companion. The smith follows up a basic hit, while the lantern keeper helps build charge.
4. **Revisit.** The journal records sources, attempted concepts and correct answers. Take the same party into the Echo Tower, which keeps its own progress.

![An original field encounter with health bars, actions and a course question](docs/media/lantern-field-battle.webp)

## 📚 How a short handout fits eight maps

The built-in handbook contains 32 concepts and provides four battles per chapter. An imported course uses its accepted question count to place encounters. A short handout leaves room for scouting or repairing devices at some stops. The journal shows which questions reached the campaign and which still need a diagram or explanation.

## 📘 Course requirements in this branch

| Course requirement | Evidence in this branch |
| --- | --- |
| Motivation and setting | Learners revisit a course through a campaign and optional tower practice. |
| Users and personalization | Class, answer language, source material and attempts shape the run. |
| System and tools | Parsing, item admission, battle scoring and journal aggregation have distinct roles. |
| Workflow | Accepted material populates chapters. Combat feedback returns to the journal. |
| Implementation | Maps, battles and the tower share a party and track their scene progress. |
| Results and analysis | Inspect coverage by file and performance by concept. |
| Limits and privacy | Questions missing essential figures or conditions remain pending. Live mode transmits relevant excerpts. |

## 🔗 Further reading

- [Original game guide](docs/lantern-road.md)
- [Companions and Echo Tower](docs/rpg-tower-party.md)
- [Course formats and admission evidence](docs/course-rendering.md)

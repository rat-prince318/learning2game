[简体中文](README.md)　/　[English](README.en.md)　|　[Project overview](https://github.com/rat-prince318/learning2game/blob/main/README.en.md)

# 🏮 The Lantern Road Chronicle

**EduGame Agent**　|　AIE1903　|　`feature/lantern-chronicle`

In the Red Rivet Yard, the main rail is about to give way. Read a statement drawn from your course, judge it, then throw the switch before the cart reaches the break. The expedition has eight authored chapters. Change the handout and the field notes and encounter questions change with it.

[![The cart takes the siding as the black dragon hits the main line](docs/media/chronicle-mine-run.gif)](docs/media/lantern-chronicle-trailer.mp4)

[▶ Watch the one-minute Chronicle trailer](docs/media/lantern-chronicle-trailer.mp4)

## 🚀 Launch this branch

From a checkout of this branch, install Python 3.11 or later and run the following in the repository root. The first launch installs dependencies. Keep the terminal open and use the address it prints.

```shell
python run.py
```

On Windows you can also double-click `start.cmd`. The built-in course is available locally. For live model calls, configure the server provider in `.env`, set `EDUGAME_MODE=live` and restart.

## 🧭 From departure to the throne room

Choose **The Lantern Road** on the home screen. Start with the built-in Chinese history course or select **Use my course** to compile a handbook, then name the general. Move with WASD or the arrow keys, talk with F, and open the pack with E. After acquiring the old map, press M in the palace lanes to locate yourself.

| Scene | What the player does |
| --- | --- |
| Towns and skirmishes | Talk to people along the road and collect study notes. Open the handbook when a guard poses a question, then return to the same turn. |
| Red Rivet Yard | Choose rails at five junctions. Twice, a black dragon hits the main line. Judge a statement in ten seconds, then press the indicated arrow within three. Touch players can tap the arrow. A fall restarts that challenge. |
| Palace lanes and throne | Use the map to get past patrols and traps. Read the wind-up for breath, dives and shadow guards, then answer to dodge or counter. The king has 100 HP. A strength potion raises the next successful counter from 5 to 10 damage. |
| After the battle | Choose how the general responds to Chiling. After the epilogue closes, see the other ending or open the learning summary to match missed answers with handbook entries. |

![A close-range counter and the Dragon King's health bar](docs/media/chronicle-palace-counter.webp)

## 📖 How a question reaches the story

Open the **Tool journal** on the title screen to inspect what ran when your course was compiled. Notes collected on the road remain available during combat. The final summary brings notes and answers together. With a model configured, missed questions inform the review advice.

## 📘 Course requirements in this branch

| Course requirement | Evidence in this branch |
| --- | --- |
| Motivation and setting | Newcomers can collect explanations before facing an encounter. |
| Users and personalization | The course, answer language, collected notes and attempts shape each run. |
| System and tools | Course tools compile notes and questions. The journal shows calls and results. |
| Workflow | Material becomes entries, encounters consume questions, and the epilogue aggregates attempts. |
| Implementation | The campaign leads through the mine, infiltration, palace battle and branching epilogue. |
| Results and analysis | The summary puts notes, missed questions and review advice together. |
| Limits and privacy | Timed encounters also reflect reaction speed. Live mode sends relevant content to the configured provider. |

## 🔗 Further reading

- [Controls and chapters](docs/lantern-chronicle.md)
- [Course upload and tool journal video](docs/media/chronicle-tool-journal.mp4)
- [Music credits](public/rpg/chronicle/music/CREDITS.md)

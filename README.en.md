<div align="center">

<img src="public/favicon.svg" width="48" height="48" alt="" />

# EduGame Agent

**AIE1903 Exploring Artificial Intelligence | Four-person final project**

[简体中文](README.md)　/　[English](README.en.md)

**[Play all four games](https://tywh202.github.io/EduGame-Agent/?lang=en)**　 /　 [Course Studio](https://tywh202.github.io/EduGame-Agent/course/?lang=en)

[🏀 Basketball](#court)　 [🏮 The Lantern Road](#chronicle)　 [🌌 Noesis Matrix](#matrix)　 [🚀 Run](#start)　 [🛠 Tool trace](#tools)　 [📘 Course requirements](#brief)

**Final classroom demo (2 min)**　[Full quality](docs/media/classroom-pre/classroom-demo.mp4)　/　[Smaller download](docs/media/classroom-pre/classroom-demo-light.mp4)

</div>

A teacher selects the relevant pages from a handout and checks where a question came from. A learner chooses what to do with it. Five minutes left in class? Shoot a round of basketball. New to a chapter? Collect field notes as you explore. Revising for an exam? Choose a weak topic on the star map and challenge its guardian.

| 🏀 Basketball Matching | 🏮 The Lantern Road Chronicle | 🌌 Noesis Matrix |
| :---: | :---: | :---: |
| [![The ball leaves the player’s hands and arcs towards an answer hoop](docs/media/basketball-shot.gif)](docs/media/matching-basketball.mp4) | [![The mine cart takes the siding as a black dragon hits the main line](docs/media/chronicle-mine-run.gif)](docs/media/lantern-chronicle-trailer.mp4) | [![The party attacks a node guardian after the player answers](docs/media/noesis-node-battle.gif)](docs/media/noesis-matrix-demo.mp4) |
| [▶ Court demo (20 s)](docs/media/matching-basketball.mp4) | [▶ Chronicle trailer (60 s)](docs/media/lantern-chronicle-trailer.mp4) | [▶ Noesis demo (38 s)](docs/media/noesis-matrix-demo.mp4) |

<a name="court"></a>

## 🏀 Basketball Matching

**Choose Basketball Matching on the home screen and start the warm-up.** The question is printed on the ball in your hands. How much kinetic energy does a 2 kg basketball moving at 3 m/s have? Find the backboard marked **9 J**, get into position, charge your shot and release. The physics engine handles the backboard, rim and net. For an assisted shot, choose a backboard first.

| Part of a round | How to use it in class |
| --- | --- |
| **Prepare** | Upload a handout or exam, choose a language, goal and question count, then confirm the plan. Numerical options are checked for units and equivalent values. Conceptual questions can distinguish easily confused terms. |
| **Shoot** | Every ball has its own answer hoops. An air ball or a shot off the rim can be retaken. Scoring in a hoop with the wrong answer records a knowledge mistake. An expanded reading view fits longer questions and formulae. |
| **Review** | The report separates first-attempt accuracy from accuracy across all attempts. Learners can find the supporting passage and replay only the topics they struggled with. Teachers can use the same record for a class discussion. |

| 🎯 Read all of a ball’s answer choices | 📊 Inspect the report for that round |
| :---: | :---: |
| ![Expanded list of backboard answers on the court](docs/noesis-evidence/browser/last-ball-four-hoops.png) | ![Round report with answer metrics and a concept breakdown](docs/media/basketball-report.webp) |

[▶ Watch a shot, its ruling and the report](docs/media/matching-basketball.mp4)　[Controls and question checks](docs/matching-basketball.md)

<a name="chronicle"></a>

## 🏮 The Lantern Road Chronicle (remake)

**Choose The Lantern Road on the home screen. Select Use my course or start the built-in adventure.** Name the general and lead an expedition across eight chapters. Talk to people in town to collect explanations drawn from your course. When a guard challenges you, consult the notes before choosing an answer and striking back. Later, use the map obtained in the archive to avoid patrols and find the palace entrance.

- **Red Rivet rail yard.** The minecart switches to first person. Answer as you approach each of five junctions. When a black dragon dives at the main line, judge a statement in ten seconds, then hit the correct arrow within three seconds to switch onto the siding.
- **Palace duel.** Watch the king prepare a breath attack, dive or summon a dragon shade. Answer to dodge or counter. The next question appears with three seconds left on the first. A strength potion boosts a counter, a ward reduces damage and a bandage restores health.
- **The final book.** Each ending has its own illustrated page. The book closes after the last passage over the map. Open the other ending or the learning summary, which pairs your handbook with the answers from this run. In live mode the model proposes a follow-up exercise and self-check for topics you missed.

| 🛤️ The cart clears the collapsing main line | 🐉 A close-range counter with 5 HP left on the king |
| :---: | :---: |
| ![The black dragon smashes the rail as the cart takes the left siding](docs/media/chronicle-mine-switch.webp) | ![The general swings at the dragon king in the palace](docs/media/chronicle-palace-counter.webp) |

[🎬 Watch a course upload in the tool journal](docs/media/chronicle-tool-journal.mp4)　[Controls, ending preview and soundtrack](docs/lantern-chronicle.md). The original expedition is available under **Other editions** on the same tile.

<a name="matrix"></a>

## 🌌 Noesis Matrix

**Choose Noesis Matrix on the home screen, then choose a faction and course.** Each course becomes a star map. Zoom out to see its chapters or enter a sector and inspect a topic. A tokenization node, for example, lets you investigate what a model counts as a token. Read its explanation and examples or challenge the guardian to check how well you understand the concept.

| Faction | What the agent teaches from the same material | How it plays |
| --- | --- | --- |
| 🌱 **Lumina Vanguard / Preview** | Introduces prerequisite terms and notation with one-step examples | Enter a new topic’s first fight with a shield. Read the explanation before taking on the guardian. |
| ⚙️ **Axiom Array / Deep study** | Explains intermediate steps, mechanisms and the conditions a method requires | Formula and mechanism answers deal bonus damage. Consecutive correct answers build resonance. |
| 🎯 **Aegis Arbiter / Revision** | Compares confusing concepts, boundary cases and applications that combine topics | Begin with revision rifts and revisit the questions in your weakness list. |

**From the map to the fight.** Open a node in the codex for an intuitive explanation, mechanism, example and common pitfall. Expand its citation to locate the evidence. Recruit scholars and equip a teammate to gain an assist in combat. Choose an attack, defence or faction skill based on the opponent’s next move. A missed question enters a weakness rift for later practice. The map shows mastery per node so you can choose where to go next. The faction selected at import shapes the generated course and its review criteria. Switching faction in an existing save changes gameplay and recommendations.

| 📚 Read a topic in the codex | ⚔️ Read the enemy’s intent and choose an action |
| :---: | :---: |
| ![A knowledge entry and its explanations in the codex](docs/media/noesis-codex.webp) | ![Noesis combat with both opponents, tactical actions and the question](docs/media/noesis-spine-battle.webp) |

[▶ Watch Noesis Matrix in action](docs/media/noesis-matrix-demo.mp4)　[Course import, privacy and evaluation](docs/noesis-acceptance.md)　[Developer mode](docs/noesis-developer-mode.md)

<a name="start"></a>

## 🚀 Run the project

Install **Python 3.11 or later**, download the repository and double-click `start.cmd` on Windows. On other systems, run the command below from the repository root. The first run needs an internet connection to install dependencies. The launcher opens a browser and prints the actual address. Keep the terminal open during play.

```shell
python run.py
```

Start with a built-in course or use local mode for supported materials. For real model calls, configure the provider in the server’s `.env`, set `EDUGAME_MODE=live` and restart. Live court generation also uses Node.js 22 or later to validate formulae. The running server lists its mode at `/health` and exposes interactive API documentation at `/docs`. [Environment settings](.env.example)　[Upload limits and storage](docs/integration.md)

<a name="tools"></a>

## 🛠 Follow a handout through the tools

Try the included [bounded queue handout](docs/noesis-evidence/sources/bounded-containers.zh.md) and [queue diagram](docs/noesis-evidence/sources/queue-state.png). The text explains first-in, first-out order. The diagram labels the front, the rear, three elements and the capacity. A learner can reason about what happens on the next insertion, then check the diagram for the condition their answer depends on.

| When | Tool and purpose | Result used by the next stage |
| --- | --- | --- |
| A teacher or learner uploads pages | The reader extracts text, tables, page locations and usable images. When configured, a vision model interprets visible relationships | Source-linked passages and figures. Front matter and administrative text can be filtered |
| The learner chooses a language and goal | Extraction and deduplication tools group concepts, conditions and objectives. The planner selects scope, relations and question count | The basketball studio asks the learner to confirm the plan. Noesis builds nodes around the chosen study path |
| The game needs exercises | The agent invokes generation, validation and repair. Tools check options, answer keys, provenance and representation | Questions that the game can grade, explanations the player can use and sources they can revisit |
| The learner answers | Grading records choices, outcomes and retries. Reports aggregate the evidence. The Chronicle passes the run’s results to its review model | A record of what to reread, which errors to practise and how to self-test |

Open the tool journal to see running and completed calls and inspect checks or repairs. A built-in course identifies its source. In one live basketball run the reading, confirmation and generation stages recorded 11, 8 and 20 events. One live Noesis preview import produced one chapter, two nodes and four questions. A separate revision import stopped after truncated model output. Event counts and HTTP requests are measured separately. [Raw tool events](docs/tool-activity-evidence/live-01/summary.json) | [Multimodal inputs, results and failure case](docs/noesis-evidence/live-02/README.md)

<a name="brief"></a>

## 📘 Course requirements

| Course requirement | How EduGame Agent addresses it |
| --- | --- |
| 1. Motivation and setting | Learners can use the same handout to prepare for class or revise for an exam. A newcomer can read field notes before answering, while a returning player can revisit missed questions. |
| 2. Users and personalization | Teachers can select a page range. Students choose their answer language and, in Noesis Matrix, a faction for preview, in-depth study or revision. |
| 3. System and tools | The document reader and visual interpretation tools extract material with source references. The agent uses it to plan exercises, generate questions and check answers. |
| 4. Tool-calling workflow | The tool journal lists the calls triggered by an upload in order, with results for each step and records of repair attempts when a step fails. |
| 5. Working prototype | The four browser games share a FastAPI backend. SQLite stores progress and answer records. |
| 6. Results and analysis | The basketball report distinguishes first-attempt accuracy from accuracy across all attempts. The Noesis import records include generated content and a failed run in which the model output was cut short. |
| 7. Limitations, privacy and future work | Complex diagrams can be misread. In model mode, relevant excerpts go to the selected provider. The effect on student learning still needs to be measured in the classroom. |

## 🔎 Data, limits and verification

- Local uploads and records live under `.local/`. Model mode sends relevant material or images to the configured provider. The checked-in samples can be used for a classroom demonstration. Seek consent before uploading material containing a classmate’s personal information.
- Reports describe performance on the exercises attempted. Check sources, formulae and answer uniqueness before classroom use. Software tests and evidence of improved student learning answer different questions.
- The six long-lived branches are `main` (project entry point), `feature/matching-basketball`, `feature/lantern-road-original` (original expedition), `feature/lantern-chronicle` (remake), `visualization` and `feature/noesis-matrix` (Noesis Matrix). Developer mode has a separate test database. [Developer mode](docs/noesis-developer-mode.md)
- To run development checks, use `python -m pip install -r requirements-dev.txt`, `python -m pytest -m "not live"`, `npm ci`, `npm test` and `npm run test:e2e`. Browser tests require a compatible Playwright browser. [Engineering acceptance](docs/acceptance.md) | [Tool visibility and test scope](docs/tool-activity.md)

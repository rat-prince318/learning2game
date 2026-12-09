<div align="center">

# EduGame Agent

**AIE1903 Exploring Artificial Intelligence | Four-person final project**

[简体中文](README.md)　/　[English](README.en.md)

[Run the project](#run-the-project) | [Four games](#four-games) | [A tool trace](#follow-a-handout-through-the-tools) | [Course brief](#course-brief-and-team-roles)

</div>

Two students can bring the same handout and need very different things. A newcomer can collect explanations and consult them during a fight. A student revising for an exam can head straight to the court or select a weak topic on the star map. A teacher can choose the source pages, check where a question came from and use the result in class. The source material, goal, language, difficulty and the learner’s own answers shape the experience.

[![Watch the one-minute Lantern Road Chronicle gameplay trailer](docs/media/lantern-chronicle-trailer.webp)](docs/media/lantern-chronicle-trailer.mp4)

[One-minute gameplay trailer](docs/media/lantern-chronicle-trailer.mp4) | [Watch a course upload and inspect the tools’ results](docs/media/chronicle-tool-journal.mp4)

## Run the project

Install **Python 3.11 or later**, download the repository and double-click `start.cmd` on Windows. On any supported system you can run the command below from the repository root. The first run needs an internet connection to install dependencies. The launcher opens your browser and prints the actual address. Keep the terminal open while you play.

```shell
python run.py
```

To preview the final book directly, double-click `preview-chronicle-ending.cmd` or run `python run.py --chronicle-ending`. The launcher finds an available port and uses a separate preview save.

Start with a built-in course, or use the default local mode for supported materials. For real model calls, configure the provider in the server’s `.env`, set `EDUGAME_MODE=live` and restart. Provide models that support the required text or image inputs and structured output or tool calling. The running server lists its mode at `/health` and exposes interactive API documentation at `/docs`. [Environment settings](.env.example) | [Upload limits and storage](docs/integration.md)

## Four games

| Where to enter | What the player does | How it supports learning |
| --- | --- | --- |
| **Basketball Matching**. Select the basketball tile | Read the question on the ball, aim at the basket with the matching answer and shoot | A missed shot can be retaken. The report distinguishes a wrong answer from a missed basket and links back to the source |
| **The Lantern Road, original**. Expand **Other editions** under the expedition tile | Explore eight pixel-art chapter maps, find clues, consult the field journal and fight guards | Notes collected along the way help in encounters. Camp gives players a place to revisit weak concepts |
| **The Lantern Road Chronicle, remake**. Select the expedition tile | Switch minecart tracks under pressure, sneak into the palace and counter the dragon king. The final chronicle records the ending you reached | Reopen the handbook and review the answers from this run. In live mode the model suggests what to study next |
| **Noesis Matrix**. Select the star-map tile | Choose a preview, study or revision faction, read knowledge cards, recruit allies and challenge bosses | Each node tracks progress. Mistakes return in the rifts for targeted practice |

| Basketball Matching | The Lantern Road, original | Noesis Matrix |
| --- | --- | --- |
| ![The question-bearing basketball and answer hoops](docs/media/basketball-court.webp) | ![The player and map at Willow Ferry](docs/media/lantern-road.webp) | ![A course represented as a star map](docs/media/noesis-3d-map.webp) |

[Court controls](docs/matching-basketball.md) | [Original expedition](docs/lantern-road.md) | [Chronicle controls and music](docs/lantern-chronicle.md) | [Noesis import and evaluation](docs/noesis-acceptance.md)

## Follow a handout through the tools

Try the included [bounded queue handout](docs/noesis-evidence/sources/bounded-containers.zh.md) and [queue diagram](docs/noesis-evidence/sources/queue-state.png). The text explains first-in, first-out order. The diagram labels the front, the rear, three elements and the capacity. A learner can reason about what happens on the next insertion, then check the diagram for the condition their answer depends on.

| When | Tool and purpose | Result used by the next stage |
| --- | --- | --- |
| A teacher or learner uploads pages | The reader extracts text, tables, page locations and usable images. When configured, a vision model interprets visible relationships | Source-linked passages and figures; front matter and administrative text can be filtered |
| The learner chooses a language and goal | Extraction and deduplication tools group concepts, conditions and objectives. The planner selects scope, relations and question count | The basketball studio asks the learner to confirm the plan. Noesis builds nodes around the chosen study path |
| The game needs exercises | The agent invokes generation, validation and repair. Tools check options, answer keys, provenance and representation | Questions that the game can grade, explanations the player can use and sources they can revisit |
| The learner answers | Grading records choices, outcomes and retries. Reports aggregate the evidence. The Chronicle passes the run’s results to its review model | A record of what to reread, which errors to practise and how to self-test |

Open the tool journal to see running and completed calls and inspect checks or repairs. A built-in course identifies its source. In one live basketball run the reading, confirmation and generation stages recorded 11, 8 and 20 events. One live Noesis preview import produced one chapter, two nodes and four questions. A separate revision import stopped after truncated model output. Event counts and HTTP requests are measured separately. [Raw tool events](docs/tool-activity-evidence/live-01/summary.json) | [Multimodal inputs, results and failure case](docs/noesis-evidence/live-02/README.md)

## Course brief and team roles

The instructor asks each group to identify **a specific user or real setting**, explain why personalization matters, and show how a multimodal agent coordinates tools with distinct responsibilities. The demonstration should connect input, intermediate tool outputs and a useful result. The suggested report is a **single-column PDF of at least six pages** with each member’s contribution identified.

| Suggested report section | Evidence to present |
| --- | --- |
| 1. Motivation and scenario | Compare two learners using the same handout for a first encounter and for exam revision |
| 2. Users and personalization | Follow a teacher selecting pages, a student choosing a language or faction, and a player practising missed concepts |
| 3. System and tools | Describe the document reader, visual interpretation, extraction, planner, generator, validator, grader and study review |
| 4. Calling workflow | Trace one upload. Explain why each tool ran and what happened when a call failed |
| 5. Implementation and prototype | Show the FastAPI service, SQLite persistence, the four browser games and one complete upload-to-review path |
| 6. Results and analysis | Include original evidence, extracted notes, actual gameplay, incorrect answers, review output and a failed example |
| 7. Limits, privacy and improvements | Discuss ambiguous diagrams, truncated output, teacher review, cross-subject evaluation and how to measure student learning |

| Role | Engineering responsibility |
| --- | --- |
| A, agent development | Planning, function calling, game content generation, validation and repair |
| B, knowledge processing | File parsing, concepts and definitions, objectives and source locations |
| C, game development | Playable interactions, matches and encounters, feedback and results |
| D, integration | Uploads, FastAPI, SQLite, resumable sessions, reports, integration and deployment |

Add the members’ names and concrete implementation and testing contributions to the final report. The instructor also asked groups to send their roster and leader to the TA; consultation during December 5–13 is hosted by the TA.

## Data, limits and verification

- Local uploads and records live under `.local/`. Model mode sends relevant material or images to the configured provider. The checked-in samples can be used for a classroom demonstration. Seek consent before uploading material containing a classmate’s personal information.
- Reports describe performance on the exercises attempted. Check sources, formulae and answer uniqueness before classroom use. Software tests and evidence of improved student learning answer different questions.
- The six long-lived branches are `main` (Noesis Matrix and the integrated entry point), `feature/matching-basketball`, `feature/rpg-battle-frontend` (original expedition), `feature/lantern-chronicle` (remake), `visualization` and `noesis-dev-mode`. Developer mode has a separate test database. [Developer mode](docs/noesis-developer-mode.md)
- To run development checks, use `python -m pip install -r requirements-dev.txt`, `python -m pytest -m "not live"`, `npm ci`, `npm test` and `npm run test:e2e`. Browser tests require a compatible Playwright browser. [Engineering acceptance](docs/acceptance.md) | [Tool visibility and test scope](docs/tool-activity.md)

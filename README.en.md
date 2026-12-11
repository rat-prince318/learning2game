[简体中文](README.md)　/　[English](README.en.md)　|　[Project overview](https://github.com/rat-prince318/learning2game/blob/main/README.en.md)

# 🔎 Tool Activity

**EduGame Agent**　|　AIE1903　|　`visualization`

What is happening while an uploaded handout is processing? Open the activity record to see whether extraction has returned, which chapters are running in parallel, and what the reviewer sent back for repair. The image shows the tool journal opened from the Chronicle title screen.

[![Saved course compilation events in the Chronicle tool journal](docs/media/chronicle-journal-view.webp)](docs/media/chronicle-tool-journal.mp4)

[▶ Watch a course upload and the journal being reopened](docs/media/chronicle-tool-journal.mp4)

## 🚀 Launch this branch

From a checkout of this branch, install Python 3.11 or later and run the following in the repository root. The first launch installs dependencies. Keep the terminal open and use the address it prints.

```shell
python run.py
```

On Windows you can also double-click `start.cmd`. The built-in course is available locally. For live model calls, configure the server provider in `.env`, set `EDUGAME_MODE=live` and restart.

## 🧭 Three places to watch

| Where to open it | What appears |
| --- | --- |
| Basketball Matching → course studio | Expand the activity under creation progress. Follow reading and planning, confirm the plan, then watch generation. The report also covers feedback and focused practice. |
| The Lantern Road Chronicle → title screen → Tool journal | Upload course material and inspect individual calls. Reopen the journal to see saved results. The built-in history course identifies its source. |
| Noesis Matrix → import a course → call flow and results | Inspect generation, review and repair by chapter. After saving, reopen the record from Study notes → Course sources and checks. |

## 🧪 Read a real trace

One basketball run recorded **11 ingestion events, 8 planning events and 20 generation events**. A start, a return and a model wait can each produce an event. Model request counts are tracked separately. After a tool returns, open its review result to see how many items passed and how many need revision.

A Noesis observation retained 43 events, including a repair-scope error. The job was still running when observation ended, so its final outcome is unknown. [Inspect the original summary for both observations](docs/tool-activity-evidence/live-01/summary.json)

## ⚙️ Where events come from

The backend emits events at the execution point. The browser pairs starts and returns by `span_id`, relates nested calls by `parent_span_id`, and groups concurrent work by chapter. Refreshing restores retained records. Older courses with only a static log display that log.

## 📘 Course requirements in this branch

| Course requirement | Evidence in this branch |
| --- | --- |
| Motivation and setting | Teachers can inspect how material became a game. Students can follow progress. |
| Users and personalization | Inspect the chapters and repair rounds for a particular course import. |
| System and tools | Tool executions, program checks and model waits are identified separately. |
| Workflow | Each execution has a start and outcome. Review findings are shown separately. |
| Implementation | The studio, journal and star-map importer share event semantics. |
| Results and analysis | Compare the displayed stage counts with saved event summaries. |
| Limits and privacy | Public fields exclude credentials, raw messages and answer keys. Each job retains up to 2,400 events. |

## 🔗 Further reading

- [Event contract and collection limits](docs/tool-activity.md)
- [Shared display component](public/js/tool-activity.js)
- [Chronicle journal integration](public/rpg/chronicle/course-desk.js)

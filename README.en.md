[简体中文](README.md)　/　[English](README.en.md)　|　[Project overview](https://github.com/rat-prince318/learning2game/blob/main/README.en.md)

# 🏀 Basketball Matching

**EduGame Agent**　|　AIE1903　|　`feature/matching-basketball`

The ball carries the question. Each backboard carries a possible answer. For a 2 kg ball moving at 3 m/s, calculate its kinetic energy, find the hoop marked 9 J, and take the shot. A teacher can bring a different handout and use the same court for terminology, concepts or calculations.

[![A shot in flight](docs/media/basketball-shot.gif)](docs/media/matching-basketball.mp4)

[▶ Watch the court and the post-game report (20 s)](docs/media/matching-basketball.mp4)

## 🚀 Launch this branch

From a checkout of this branch, install Python 3.11 or later and run the following in the repository root. The first launch installs dependencies. Keep the terminal open and use the address it prints.

```shell
python run.py
```

On Windows you can also double-click `start.cmd`. The built-in course is available locally. For live model calls, configure the server provider in `.env`, set `EDUGAME_MODE=live` and restart. Live basketball generation also uses Node.js 22 or later for formula validation.

## 🎯 Play a round

Choose **Basketball Matching** on the home screen and start the four-ball warm-up. Move with WASD, aim with a right-button drag or the arrow keys, then hold the left mouse button or Space to charge and release to shoot. Press R to retrieve the ball. Open the backboard list for a closer look at the options, or select one and take an assisted shot.

**A missed shot can be retrieved. Scoring in the wrong hoop records an incorrect answer.** The report keeps first-attempt accuracy separate from accuracy across all attempts, so a successful retry remains visible.

![Post-game accuracy, attempts and topic breakdown](docs/media/basketball-report.webp)

## 📚 Bring a handout to the court

1. Open the course creation studio, upload a handout or exam, and choose the language and practice goal.
2. Inspect the concepts extracted from the source and confirm the scope and question count. Numerical items are checked for units, formula rendering and equivalent answers.
3. After playing, open the report to find missed concepts and their sources. Start a focused round to revisit those topics.

## 📘 Course requirements in this branch

| Course requirement | Evidence in this branch |
| --- | --- |
| Motivation and setting | A teacher can close a lesson with a four-ball concept check. |
| Users and personalization | The handout, goal and answer language shape the round. Attempts determine the retry set. |
| System and tools | Source reading, concept extraction, question generation and option checks produce inspectable results. |
| Workflow | Extraction follows upload, generation follows plan approval, and scoring follows a basket. |
| Implementation | The browser simulates shots. The server stores sessions and answers. |
| Results and analysis | Compare first-attempt accuracy, all-attempt accuracy and individual answers. |
| Limits and privacy | Live generation sends selected material to the configured provider. Shooting skill can also affect performance. |

## 🔗 Further reading

- [Controls and question checks](docs/matching-basketball.md)
- [Question generation](backend/basketball_questions.py)
- [Court physics](public/matching/physics.js)

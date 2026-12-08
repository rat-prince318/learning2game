# Authored evidence inputs

These small materials were written for reproducible integration checks. They contain no student uploads or personal information. Only `bounded-containers.zh.md` and `queue-state.png` are submitted to the model. This README and its answer rubric are **not** submitted.

The text defines queue, stack, capacity and overflow. The separate image adds information not present in the text: the queue contains M, R, T from front to rear, has capacity 3 and asks for one dequeue. A correct interpretation removes M and leaves R, T. If a full queue receives an insertion, the lesson's stated rule rejects the insertion and preserves its original contents.

From the repository root, using the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_noesis_readiness --output .local\readiness-offline-01
```

This default makes zero model requests. It checks the source scope and saves a complete synthetic offline basketball round, including wrong answer, hint, restoration, report and targeted practice. Both default and live runs also save a separate `offline_noesis/` local glossary case with a scripted wrong answer, correct answer and correct review. This case uses local text rules; it does not demonstrate model personalization or image understanding. Its result is separate from the two live cases, which remain blocked when configuration is missing.

After explicit authorization and explicit model environment configuration, run **once** into a different, new directory:

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_noesis_readiness --live --output docs\noesis-evidence\live-01
```

If credentials are intentionally kept in this project's `.env`, add `--env-file .env` to that command. No environment file is read unless this option is supplied. Only the explicitly named file inside this project is loaded; existing environment variables take precedence. File contents and values are never printed or included in evidence. The script does not search for stored credentials.

The live path submits the exact same two file byte sequences for `lumina + zh` (preview) and `arbiter + zh` (review). Each import permits at most 12 HTTP attempts, including retries; the overall ceiling is 24. Missing configuration produces two blocked cases and zero model requests. An existing output directory is always refused. Failed live cases remain failures; the script does not rerun them.

The manifest records the current commit, dirty status, a SHA256 of tracked changes against HEAD, and file hashes for current backend, scripts, frontend and supporting author code, including untracked new code. Credential paths are excluded from both tracked-diff hashing and individual file hashing. The actual patch and code contents are not copied into evidence JSON.

Inspect `manifest.json`, each case's `job.json`, `usage-checkpoint.json`, `campaign-public.json`, `questions-reviewer-only.json` and `synthetic-round.json`. The question file deliberately includes answer keys for human reviewers and should not be exposed as a learner-facing endpoint. No credential, raw provider response, hidden model context or image base64 is saved in these evidence JSON files.

Manual review remains required:

- Match every question and explanation to a specific submitted text or image source.
- Check that exactly one option is correct and distractors are plausible.
- Verify the figure is read correctly, and state when no accepted question actually uses it.
- Compare whether preview emphasizes definitions and concrete examples while review emphasizes errors and boundary cases; report overlap as well as differences.
- Record reviewer name, reviewed item count, accepted/rejected count and reasons separately. Do not call automated model review a human correctness audit.

The three Noesis actions per successful case are scripted: one wrong answer, one correct answer and one correct review. They validate feedback, real error tracking and statistics. They are not evidence of learning improvement. No actual learners participate in this harness. The tiny, single-run comparison does not estimate general question accuracy, personalization benefit, multimodal accuracy or learning gains.

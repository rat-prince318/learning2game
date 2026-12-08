# Chapter 02 PDF regression

This directory records one real DeepSeek run of the 27-page PDF that produced
the import failure shown in the user's screenshot. It is evidence for this
specific document and configuration, not a general accuracy claim.

## Input and setup

- Input: `Chapter 02.pdf`
- Size: 2,699,040 bytes
- SHA-256: `01bba8d59395e5ccd7ac5e08f7d55334c618d99fa6b79853ff459e21cffda1b`
- Parsed pages: 27
- Provider: official DeepSeek API
- Text and vision model: `deepseek-flash`
- Authoring profile: preview (`lumina`)
- Content language: English
- Request budgets: 24 per chapter and 96 for the import

The PDF is not copied into this repository. Its hash identifies the exact input
without adding course material to version control.

## Actual result

- Import status: completed
- Elapsed time: 65.03 seconds
- HTTP model attempts: 43 of 96
- Prompt tokens: 242,371
- Completion tokens: 30,903
- Proposed chapter windows: 4
- Published chapters: 1
- Review status: passed for the course because one chapter met the publication
  rule

The review phase recorded 5 accepted knowledge nodes and 10 accepted questions.
The final public campaign contains 4 knowledge nodes and 8 questions after
compilation. These are separate count points; the chapter is "Vertical Motion
Under Constant Acceleration", and its published nodes cover constant
acceleration, time to maximum height, maximum height, and two crossings of a
height with the motion graph. Every published source reference was checked
against the corresponding extracted page text.

Three chapter windows were omitted. Their records distinguish an initially
invalid source reference from the later invalid repair response. This is why
the job can complete with a partial course while still reporting omissions.

## What the failure screenshot showed

The screenshot came from the previous pipeline rather than a rejected upload.
That pipeline rendered only 16 visual pages per document, retained only 4
images per chapter, ended a chapter after one malformed tool call, and required
model-written quotations to match the original PDF's text order exactly. The
current pipeline covers all 27 visual pages in this input, allows 8 images per
chapter, sorts PDF text blocks, supplies stable program-generated excerpt IDs,
and retries one missing tool call. The successful partial publication shows the
former whole-import failure is fixed. The three omitted chapter windows remain
a real quality limitation.

## Files

- `summary.json`: concise run, usage, omission and tool-call record.
- `job.json`: final import-job response returned by the public polling API.
- `campaign-public.json`: public campaign view with answer keys hidden.

## Review status

Human review is still required. A reviewer should check the published
questions' unique answers, source support and profile fit, and inspect the
omitted chapters before deciding whether this PDF is suitable for the final
demonstration. No real student participated in this run.

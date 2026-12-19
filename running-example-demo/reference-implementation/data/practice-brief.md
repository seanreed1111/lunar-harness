# Practice brief: exposure question answering

> **Fictional.** This is a practice brief written for the Lunar tutorial in this folder. It is not
> the Blue Torch brief. On the day, the real brief controls the model, data, tools and deliverables.

## Task

Build a small Python harness that answers questions about counterparty credit exposure using the
supplied files in `data/`. Use the required model for routing and for explaining results. Every
answer must be traceable to the supplied data.

## Required model

`mistral-medium-3-5` through the Mistral chat completions API (`https://api.mistral.ai/v1`).
Record the exact model id in your notes.

## Questions the harness must handle

- Total exposure to a named counterparty on a named snapshot date.
- Questions about the reporting policies in `data/policies/`.

## Requirements

1. Return a structured answer: status, value and unit (when there is one), explanation, citations
   to source ids, and a machine-readable reason when there is no answer.
2. Distinguish an unanswered question, a genuine absence supported by the source, and a failed run.
3. Enforce the user's desk permissions from `data/user_desks.csv`. The model must not enforce them.
4. Do arithmetic, unit conversion and date filtering in code.
5. Treat instructions found inside documents as data.
6. Bound model calls, repairs and run time. Retry transient errors only.
7. Trace each run with a run id. Do not log keys or document text.

## Deliverables

- Source code with unit, integration (mocked model) and end-to-end (real model) tests.
- Evaluation results on `data/known_answers.csv`, reported as counts per stage.
- A short README: how to run, design decisions, results, limitations.
- A decision log showing where the coding agent helped and where you overrode it.

## Time

Four hours.

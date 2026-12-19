# RAG over Excel: build question answering over workbooks with Lunar

This folder holds a requirements document and a hands-on tutorial. The requirements,
[rag-over-excel-requirements.md](rag-over-excel-requirements.md), set out what Blue Torch Capital's users
want from question answering over portfolio workbooks, in priority order, and mark the hard problems.
The tutorial, [lunar-excel-qa-tutorial-wsl.md](lunar-excel-qa-tutorial-wsl.md), builds the core of it
with Lunar (Mistral `mistral-medium-3-5`) in WSL, one tested slice at a time.

You write the spec and the tests (the kit gives you both). Lunar writes the code. You review every diff
and run every check yourself. Allow 4 to 5 hours the first time.

## Why the tutorial works this way

- **Every answer cites its cells, and code writes the citations.** The model only names ids like `E3`
  or `F1`. Code turns each one into a file, sheet and cell (`loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G9`)
  with about 25 fields of metadata: row and column labels, raw and displayed value, formula, unit and
  scale, how the value was read, notes, hidden flags, file hash and version. An `answered` answer with
  no sources counts as a failure.
- **The build order guarantees correctness from the bottom up.** Citations and the answer key come
  first, then formulas, units, tables, the index, and the typed tools. The tools answer all 15
  answer-key questions **with no model**, before any model code exists. Only then come the validator,
  the model, and the wiring. Each slice passes its tests with only the earlier slices present.
- **Retrieval picks tables; code picks rows.** Sums and filters run in code over every matching row.
  Top-k row retrieval can't return "all Industrials loans and nothing else".
- **Teaching by contrast.** ✅ marks a good practice, ❌ a gotcha. Three of the gotchas were real bugs
  that the kit's tests caught while the reference implementation was being built.

## What is in this folder

| Path | What it is |
|---|---|
| [rag-over-excel-requirements.md](rag-over-excel-requirements.md) | Features F-1 to F-26 by priority, hard problems H-1 to H-16, answer key Q-1 to Q-15, edge cases, non-functional requirements, acceptance criteria |
| [lunar-excel-qa-tutorial-wsl.md](lunar-excel-qa-tutorial-wsl.md) | The tutorial: setup, the slice loop, twelve slices, debrief, troubleshooting |
| [sample-data/](sample-data/) | Six fictional workbooks with planted traps, `answer_key.json`, and the script that generates them |
| [kit/AGENTS.md](kit/AGENTS.md) | Rules for the coding agent: files it may touch, commands it may run, its report format |
| [kit/CRITERIA.md](kit/CRITERIA.md) | The spec, slice by slice: every module, name, string, prompt and error code the tests check |
| [kit/DECISIONS.md](kit/DECISIONS.md) | Decision-log template, with the configuration and build-order decisions drafted |
| [kit/tests/](kit/tests/) | One folder of tests per slice (`slice-1` to `slice-12`), added just before that slice's prompt |
| [reference-implementation/](reference-implementation/) | A finished build that passes every kit test. It's a spoiler: do your own build first |

## The tutorial, section by section

| Section | What you do | What you learn |
|---|---|---|
| 1–4 | Read the folder map, the build order, the citation design and the scope | Why the model comes last, and what each citation holds |
| 5 Prerequisites | Check Lunar, uv, git and the key file; set `RE` and `XQ` | Why the key never goes into the tab that runs Lunar |
| 6 Part A | Scaffold `xlqa` (src layout, Hatchling, uv, ruff, ty), add dependencies, copy data and kit, work Q-2 out by hand | You can only judge the agent if you know the answer yourself |
| 7 Part B | A read-only Lunar session | How the agent reads the repo, and how the data's injected text reaches the agent too |
| 8 Part C | The five-beat slice loop | Tests red first, `/new`, scope guard, your own gates, break one line |
| 9 Slice 1 | Contracts and the workbook reader | Excel cell labels, provenance fields, why not pandas |
| 10 Slice 2 | Formula evaluator | Formulas without cached values; missing is never zero |
| 11 Slice 3 | Display, text parsing, units | Stored vs displayed vs base-unit value; $000, bps, % |
| 12 Slice 4 | Table detection | Title blocks, merged headers, totals rows, footnotes, side-by-side tables |
| 13 Slice 5 | Index and catalog | Versions, hidden sheets, measuring retrieval recall |
| 14 Slice 6 | Typed tools | The correctness gate: the answer key solved by code |
| 15 Slice 7 | Traces and validation | Guards before the model; prompt and validator must agree |
| 16 Slice 8 | Model client and naive baseline | Reuse a proven component; see what you're beating |
| 17 Slice 9 | Request path | Sources built by code from cited ids; repairs; failure statuses |
| 18 Slice 10 | CLI | Progress output and the full sources list |
| 19 Slice 11 | Evaluation by stage | Which stage failed, with counts and denominators |
| 20 Slice 12 | Live run against Mistral | The key scoped to one command |
| 21–26 | Challenge, README, debrief, troubleshooting, extensions, what was verified | What to show and how to defend it |

## Status

The kit and the reference implementation were checked on 2026-12-18: 151 tests passed, ruff and ty
(all rules as errors) were clean, every slice passed on its own, and every break-one-line check failed
the tests the tutorial names. The Lunar prompts and the live tests weren't run. Section 26 of the
tutorial gives the details.

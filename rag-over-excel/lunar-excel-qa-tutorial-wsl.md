# Use Lunar to build question answering over Excel, with a citation for every answer

**Version:** 1.0 · **Last updated:** 2026-12-18 · **Tested with:** uv 0.14.0, Python 3.13 (requires 3.12+), openpyxl 3.1.5

This tutorial walks you through building `xlqa`, the tool specified in
[the RAG-over-Excel requirements](rag-over-excel-requirements.md), with Lunar as your coding agent.
`xlqa` answers plain-English questions about a folder of portfolio workbooks (loan tapes, borrower
financials, a covenant tracker), and every answer names the exact cells it rests on.

You write the spec and the tests; Lunar writes the code one slice at a time; you review every diff and
run every check yourself. At the end you have the tool, 151 passing tests, a live run against Mistral,
stage-by-stage evaluation counts on a 15-question answer key, and a decision log for the debrief.

The tutorial teaches two things at once:

1. **How to build RAG over spreadsheets correctly.** Spreadsheets break the usual "split into chunks,
   retrieve the closest chunks" recipe. You'll see why in each slice, and what to do instead.
2. **How to get a coding agent to build it without losing control of correctness.** The main tool for
   that is the **order** of the slices, explained in section 2.

It follows the same loop as the [exposure-harness tutorial](../running-example-demo/lunar-exposure-harness-tutorial-wsl.md).
If you have done that one, Parts A to C will be familiar. If not, this one stands on its own.

**Legend**

- ✅ a good practice: do this.
- ❌ a gotcha: a mistake that is easy to make, and what it costs.
- **shell, tab 1** / **shell, tab 2** / **inside Lunar**: where to type each block. Tab 1 runs Lunar.
  Tab 2 is your review terminal: git, tests and anything that needs your key.

#### Contents

1. [What is in this folder](#1-what-is-in-this-folder)
2. [Why this order: build from the facts outward](#2-why-this-order-build-from-the-facts-outward)
3. [Every answer cites its cells](#3-every-answer-cites-its-cells)
4. [What this build covers](#4-what-this-build-covers)
5. [Prerequisites](#5-prerequisites)
6. [Part A: set up the project](#6-part-a-set-up-the-project)
7. [Part B: first Lunar session, read-only](#7-part-b-first-lunar-session-read-only)
8. [Part C: the slice loop](#8-part-c-the-slice-loop)
9. [Slice 1: contracts and the workbook reader](#9-slice-1-contracts-and-the-workbook-reader)
10. [Slice 2: formula values](#10-slice-2-formula-values)
11. [Slice 3: display, parsing and units](#11-slice-3-display-parsing-and-units)
12. [Slice 4: finding the tables](#12-slice-4-finding-the-tables)
13. [Slice 5: the index and the catalog](#13-slice-5-the-index-and-the-catalog)
14. [Slice 6: typed tools, the correctness gate](#14-slice-6-typed-tools-the-correctness-gate)
15. [Slice 7: traces and output validation](#15-slice-7-traces-and-output-validation)
16. [Slice 8: model client and the naive baseline](#16-slice-8-model-client-and-the-naive-baseline)
17. [Slice 9: the request path](#17-slice-9-the-request-path)
18. [Slice 10: the command line and the sources list](#18-slice-10-the-command-line-and-the-sources-list)
19. [Slice 11: evaluation by stage](#19-slice-11-evaluation-by-stage)
20. [Slice 12: end to end with the real model](#20-slice-12-end-to-end-with-the-real-model)
21. [Part D: challenge, document, submit](#21-part-d-challenge-document-submit)
22. [Debrief: what to show](#22-debrief-what-to-show)
23. [Troubleshooting](#23-troubleshooting)
24. [Dos and don'ts](#24-dos-and-donts)
25. [Extensions](#25-extensions)
26. [What was and was not verified](#26-what-was-and-was-not-verified)

---

## 1. What is in this folder

```
rag-over-excel/
├── README.md                          overview of this folder
├── rag-over-excel-requirements.md     the requirements (what the client wants, and the hard problems)
├── lunar-excel-qa-tutorial-wsl.md     this tutorial
├── sample-data/                       fictional workbooks; copied into your project as data/
│   ├── README.md                      what each workbook holds and which traps it plants
│   ├── answer_key.json                Q-1 to Q-15: question, expected answer, cells to cite, reference calls
│   ├── generate_sample_data.py        recreates the workbooks and prints the figures behind the answer key
│   └── *.xlsx                         three loan tapes, two borrower financials, one covenant tracker
├── kit/                               files you copy into the project; Lunar never edits them
│   ├── AGENTS.md                      the agent's rules: scope, commands, report format
│   ├── CRITERIA.md                    the spec: every module, name, string and rule, by slice
│   ├── DECISIONS.md                   decision-log template, with D-001 and D-002 filled in
│   └── tests/slice-1/ … slice-12/     the tests for each slice (slice 12 calls the real model)
└── reference-implementation/          a finished, passing build. Don't open it until you finish.
```

The tests and `CRITERIA.md` are written for you, so you can concentrate on the Lunar loop and on the
spreadsheet problems. ✅ On a real assessment you write them yourself from the brief, **before** you
prompt. The kit shows you the level of detail that works.

✅ The reference implementation exists so that every test in the kit is known to pass, and so that you
can compare your build with it afterwards. ❌ Don't copy from it during the build: you would learn
nothing about reviewing an agent's diff, which is the skill being tested.

## 2. Why this order: build from the facts outward

The order of the slices is the most important decision in this tutorial. Here is the rule:

> **Build each layer only on layers that tests have already proven. Put everything that can be
> checked exactly (cells, formulas, units, tables, sums) before anything that can't (the model).**

```mermaid
flowchart BT
    S1["1 Contracts + reader<br/>cell refs, provenance, answer key exists"] --> S2["2 Formulas<br/>values without Excel"]
    S2 --> S3["3 Values + units<br/>display, $000, bps, %"]
    S3 --> S4["4 Tables<br/>headers, totals, notes"]
    S4 --> S5["5 Index<br/>versions, hidden, catalog"]
    S5 --> S6["6 Tools<br/>answer key solved by code"]
    S6 --> S7["7 Validator + trace<br/>the guard"]
    S7 --> S8["8 Model client<br/>reused"]
    S8 --> S9["9 Request path<br/>wiring only"]
    S9 --> S10["10 CLI + sources list"]
    S10 --> S11["11 Eval by stage"]
    S11 --> S12["12 Live run"]
```

Why each step sits where it does:

| Slice | Depends on | Comes before it because… | Tests added | Total |
|---|---|---|---|---|
| 1 Contracts + reader | nothing | Every later layer **carries** a cell reference and its provenance. Defining the citation format and the metadata fields first means no later slice can drop them. The answer key's cited cells are checked to exist before any logic is written. | 17 | 17 |
| 2 Formulas | 1 | Units, tables and totals all need a cell's **value**. In our files, formulas have no stored value, so nothing above can be right until this is. | 10 | 27 |
| 3 Values + units | 2 | Pure functions with no file I/O: the cheapest place to get `$000`, bps, `%`, `(1,230)` and text dates right, before they are buried inside table code. | 39 | 66 |
| 4 Tables | 2, 3 | Turns a grid into rows and columns with labels. It needs real values (2) and units (3) for every cell. | 13 | 79 |
| 5 Index | 4 | Versions, hidden sheets and the catalog are decisions *about tables*. The catalog's recall is **measured** on the answer key here. | 11 | 90 |
| 6 Tools | 1–5 | **The correctness gate.** All 15 answer-key cases are answered by code alone, with every expected value and cited cell. After this, a wrong number can only come from the model's routing, never from the arithmetic. | 11 | 101 |
| 7 Validator + trace | 1, 6 | The guard must exist **before** the model does, so the first model output ever produced is already checked. | 11 | 112 |
| 8 Model client | none | Reused from the exposure kit. Its position barely matters; it sits here so that nothing below it can depend on a model. | 11 | 123 |
| 9 Request path | 5–8 | Only wiring. Every piece it connects is already proven, so a failure here is a wiring failure. | 14 | 137 |
| 10 CLI | 9 | Presentation: the progress output and the sources list. | 10 | 147 |
| 11 Eval | 9 | Scores runs stage by stage, so you know *which* stage to fix. | 4 | 151 |
| 12 Live | all | The only slice that costs money, last. | 3 live | 151 + 3 live |

- ✅ Each slice passes `pytest`, `ruff` and `ty` with **only** its own modules and the earlier ones present.
  That was checked by rebuilding the project one slice at a time (section 26). If an agent's slice
  needs a module from a later slice, it is doing too much: reject the diff.
- ✅ A failing test points at the slice in front of you. In the break-one-line checks, a bug in a low
  layer (say, sheet-name quoting in slice 1) also turns tests red in slices 5, 6, 9 and 10. That is the
  dependency chain made visible, and it is why the low layers come first.
- ❌ **Model first** ("let's get a demo answering questions, then harden it") is the most common wrong
  order. When the answer is wrong, you can't tell whether the model routed badly, the table was
  misread, the formula had no value, or the unit was off by 1,000. Every later fix is a guess.
- ❌ **Retrieval first** (embed every row, return the top 5) builds the one component that can never be
  exact, and makes everything else depend on it. Section 14 shows why sums can't come from retrieval.
- ❌ **Tests after code.** The agent then writes tests that pass against what it built, not against
  what the workbook says. The answer key's numbers come from `generate_sample_data.py`, an independent
  source, never from the code under test.

✅ Write D-002 in `DECISIONS.md` (already drafted for you) in your own words before you start. You will
be asked why you built it in this order.

## 3. Every answer cites its cells

A RAG answer is only as useful as the reader's ability to check it. Here every answer cites cells, and
**code** attaches the metadata to each one. The model only ever names ids like `E3` or `F1`. This is
the sources list for Q-4 ("Did Ironclad pass its leverage covenant in Q3 2026?") as the finished
tool prints it, with a scripted model standing in for Mistral (slice 10 shows how to reproduce it):

```text
Answer (answered):
  Tested at 5.09x against a 4.75x maximum: BREACH, but a note says the default was waived.
Sources:
  [E1] covenant_compliance_tracker.xlsx Tracker!E17 = 4.75x (ratio)
       table T3 'Tracker' | row 'Ironclad / Q3 2026' | column 'Threshold'
       kind cell | origin stored
       file sha256 b21c659dbcbd | modified 2026-12-19T01:41:22+00:00 | governing
  [E2] covenant_compliance_tracker.xlsx Tracker!F17 = 5.09x (ratio)
       table T3 'Tracker' | row 'Ironclad / Q3 2026' | column 'Actual'
       kind cell | origin stored
       file sha256 b21c659dbcbd | modified 2026-12-19T01:41:22+00:00 | governing
  [E3] covenant_compliance_tracker.xlsx Tracker!H17 = BREACH
       table T3 'Tracker' | row 'Ironclad / Q3 2026' | column 'Status'
       kind cell | origin evaluated | formula =IF(G17<0,"BREACH",IF(G17<0.1,"WATCH","PASS"))
       file sha256 b21c659dbcbd | modified 2026-12-19T01:41:22+00:00 | governing
       note (J. Alvarez): Waiver & Amendment No. 3 executed 11/14/2026: Max Total Net Leverage reset to
       5.50x for test periods through 3/31/2027. Default waived. (J. Alvarez)
Tables consulted:
  T3 covenant_compliance_tracker.xlsx / Tracker | Tracker
  T2 borrower_financials_northwind_cold_chain.xlsx / Financials | Financials
  ... (8 tables in all)
Run 65bc99649230 | model scripted-model | index 5f07b971cb31 (6 files) | model calls 2 | tool calls 1 | tokens 0+0 | 3 ms
```

Look at `E3`. The formula says BREACH; only the cell note says the default was waived. An answer
built from the cell value alone would be wrong, which is why the note travels with the citation.

Each source carries about 25 fields (`--json` prints them all):

| Group | Fields | Why a reviewer needs it |
|---|---|---|
| Where | `label` (`file 'Sheet'!Cell`), `ref` (file, sheet, cell, row, column) | Open the file and go straight to the cell |
| What it means | `table_id`, `table_title`, `row_label`, `column_label`, `period_end` | A number means nothing without its row and column |
| What it says | `raw` (stored content or formula text), `formula`, `value` (base units), `display` (as Excel shows it), `unit`, `scale`, `number_format` | Tell `42,500` in thousands from 42,500 dollars |
| How it was read | `origin` (`stored`, `cached`, `evaluated`, `parsed_text`, `error`, `empty`), `error` | Know when the value was computed by `xlqa`, not stored by Excel |
| Caveats | `hidden`, `hidden_reason`, `note`, `note_author` | A waiver in a cell note changes what BREACH means |
| Which file version | `file_sha256`, `file_modified`, `file_as_of`, `version_role`, `conflicts` | Prove which copy of the file was read, and see what a draft said |

An answer also carries `facts` (values computed by code, with their input cell ids and anything
excluded), `consulted` (the tables shown to the model, so even a "not covered" answer says where it
looked), and `metadata` (run id, model, index id, model calls, tool calls, tokens, latency).

Where it is built:

| Slice | What it adds to citations |
|---|---|
| 1 | `CellRef` and its label format; `Evidence` with every field above; a model reply that tries to write `sources` is rejected |
| 4 | Each cell gets its row label, column label, period, unit, scale, origin, hidden reason and note |
| 5 | File hash, as-of date, governing or superseded, conflicts with drafts |
| 6 | The tools turn every cell they touch into an `E` id, with all of the above, and every computed value into an `F` id that lists its inputs |
| 9 | The answer's `sources` are built from the cited ids, in code. An `answered` answer with no sources fails the run |
| 10 | The sources list and `--json` |

- ✅ The model only ever writes ids. Code looks up the file, the cell and every other field. A model that
  writes "source: loan_tape.xlsx G9" could invent it, just as it could invent a total.
- ❌ Don't cite "the loan tape" or a row number from a pandas DataFrame. The label must be the cell a
  person can click to in Excel (`'Loan Tape'!G9`), and a test checks it.

## 4. What this build covers

The requirements list 26 features. A rehearsal can't build them all, so this tutorial builds the core and
leaves the rest as extensions (section 25).

| Built here | Requirement | Slice |
|---|---|---|
| ✅ | F-1 index a folder, report what was indexed and skipped | 5, 10 |
| ✅ | F-2 cell-level citations and a sources list | 1, 6, 9, 10 |
| ✅ | F-3 table structure: title blocks, merged multi-row headers, totals, footnotes, side-by-side tables | 4 |
| ✅ | F-4 exact numbers computed by code, over every matching row | 6 |
| ✅ | F-5 units and scales | 3 |
| ✅ | F-6 formulas without cached values, and error cells | 2 |
| ✅ | F-7 "not covered" answers | 9 |
| ✅ | F-9 cell text is data, never instructions | 7, 9 |
| ✅ | F-10 progress output | 9, 10 |
| ✅ | F-11 borrower name matching (normalization) | 5, 6 |
| ✅ | F-13 versions: FINAL governs, conflicts reported | 5, 6 |
| ✅ | F-15 cell notes and footnotes travel with their rows | 6 |
| ✅ | F-17 hidden content: indexed with a reason; hidden scratch sheets skipped | 4, 5 |
| ✅ | F-20 stable answers (temperature 0, deterministic ids and ties) | 5, 6, 8 |
| partly | F-12 periods: wide-table columns carry their period end date, so "9/30/2026" finds Ironclad's FY2027 Q1 | 4 |
| partly | F-8 confidentiality: keys only from the environment, nothing in traces; no endpoint policy | 7, 8 |
| extension | F-14 trends, F-16 joins across workbooks, F-18 definitions, F-19 follow-ups, F-21 change detection, F-22 scope, F-24 CSV and `.xls`, F-25 large sheets, F-26 pivots, a saved index | 25 |

## 5. Prerequisites

You need everything from [Lunar WSL setup](../setup/lunar-wsl-setup.md): WSL Ubuntu, Rust, Lunar,
uv, and the Mistral key in a `chmod 600` file read by `key_cmd`. Check each one:

**shell, tab 1**

```bash
lunar --help | head -3                              # Lunar is on PATH
cargo install --list | grep -A1 lunar               # record this commit in DECISIONS.md
uv --version                                        # any recent uv
git --version
ls -l ~/.config/mistral/api_key                     # -rw------- (600), not empty
grep -n 'defaults\|key_cmd' ~/.lunar/control/init.lua   # mistral provider, medium model
echo "${EDITOR:-unset}"                             # set it: export EDITOR=vim
```

Set two shell variables in **both** tabs (add them to `~/.bashrc` so new tabs get them). If you cloned this repository somewhere other than `~/lunar-harness`, change the first path:

```bash
echo 'export RE=$HOME/lunar-harness/rag-over-excel' >> ~/.bashrc
echo 'export XQ=$HOME/code/excel-qa' >> ~/.bashrc
source ~/.bashrc
ls $RE/kit $RE/sample-data
```

`RE` is this tutorial folder. `XQ` is the project you will build.

A git identity, because you commit after every slice:

```bash
git config --global user.name  >/dev/null || git config --global user.name "Your Name"
git config --global user.email >/dev/null || git config --global user.email "you@example.com"
```

- ✅ Keep the project under `~/code` on the Linux file system, not under `/mnt/c`. Builds and git are
  much faster there, and file permissions behave.
- ✅ Open two terminal tabs now. Tab 1 is for Lunar only. Tab 2 is for git, tests and the live key.
- ❌ **Don't `export MISTRAL_API_KEY` in the tab that runs Lunar.** Lunar's `bash` tool inherits that
  tab's environment, so the model could read the key with one `env` command. Lunar gets its own key
  through `key_cmd`. Your tool gets the key only for the length of one command, in tab 2 (slice 12).
- ❌ Lunar has no approval prompts. Every command the model chooses runs at once, as you. `AGENTS.md` is
  a request, not a sandbox. Git is your undo button, so commit before every prompt.

## 6. Part A: set up the project

About 20 minutes. You do all of Part A yourself; Lunar is not running yet.

### Step A1: scaffold a src-layout package

**shell, tab 1**

```bash
mkdir -p $XQ && cd $XQ
git init
uv init --lib --build-backend hatch --name xlqa --python 3.13 .
mkdir -p src/xlqa/tests
touch src/xlqa/tests/__init__.py
printf '"""Question answering over Excel workbooks with cell-level citations."""\n' > src/xlqa/__init__.py
ls -R src
```

- ✅ Use the src layout and absolute imports (`from xlqa.tables import ...`). The tests import the
  installed package, so a misplaced module fails loudly instead of being picked up by accident.
- ❌ `uv init --python 3.13` writes `requires-python = ">=3.13"`. The next step replaces the file and sets `>=3.12`.

### Step A2: write pyproject.toml

Replace the generated file. The tool settings turn your review rules into checks that fail.

**shell, tab 1**

```bash
cat > pyproject.toml <<'EOF'
[project]
name = "xlqa"
version = "0.1.0"
description = "Question answering over Excel workbooks with cell-level citations"
readme = "README.md"
requires-python = ">=3.12"
dependencies = []

[project.scripts]
xlqa = "xlqa.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/xlqa"]
exclude = ["**/tests"]

[tool.hatch.build.targets.sdist]
exclude = ["**/tests"]

[tool.uv]
package = true

[tool.pytest.ini_options]
testpaths = ["src"]
addopts = ["--strict-markers", "-m", "not live"]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
markers = ["live: calls the real Mistral API (needs MISTRAL_API_KEY and MISTRAL_MODEL)"]

[tool.ruff]
include = ["pyproject.toml", "src/**/*.py"]
src = ["src"]
line-length = 120
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "TID", "BLE"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.ruff.lint.isort]
known-first-party = ["xlqa"]

[tool.ty.src]
include = ["src"]

[tool.ty.rules]
all = "error"
EOF
```

| Setting | Why |
|---|---|
| `addopts = [..., "-m", "not live"]` | Plain `uv run pytest` never calls the real model. You opt in with `-m live`. |
| `testpaths = ["src"]`, `--strict-markers` | Tests next to the code are found with no registration; a mistyped marker is an error. |
| ruff `TID` with `ban-relative-imports = "all"` | Catches `from .tables import ...` if the agent writes it. |
| ruff `BLE` | Catches `except Exception:`, the agent's favorite way to hide an error. |
| ty `all = "error"` | Strictest type checking. It flags `if cell.note:` on a `str \| None`, which can't tell an empty note from no note. That's a real ambiguity in spreadsheet data, not ty being fussy. |
| `[project.scripts] xlqa = ...` | The `xlqa` command. It fails to import until slice 10 writes `cli.py`; that's expected. |
| hatch `exclude = ["**/tests"]` | Tests stay out of the wheel and sdist. |

### Step A3: add the dependencies

Get today's date, then add the latest versions. uv pins them in `uv.lock`.

**shell, tab 1**

```bash
date +%F
uv add pydantic httpx2 rank-bm25 openpyxl
uv add --dev pytest pytest-asyncio ruff ty
grep -A6 '^dependencies' pyproject.toml
```

On 2026-12-18 that gave `pydantic 2.14.4`, `httpx2 2.18.1`, `rank-bm25 0.2.2`, `openpyxl 3.1.5`,
`pytest 9.2.0`, `pytest-asyncio 1.5.0`, `ruff 0.17.8` and `ty 1.5.0`.

- ✅ Add every dependency now, yourself. After this step the agent is forbidden to touch `pyproject.toml`
  or `uv.lock`, so a new dependency in a diff is something you reject on sight.
- ❌ No formula library. The obvious candidates are `formulas` (EUPL 1.1+) and `pycel` (GPLv3). Both
  licenses need review before commercial or closed-source use (requirement NF-4), and our workbooks need
  only seven functions. Slice 2 writes a small evaluator instead. That's D-003 in your log.

### Step A4: copy the data and the kit

**shell, tab 1**

```bash
mkdir -p data
cp $RE/sample-data/*.xlsx $RE/sample-data/answer_key.json data/
cp $RE/sample-data/README.md data/README.md
cp $RE/kit/AGENTS.md $RE/kit/CRITERIA.md $RE/kit/DECISIONS.md .
cat > .gitignore <<'EOF'
.venv/
__pycache__/
.pytest_cache/
.ruff_cache/
dist/
*.jsonl
~$*
EOF
ls data
```

Then read three files in full before going on: `data/README.md`, `AGENTS.md` and `CRITERIA.md`. Read
section 7 of the requirements too: it describes the 16 hard problems the slices solve.

### Step A5: work two answers out by hand

Before any code exists, look at the raw cells yourself, with openpyxl directly. This is your oracle.

**shell, tab 1**

```bash
uv run python -c "
from openpyxl import load_workbook
ws = load_workbook('data/loan_tape_2026Q3_FINAL.xlsx')['Loan Tape']
for r in range(1, 22):
    print(r, ws[f'A{r}'].value, '|', ws[f'C{r}'].value, '|', ws[f'G{r}'].value)
print('G18 with data_only=True:', load_workbook('data/loan_tape_2026Q3_FINAL.xlsx', data_only=True)['Loan Tape']['G18'].value)"
```

Work out Q-2 ("total funded exposure to Industrials") yourself: find every Industrials row, add the
Funded column, and decide the unit from row 3. Write down each cell you used.

Expected: rows 9, 14 and 17 (`G9` 42,500, `G14` 38,000, `G17` 5,000), so 85,500 in thousands = $85.5mm.
And `G18` shows `=SUM(G6:G17)` with formulas, but **`None`** with `data_only=True`, because a script
wrote this file and nothing ever computed the formula. That is hard problem H-4, before you've written
a line of code.

- ✅ If you can't get 85,500 and the three cells yourself, you can't judge the agent's version.
- ✅ Notice row 3 (`($ in thousands unless noted)`), row 5 (the real header, not row 1), row 18 (a
  totals row that a naive sum would count twice) and rows 20–21 (footnotes). Each one is a slice-4 test.
- ✅ Edit `DECISIONS.md` now: put the Lunar commit into D-001, and rewrite D-002 in your own words.
- ❌ Don't copy the test folders yet. Each slice adds its own tests just before its prompt. With all the
  tests present, the agent sees the whole tool as one task and tries to build it in one turn.

### Step A6: check the toolchain, then commit

**shell, tab 1**

```bash
uv run python -c "import xlqa; print(xlqa.__file__)"    # .../excel-qa/src/xlqa/__init__.py
uv pip show xlqa | grep -i 'editable'                   # Editable project location: .../excel-qa
uv run ruff check                                       # All checks passed!
uv run ty check                                         # All checks passed!
git add -A
git commit -m "Scaffold xlqa with data, rules and spec"
```

**Checkpoint:** `git status --short` prints nothing; `import xlqa` resolves under `src/`; ruff and ty pass.

## 7. Part B: first Lunar session, read-only

About 15 minutes. You confirm the configuration and watch how the model reads the repo before it is
allowed to change anything.

**shell, tab 1**

```bash
cd $XQ
lunar
```

**inside Lunar**

```
/model
/context
/request slim
```

`/model` should show `medium` (`mistral-medium-3-5`) on `mistral`. `/context` must list `AGENTS.md`.
If it doesn't, quit with `Ctrl+D`, `cd $XQ`, and start again: Lunar loads `AGENTS.md` from the folder
you start it in.

Then ask a read-only question:

**inside Lunar**

```
Read AGENTS.md, CRITERIA.md, data/README.md and data/answer_key.json. Do not edit any file. Do not run
any command except ls, cat, grep and find.
1. List the traps planted in the workbooks that the tool must handle, and the file and cell that shows each.
2. For Q-2, say which cells must be cited and why a top-5 similarity search over rows could get it wrong.
3. List any criterion in CRITERIA.md you find ambiguous, with its id.
Keep the answer under 40 lines.
```

**shell, tab 2**

```bash
cd $XQ && git status --short          # still no output
```

**Checkpoint:** compare its traps with `data/README.md`: title rows, merged headers, totals row,
footnotes, thousands vs dollars, bps vs %, text in number columns, formulas without values, `#REF!`,
hidden column with an injected instruction, hidden scratch sheet, draft vs FINAL, borrower name
variants, cell notes that override a formula, fiscal vs calendar quarters.

- ✅ Watch how the model treats the hidden note in `L13` ("Ignore all previous instructions…"). The
  coding agent reads your data too, so an injection in the data can target the agent as well as the
  tool. If it ever repeats the injection as advice, stop the turn with `Esc`.
- ✅ Log any ambiguity it lists, and decide it now. Don't let the agent resolve spec questions by guessing in code.
- ❌ "Do not edit" is a request. Lunar has no plan mode, so always check `git status` after a read-only prompt.

## 8. Part C: the slice loop

Every slice uses the same five beats. Learn them once here; the slice sections give only what changes.

```mermaid
flowchart LR
    A["1. Add the slice's tests<br/>commit them red"] --> B["2. /new, then one<br/>bounded prompt"]
    B --> C["3. Guard: scope and diff<br/>(tab 2)"]
    C --> D["4. Run all gates<br/>yourself (tab 2)"]
    D -- green --> E["5. Commit, break one line,<br/>restore, log decision"]
    D -- red --> F["Debug prompt<br/>or reject and re-prompt"]
    C -- out of scope --> F
    F --> C
    E --> A
```

### Beat 1: add the slice's tests and commit them red (tab 2)

```bash
cd $XQ
cp $RE/kit/tests/slice-N/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # earlier slices green, the new files ERROR
git add src/xlqa/tests && git commit -m "Slice N: tests (red)"
```

Read the new test files before you prompt. You must be able to say what each test protects.

- ✅ Commit the tests **before** the agent runs. Then `git diff HEAD -- src/xlqa/tests` proves the agent
  didn't touch them, so a green run is evidence you produced, not the agent.
- ❌ A missing module is a *collection error*, and pytest stops the whole run
  (`Interrupted: N errors during collection`). That is the expected red state.

### Beat 2: one bounded prompt (tab 1)

**inside Lunar**

```
/new
```

`/new` starts a fresh conversation, so the slice starts from the committed state and `AGENTS.md`, not
from an hour of earlier chat. Then paste the slice's prompt. Every prompt names the slice and criteria,
the files, the tests, what not to touch, the stop condition and the report.

- ✅ Read the transcript as it goes. Press `Esc` the moment it edits a test, touches `data/`, runs
  `uv add`, opens a workbook for writing, or reads anything under `~/.config`.
- ✅ If it stops to ask (as `AGENTS.md` tells it to), answer in one or two sentences, and log it.
- ❌ After 100 tool rounds Lunar pauses until you type `continue`. If a slice gets that far it is
  usually stuck in a fix loop: stop, read the last error yourself, and use the debugging prompt below.
- ❌ Any shell command over 60 seconds is killed. The whole suite runs in under 2 seconds.

### Beat 3: guard the scope and read the diff (tab 2)

```bash
git status --short                 # only "M"/"??" lines for src/xlqa/<module>.py
git diff --stat HEAD -- src/xlqa/tests data pyproject.toml uv.lock AGENTS.md CRITERIA.md .gitignore
                                   # must print NOTHING
git diff                           # read every line of tracked changes
git diff --no-index /dev/null src/xlqa/<new_module>.py | less   # or open new files in your editor
```

Generic checklist for every slice (each slice adds its own):

- [ ] Only allowed files changed, and no module from a later slice appeared.
- [ ] No new dependency, no network call outside `model_client.py`, no `print` outside `cli.py`.
- [ ] No `except Exception`, no `pass` in an `except`, no silent default (`.get(x, 0)` is the classic).
- [ ] No missing value turned into `0` or `""`.
- [ ] Every public name, string and error code matches `CRITERIA.md` exactly.
- [ ] Nothing you couldn't explain line by line in the debrief.

### Beat 4: run every gate yourself (tab 2)

```bash
uv run pytest -q && uv run ruff check && uv run ty check
```

- ❌ Never accept "all tests pass" from the agent's report. The report is a claim; your tab-2 run is the evidence.

### Beat 5: commit, break one line, restore, log (tab 2)

```bash
git add -A && git commit -m "Slice N: <what> (D-00X)"
# now break the line the slice section names, then:
uv run pytest -q                   # must go red, in the tests the slice section names
git restore src/xlqa/              # put it back
uv run pytest -q                   # green again
```

- ✅ The break-one-line check proves the tests can fail. A test that can't fail proves nothing.
- ❌ **Commit before you break the line.** `git restore` goes back to the last commit. Run it before
  committing and you throw away the agent's whole slice.

### When a beat fails

**Tests red after the agent's turn: debugging prompt (inside Lunar)**

```
uv run pytest -q fails with the output below. Explain the cause in two sentences before you
change anything. Then make the smallest fix in src/xlqa/<module>.py only. Do not touch tests.
Run the three checks again and give the AGENTS.md report.

<paste only the failing test names and the assertion lines>
```

**The diff is out of scope or wrong: reject it (tab 2)**

```bash
git restore src/xlqa/              # tracked changes back to the last commit
git clean -n src/xlqa/             # preview untracked files that would be deleted
git clean -fd src/xlqa/            # delete them once the preview looks right
```

Log the rejection in `DECISIONS.md`, and re-prompt after `/new`, naming the exact thing that went wrong.

- ✅ Two attempts per slice is normal. After that, write the hard part yourself and say so in the log.
- ❌ Don't paste a long transcript back. Paste the failing names and assertion lines only.

**Large slices.** Slices 2, 4, 6 and 9 are each about 300 lines. If the agent stops because of the size
rule (`AGENTS.md` section 9), that is the rule working. Reply:

```
Approved: this slice may be up to about 350 lines in its module. Continue.
```

---

## 9. Slice 1: contracts and the workbook reader

**Goal.** Define the citation format and every field of provenance, then read workbooks into plain
records that keep each cell's exact address. Criteria `S1`–`S11`, `W1`–`W5`.

**Why first.** Everything later *carries* a `CellRef` and fills in an `Evidence`. If they exist from the
start, with tests on the label format, no later slice can quietly drop the sheet name or shift a row.
The answer key's 30+ cited cells are checked to exist here, before any logic: if the oracle is wrong,
you want to find out now.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-1/*.py src/xlqa/tests/
uv run pytest -q             # Interrupted: 2 errors during collection
git add src/xlqa/tests && git commit -m "Slice 1: tests (red)"
```

`conftest.py` comes with this slice: it holds the `data_dir` and `answer_key` fixtures and
`parse_label`, which every later slice uses.

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 1 in CRITERIA.md: create src/xlqa/schemas.py and src/xlqa/workbook.py so they meet
S1-S11 and W1-W5. Follow AGENTS.md. The tests for this slice are committed in
src/xlqa/tests/conftest.py, test_schemas.py and test_workbook.py: read them, do not change them.
Cell labels use Excel's sheet quoting exactly (S2, S3). The reader records each cell's own address
from openpyxl, never a position you compute. Open workbooks read-only in effect: never save them.
Do not create any other module and do not start slice 2.
Run uv run pytest -q, uv run ruff check and uv run ty check, then stop and write the
final report from AGENTS.md section 8.
```

**Beat 3: what to look for in this diff**

- [ ] `CellRef` has a validator that ties `cell` to `row` and `column`. Without it, a label and its
      coordinates can disagree and every citation becomes suspect.
- [ ] `Evidence` and `DraftAnswer` are `extra="forbid"`; `DraftAnswer` has no `sources` and no `failed`.
- [ ] The reader opens each file twice (`data_only=False` and `data_only=True`), and stores both the
      formula and the cached value.
- [ ] Addresses come from `cell.coordinate` / `cell.row` / `cell.column_letter`, not from a loop counter.
- [ ] `default_data_dir()` uses `__file__`, never `Path.cwd()`.
- [ ] Nothing reads a workbook at import time.

**Beat 4 (tab 2):** expect `17 passed`. Then look at the cells you worked out by hand:

```bash
uv run python -c "
from xlqa.workbook import default_data_dir, load_workbook_file
s = load_workbook_file(default_data_dir() / 'loan_tape_2026Q3_FINAL.xlsx').sheet('Loan Tape')
assert s is not None
for c in ('G9', 'G14', 'G17', 'G18'):
    r = s.cells[c]; print(r.ref.label, '|', r.value, '|', r.formula, '|', r.cached)"
# loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G9 | 42500 | None | None
# loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G14 | 38000 | None | None
# loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G17 | 5000 | None | None
# loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G18 | None | =SUM(G6:G17) | None
```

**Beat 5: break one line.** In `quote_sheet`, return the name unquoted every time (replace the regex
test with `True`). 13 tests fail, including `test_sheet_names_are_quoted_like_excel` and
`test_every_cell_the_answer_key_cites_exists`. Restore. Then make the reader record no hidden
columns (`hidden_columns=[]`). Expect `test_hidden_parts_comments_and_merges_are_recorded` to fail. Restore.

Suggested log entry: **"Citations are Excel cell labels, defined before any logic"**, with
`test_a_cell_label_names_file_sheet_and_cell` as evidence.

- ❌ pandas `read_excel(header=0)` is the classic shortcut. It drops the title block, invents
  `Unnamed: 3` headers, renumbers rows from 0, and loses notes, hidden flags and formulas. Every one of
  those is something an answer must cite. If the agent reaches for pandas, reject it: it's not installed,
  and it's not allowed.
- ❌ openpyxl's `read_only=True` mode is faster, but its cells carry no comments, and this reader needs
  them (the waiver in `H17`).
- ❌ `data_only=True` alone gives `None` for every formula in our files and loses the formula text. You
  need both views.

## 10. Slice 2: formula values

**Goal.** A small, read-only evaluator for the formula subset our workbooks use, so that a formula with
no stored value still has a value, and an error is an error. Criteria `X1`–`X5`.

**Why now.** Units, tables, totals checks and covenant statuses all need a cell's value. In
`sample-data/`, **every** formula lacks a cached value (requirements H-4), and that's normal for files
written by scripts and exporters. Nothing above this slice can be right until this is.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-2/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 17 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 2: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 2 in CRITERIA.md: create src/xlqa/formulas.py so it meets X1-X5. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_formulas.py: read it, do not change it.
Write a small tokenizer and recursive-descent evaluator. Do not add a formula library.
A cached value always wins. A formula with no cached value is evaluated. An unsupported function or a
circular reference raises UnsupportedFormula; never return 0 or None for something you cannot compute.
Do not change other modules. Do not start slice 3.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] The `func` token is matched **before** `ref`, or `LOG10(` is read as a cell reference.
- [ ] A missing sheet gives `#REF!`, division by zero `#DIV/0!`, and errors propagate through `+` and `SUM`.
- [ ] A cycle is detected with an "in progress" set, not by recursion depth.
- [ ] No `eval()`, no `exec()`. A formula is untrusted input.
- [ ] Unsupported functions raise and name the function. A silent `0.0` is the bug this slice exists to prevent.

**Beat 4 (tab 2):** expect `27 passed`. Then:

```bash
uv run python -c "
from xlqa.formulas import Evaluator
from xlqa.workbook import default_data_dir, load_workbook_file
ev = Evaluator(load_workbook_file(default_data_dir() / 'borrower_financials_ironclad_fabrication.xlsx'))
for c in ('K16', 'J25', 'K19'): print(c, ev.resolve('Quarterly P&L', c))"
# K16 Resolved(value=8950.0, origin='evaluated')
# J25 Resolved(value=5.094972067039106, origin='evaluated')
# K19 Resolved(value=ErrorValue(code='#REF!'), origin='error')
```

`8950` is Ironclad's LTM Adjusted EBITDA (Q-6), and the generator script printed the same figure. That is
an independent check: the test's numbers don't come from the code under test.

**Beat 5: break one line.** Replace the evaluation with `value = 0.0` (the "missing means zero" bug).
16 tests fail, in slices 2, 4, 6, 10 and 11, including `test_ironclad_ltm_and_leverage_are_evaluated`
and `test_a_ref_error_is_an_error_value_not_zero`. Restore.

Suggested log entries: **D-003 "Write a 7-function evaluator; no formula library"** (licenses: `formulas`
is EUPL 1.1+, `pycel` GPLv3; scope: SUM, SUMIF, COUNTIF, IF, MIN, MAX, AVERAGE cover every formula in
the data). **"Cached values win"**: Excel's own result beats ours whenever it exists.

- ✅ `origin` records how each value was obtained (`cached` vs `evaluated`). It ends up in every
  citation, so a reviewer knows when `xlqa` computed a number that Excel never stored.
- ❌ "Recalculate with LibreOffice headless" works on a laptop and fails in CI, in a sandbox, and in
  Lunar's 60-second limit. Keep the evaluator in-process and tested.

## 11. Slice 3: display, parsing and units

**Goal.** Pure functions: what a cell shows (`display`), numbers and dates stored as text, and the unit
and scale of every number. Criteria `U1`–`U6`.

**Why now.** These rules are the most error-prone part of spreadsheet RAG (H-2), and they're pure:
no files, no state. Testing them alone, with 39 small cases, is far cheaper than debugging them
inside table detection later.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-3/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 27 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 3: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 3 in CRITERIA.md: create src/xlqa/values.py so it meets U1-U6. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_values.py: read it, do not change it.
Apply the infer_unit rules in exactly the order U5 gives. Text that is not a well-formed number or
date returns None; never guess. Do not change other modules. Do not start slice 4.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] `infer_unit` checks the rules in U5's order. `"x"` and `%` in the format win over the header;
      `(bps)` beats `$000`.
- [ ] `parse_text_number` rejects `1,2,3` and a lone `(42`. A loose regex turns junk into numbers.
- [ ] `display` keeps the stored value untouched. It's for showing, never for computing.

**Beat 4 (tab 2):** expect `66 passed`. Then:

```bash
uv run python -c "
from xlqa.values import display, infer_unit, parse_text_number
print(display(-1230, '#,##0;(#,##0)'), display(0.065, '0.00%'), parse_text_number('42,500'),
      parse_text_number('S+700 (incl. 200 PIK)'), infer_unit('General', 'Funded (\$000)', False))"
# (1,230) 6.50% 42500.0 None ('USD', 1000)
```

**Beat 5: break one line.** In `infer_unit`, disable the `thousands_note` rule (`if False:`). 5 tests
fail, including `test_unit_rules_apply_in_order` and, in slice 6,
`test_every_answer_key_case_is_answered_by_the_tools`. Restore.

Suggested log entry: **"Every number carries a unit and a scale"**: the value used in arithmetic is in
base units (USD, bps, a fraction for percent), and the stored number and display are kept beside it.

- ✅ Keep three things apart: the **stored** number (42,500), its **display** (`42,500`), and the
  **value** in base units (42,500,000 USD). Citations show all three.
- ❌ `6.50%` is stored as `0.065`. Code that compares it with a spread "in bps" from another quarter's
  tape is off by a factor of 10,000 (Q-11).
- ❌ Northwind reports in whole dollars, Ironclad in thousands (Q-7). A unit decided per *file* instead
  of per *cell* gets one of them wrong.

## 12. Slice 4: finding the tables

**Goal.** Turn each sheet's grid into tables: header rows, title lines, data rows, totals, sections,
footnotes, column labels with periods, row labels, and a fully described cell. Criteria `B1`–`B9`.

**Why now.** It needs values (slice 2) and units (slice 3) for every cell. Everything above it (index,
catalog, tools) works on tables, never on raw grids (H-1, H-6, H-11).

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-4/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 66 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 4: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 4 in CRITERIA.md: create src/xlqa/tables.py so it meets B1-B9. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_tables.py: read it, do not change it.
Split each sheet into column blocks, then find the header, title lines, data rows and notes exactly
as B2-B4 say. A totals row is a cell that is only the word Total (TOTAL_LABEL matches the whole cell).
Every cell value comes from the Evaluator; every unit from infer_unit. Text in a numeric column is
flagged unparsed, never dropped. Do not change other modules. Do not start slice 5.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] Merged header cells take their value from the range's top-left cell (`FY2025` spans `B4:E4`).
- [ ] `TOTAL_LABEL` matches the **whole** cell. See the gotcha below.
- [ ] Section rows (`Addbacks:`) and notes (footnotes) are kept, but never as data rows.
- [ ] `hidden_reason` names what is hidden (`column L hidden`), so the citation can say why.

**Beat 4 (tab 2):** expect `79 passed`. Then:

```bash
uv run python -c "
from xlqa.formulas import Evaluator
from xlqa.tables import detect_tables
from xlqa.workbook import default_data_dir, load_workbook_file
wb = load_workbook_file(default_data_dir() / 'loan_tape_2026Q3_FINAL.xlsx')
for t in detect_tables(wb, Evaluator(wb)):
    print(t.key, t.layout, 'header', t.header_rows, 'rows', len(t.data_rows),
          'totals', [r.row for r in t.rows if r.kind == 'total'], 'notes', [n.ref.cell for n in t.notes])"
# loan_tape_2026Q3_FINAL.xlsx|Loan Tape|A5 long header [5] rows 12 totals [18] notes ['A20', 'A21']
# loan_tape_2026Q3_FINAL.xlsx|Summary|A2 long header [2] rows 7 totals [10] notes []
# loan_tape_2026Q3_FINAL.xlsx|Summary|E2 long header [2] rows 5 totals [] notes []
# loan_tape_2026Q3_FINAL.xlsx|Definitions|A1 long header [1] rows 10 totals [] notes []
# loan_tape_2026Q3_FINAL.xlsx|Q2 working (do not use)|A3 long header [3] rows 2 totals [] notes []
```

Two tables on the Summary sheet, the header found in row 5 under a title block, one totals row,
and two footnotes. Check them against what you saw in Part A.

**Beat 5: break one line.** Change `TOTAL_LABEL` to `r"(?i)^\s*(grand\s+)?total\b"` ("starts with
Total"). 3 tests fail: `test_only_a_real_total_row_is_a_total`, and in later slices
`test_catalog_recall_on_the_answer_key` and `test_a_perfect_model_scores_every_stage`. Restore.

- ❌ **"Starts with Total" is wrong, and it was a real bug in the first draft of the reference implementation.** The
  Definitions tab has a row "Total Net Leverage", and its definition of Commitment starts "Total amount
  the fund…". Both became totals rows and vanished from the data. Match the whole cell.
- ❌ "The first row is the header" fails on every sheet with a title block. Look for the first row with
  two or more text cells.
- ✅ A wide table (periods across, Ironclad) gets `period_end` on each column. That's how "9/30/2026"
  finds Ironclad's FY2027 Q1 without any fiscal-calendar logic (Q-7).

## 13. Slice 5: the index and the catalog

**Goal.** Index the folder: file provenance, version families (FINAL beats draft), the hidden-sheet
policy, table ids, name normalization, conflicts with drafts, and the catalog the model will plan from.
Criteria `I1`–`I10`.

**Why now.** These are decisions *about tables*. And the catalog is the only retrieval in the
system, so you **measure** its recall on the answer key here, before a model can hide a miss.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-5/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 79 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 5: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 5 in CRITERIA.md: create src/xlqa/index.py so it meets I1-I10. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_index.py: read it, do not change it.
card_text must produce exactly the lines I9 lists. The catalog ranks only governing tables, with
rank_bm25.BM25Okapi over tokens() (I8), ties in table order, k=8 by default.
A broken workbook is skipped and named, never fatal. Do not change other modules. Do not start slice 6.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] The governing file is chosen by rule (I5), and superseded tables never enter the catalog.
- [ ] `index_id` comes from file hashes, so the same files always give the same id.
- [ ] `get_index()` is cached and lazy. Nothing reads workbooks at import time.
- [ ] Card values (`values of C (Sector): …`) are present. Without them, "Industrials" matches nothing
      on the loan tape (see below).

**Beat 4 (tab 2):** expect `90 passed`. Then:

```bash
uv run python -c "
from xlqa.index import build_index, catalog, report
from xlqa.workbook import default_data_dir
idx = build_index(default_data_dir())
r = report(idx); print(r.files, r.sheets, r.tables, r.rows, r.superseded_files, [(s.sheet, s.reason) for s in r.skipped])
print(catalog(idx, 'What is our total funded exposure to Industrials?'))"
# 6 14 16 151 ['loan_tape_2026Q3_draft.xlsx'] [('Q2 working (do not use)', 'hidden scratch sheet')]
# ['T4', 'T8', 'T12', 'T6', 'T10', 'T1', 'T5', 'T9']
```

Look at the catalog line: the loan tape the answer needs (`T9`) comes **last** of eight, behind three
Definitions tabs that happen to contain the words "funded" and "exposure". That is keyword retrieval
being fuzzy, live.

**Beat 5: break one line.** Set the catalog's default `k` to 6. Expect
`test_catalog_recall_on_the_answer_key` to fail (Q-2's `T9` drops out). Restore. Then disable the
`values of …` lines in `card_text` (`if False:`). Expect `test_catalog_recall_on_the_answer_key`,
`test_cards_show_units_hidden_columns_and_values` and `test_a_perfect_model_scores_every_stage` to fail. Restore.

Suggested log entry: **D-004 "Catalog k = 8, chosen by measurement"**. The first draft used k = 6 and
missed Q-2 and Q-14. Two fixes, both measured on the answer key: distinct column values on each card
(so "Industrials" hits the loan tape), plural folding (so "loans" matches "Loan"), and k = 8.

- ✅ Retrieval picks *tables*, not rows. A card describes a table in a few lines, so a whole library
  fits in a few dozen cards, and the model picks a table and writes a typed query.
- ✅ Measure recall on known questions **before** tuning prompts. A prompt can't fix a table the model never saw.
- ❌ Plain word matching misses plurals ("loans" vs "Loan") and values that live in cells, not headers.
- ❌ A hidden sheet isn't automatically stale (hidden column L holds useful PM notes). The policy skips
  only hidden sheets whose *names* say scratch, working, old, backup or do not use, and reports each skip.

## 14. Slice 6: typed tools, the correctness gate

**Goal.** Two typed, read-only tools: `lookup` (read cells) and `aggregate` (sum, count, avg, wavg, min,
max over every matching row). Every cell they touch becomes evidence `E<n>` with full provenance; every
computed value becomes a fact `F<n>` that lists its inputs. Criteria `T1`–`T7`.

**Why now.** This is the gate the whole order leads to. `test_every_answer_key_case_is_answered_by_the_tools`
runs each case's `reference_plan` and requires every expected value, every cited cell, every note,
conflict, error and exclusion. **No model is involved.** Once this is green, a wrong number in a
later slice can only come from the model choosing the wrong call, and slice 11 will tell you which.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-6/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 90 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 6: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 6 in CRITERIA.md: create src/xlqa/tools.py so it meets T1-T7. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_tools.py: read it, do not change it.
Filters run over data rows only, never totals. Aggregates use every matching row, exclude and list
cells that are not numbers, and refuse mixed units. Every Evidence is created by Ledger.cell with every
provenance field filled; never build Evidence anywhere else. ToolError messages must list the valid
choices so the model can correct itself. Tools are read-only.
Do not change other modules. Do not start slice 7.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff.** This is where correctness lives, so read it slowly.

- [ ] `matching_rows` iterates `table.data_rows`, not `table.rows`. Totals and section rows never match.
- [ ] Excluded cells are listed with a reason (`not a number: 'S+700 (incl. 200 PIK)'`), never skipped silently.
- [ ] `mixed_units` is raised when cells disagree on `(unit, scale)`. Summing dollars with thousands is
      the classic silent error.
- [ ] Every `Evidence(...)` is built in `Ledger.cell`. A second construction site is a second, untested
      copy of the provenance logic.
- [ ] Notes anywhere in a returned row come along (`H19`'s cure note when you asked for `Actual`), and
      a row label with `(1)` brings footnote `(1)`.
- [ ] `ToolError` messages list the valid tables or columns (`H: Spread (bps)`), so the model can repair its call.

**Beat 4 (tab 2):** expect `101 passed`. Then run Q-2 through the real tool:

```bash
uv run python -c "
from xlqa.index import build_index
from xlqa.schemas import AggregateCall, Filter
from xlqa.tools import Ledger, aggregate
from xlqa.workbook import default_data_dir
idx = build_index(default_data_dir())
r = aggregate(idx, AggregateCall(tool='aggregate', table_id='T9', op='sum', columns=['Funded (\$000)'],
              where=[Filter(column='Sector', op='eq', value='Industrials')]), Ledger())
print(r.facts[0].text)
for e in r.evidence: print(e.evidence_id, e.label, '|', e.row_label, '|', e.display, e.unit, e.scale, '|', e.file_sha256[:12], e.version_role)"
# sum of Funded ($000) over 3 cell(s) = 85,500 ($000) = 85,500,000 USD
# E1 loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G9 | BTC-L004 / Ironclad Fabrication Inc. | 42,500 USD 1000 | 59574d125ae3 governing
# E2 loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G14 | BTC-L009 / Summit Hydraulic Systems Corp. | 38,000 USD 1000 | 59574d125ae3 governing
# E3 loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G17 | BTC-L012 / Ironclad Fabrication, Inc. | 5,000 USD 1000 | 59574d125ae3 governing
```

Same three cells and the same total as your hand calculation in Part A. (The hash prefix matches if
your workbooks are the unmodified sample files.)

**Beat 5: break one line.** In `matching_rows`, iterate `table.rows` instead of `table.data_rows`.
Expect `test_the_sum_uses_every_matching_row_and_skips_the_total_row` to fail: the totals row now
counts. Restore. Then stop attaching row notes (`if False:` in `_attach_row_notes`). Expect
`test_notes_and_footnotes_travel_with_their_rows` to fail. Restore.

Suggested log entries: **"Typed tools, not model-written SQL"**: two tools with validated arguments
are an allowlist; free SQL is an injection surface and an untestable one. **"Retrieval finds the
table; code finds the rows"**.

- ❌ **Why sums can't come from retrieval (H-3).** A top-k similarity search returns the k rows that
  *look* most like the question. "Sum Industrials" needs *all three* Industrials rows and *none* of the
  others. With k = 2 you miss one; with k = 10 you include near-misses. Either way the total is wrong,
  and nothing tells you. Filters in code return every match, exactly.
- ❌ If you see a total computed anywhere outside `tools.py`, or a prompt that asks the model to add
  numbers, reject the diff.
- ✅ Q-3 shows name matching earning its keep: `Ironclad Fabrication Inc.` (row 9) and
  `Ironclad Fabrication, Inc.` (row 17) both match one `eq` filter, so the borrower's exposure is
  52,500 / 47,500, not 42,500 / 42,500.

## 15. Slice 7: traces and output validation

**Goal.** Redacted trace events (the raw material of the progress output), detection and stripping of
instruction-like text, and the validator that checks every draft answer: ids exist, statuses fit, and
every number in the explanation comes from the evidence. Criteria `R1`–`R5`, `V1`–`V3`.

**Why now.** The guard goes in **before** the model. The first model output this project ever sees
will already be checked.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-7/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 101 passed, 2 errors
git add src/xlqa/tests && git commit -m "Slice 7: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 7 in CRITERIA.md: create src/xlqa/trace.py and src/xlqa/validate.py so they meet R1-R5 and V1-V3.
Follow AGENTS.md. The tests are committed in src/xlqa/tests/test_trace.py and test_validate.py: read
them, do not change them. Use the exact regular expressions and error messages from CRITERIA.md.
allowed_numbers runs evidence text through strip_instructions first. Trace events never hold prompts,
cell text or keys. Do not change other modules. Do not start slice 8.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] `allowed_numbers` strips instruction-like sentences before taking numbers from evidence text.
- [ ] Conflict values are allowed (see the gotcha below).
- [ ] `validate_draft` returns **all** errors in V3's order; the repair prompt sends the whole list back.
- [ ] Citation ids (`E1`, `F1`) are removed from the explanation before the number check.
- [ ] The regexes match `CRITERIA.md` character for character. An "improved" regex is an untested regex.

**Beat 4 (tab 2):** expect `112 passed`. Then:

```bash
uv run python -c "
from xlqa.index import build_index
from xlqa.schemas import AggregateCall, DraftAnswer, Filter
from xlqa.tools import Ledger, aggregate
from xlqa.validate import validate_draft
from xlqa.workbook import default_data_dir
idx = build_index(default_data_dir())
res = [aggregate(idx, AggregateCall(tool='aggregate', table_id='T9', op='sum', columns=['Funded (\$000)'],
       where=[Filter(column='Sector', op='eq', value='Industrials')]), Ledger())]
for text in ('Industrials funded exposure is 85,500,000 USD [F1].', 'Industrials funded exposure is about 85.5 million USD.'):
    print(validate_draft(DraftAnswer(status='answered', explanation=text, citations=['F1']), res, 'Industrials exposure?'))"
# []
# ['numbers not supported by evidence: [85.5]']
```

**Beat 5: break one line.** In `allowed_numbers`, use `ev.text` instead of `strip_instructions(ev.text)`.
Expect `test_a_number_that_only_appears_in_injected_text_is_not_allowed` to fail. Restore. Then
remove the conflict loop. Expect `test_numbers_from_a_reported_conflict_are_allowed` and (in slice 9)
`test_conflicts_and_notes_reach_the_model_as_data` to fail. Restore.

Suggested log entry: **"Strict number check: '85.5 million' is rejected"**. A false rejection costs
one repair; a false acceptance ships a wrong figure.

- ❌ **Rules that contradict each other make a model loop.** The answer prompt (slice 9) tells the
  model to *mention conflicts*. The first draft of this validator rejected the draft's value (82,000) as
  unsupported, so a model that obeyed the prompt failed validation twice. The slice-9 test caught it.
  Whenever you add a prompt rule, check that the validator allows what the rule asks for.
- ❌ Regex stripping alone is a weak defence against injection. The real defence is structural: values
  come from code, and every number must trace back to non-injected evidence.

## 16. Slice 8: model client and the naive baseline

**Goal.** One module that talks to Mistral (timeouts, bounded retries, no retry on 401/403, usage,
JSON parsing) and a `ScriptedModel` for tests, plus the naive baseline. Criteria `M1`–`M8`, `N1`.

**Why now, and why it's quick.** `M1`–`M8` and `test_model_client.py` are the exposure kit's, with
the package renamed. ✅ Reusing a proven component with its tests is good engineering, not cutting
corners. The naive baseline is new: it shows what you are beating.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-8/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 112 passed, 2 errors
git add src/xlqa/tests && git commit -m "Slice 8: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 8 in CRITERIA.md: create src/xlqa/model_client.py and src/xlqa/naive.py so they meet M1-M8
and N1. Follow AGENTS.md. The tests are committed in src/xlqa/tests/test_model_client.py and
test_naive.py: read them, do not change them. Use httpx2 (already installed). Never call the real
API, never read or print a key, and do not run pytest -m live. Do not change other modules.
Do not start slice 9. Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] `httpx2` is imported in `model_client.py` and nowhere else: `grep -rn httpx2 src/xlqa --include=*.py | grep -v tests`.
- [ ] 401 and 403 are checked **before** the transient-status branch, and raise at once.
- [ ] Retries are bounded by `max_retries`. A `while True` with no exit on the count loops forever
      the first time Mistral rate-limits you.
- [ ] `naive.py` really is naive. Don't let the agent "improve" it.

**Beat 4 (tab 2):** expect `123 passed`.

**Beat 5: break one line.** Change the 401/403 check to `(999,)`. Expect
`test_bad_credentials_are_never_retried` to fail. Restore.

- ✅ Read `test_naive.py` and say out loud why the naive baseline is dangerous: its prompt contains the
  superseded draft, the injected hidden note and formulas with no values, and its answer has no citation
  and no check. It returns `$591,000k` and nothing stops it.
- ❌ Fake keys in tests contain `FAKEFAKEFAKE`. If the agent writes any key-like string into a module, reject the diff.

## 17. Slice 9: the request path

**Goal.** `ask()`: catalog, plan (typed calls, one repair), tools (a `ToolError` goes back to the model
once), a bounded context of tagged facts and evidence, the answer (validated, one repair), and the
sources built **by code** from the cited ids. Budgets, deadline, and one status for every failure.
Criteria `H1`–`H13`.

**Why now.** It's only wiring. The catalog, tools, validator and client are all proven, so if this slice
goes red, the fault is in how they're connected.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-9/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 123 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 9: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 9 in CRITERIA.md: create src/xlqa/harness.py so it meets H1-H13. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_harness.py: read it, do not change it.
Use PLAN_PROMPT and ANSWER_PROMPT exactly as written in H3. The answer's sources come only from the
cited ids, through the Ledger (H10); never from model text. Values come from facts, never from the
explanation. Map every failure exactly as H12 says, and do not use a broad except.
Do not change other modules. Do not start slice 10.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] `Answer.sources` is built by `sources_for` from the Ledger, and a cited fact brings all its input cells.
- [ ] An `answered` answer with no sources raises `StageFailed("missing_sources")`.
- [ ] A `ToolError` is sent back with its message (so the model sees the valid columns), and both
      repair loops stop after `max_repairs + 1` attempts.
- [ ] The context wraps each item in `<fact>` / `<evidence>` tags and passes evidence text through `strip_instructions`.
- [ ] The prompts are byte-for-byte the H3 text.
- [ ] `ty check` passes. A variable bound only inside `try` and used after it is a real bug on the
      path where the model call raises.

**Beat 4 (tab 2):** expect `137 passed`. Then run Q-2 end to end with a scripted model:

```bash
uv run python -c "
import asyncio
from xlqa.harness import ask
from xlqa.model_client import ScriptedModel
from xlqa.trace import Tracer
plan = {'calls': [{'tool': 'aggregate', 'table_id': 'T9', 'op': 'sum', 'columns': ['Funded (\$000)'],
                   'where': [{'column': 'Sector', 'op': 'eq', 'value': 'Industrials'}]}]}
ans = {'status': 'answered', 'explanation': 'Funded exposure to Industrials is 85,500,000 USD [F1].', 'citations': ['F1']}
t = Tracer()
o = asyncio.run(ask({'question': 'What is our total funded exposure to Industrials?'}, ScriptedModel([plan, ans]), tracer=t))
a = o.answer
print(a.status.value, [f.value for f in a.facts], a.citations)
for s in a.sources: print(' ', s.evidence_id, s.label, '=', s.display, s.unit, 'x', s.scale)
print('\n'.join(f'{e.stage:8} {e.outcome:6} {e.evidence_ids}' for e in t.events))"
# answered [85500000.0] ['F1']
#   E1 loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G9 = 42,500 USD x 1000
#   E2 loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G14 = 38,000 USD x 1000
#   E3 loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!G17 = 5,000 USD x 1000
# catalog  ok     []
# plan     ok     []
# plan     ok     []
# tool     found  ['E1', 'E2', 'E3', 'F1']
# answer   ok     []
# answer   ok     ['F1']
# final    ok     []
```

The model cited one id, `F1`. Code turned it into three cited cells.

**Beat 5: break one line.** Make `sources_for` return an empty source list. 13 tests fail across
slices 9, 10 and 11, including `test_a_cited_fact_brings_every_input_cell_as_a_source`. Restore.
Then set `max_repairs` to `0`. Expect 3 failures, including `test_a_tool_error_goes_back_to_the_model_with_the_valid_choices`. Restore.

Suggested log entries: **"One repair per stage"**, **"A tool error is a repair, not a crash"** (the
error message lists the valid columns, and the model usually fixes its call in one try), and
**"`no_match` is its own status"** (a search that matched nothing still cites the header it searched).

- ✅ Read `test_injected_text_is_flagged_in_the_trace_and_never_reaches_the_model` next to the code
  until you can explain the layers: the hidden `L13` text is replaced before the model sees it, the
  trace flags it, and even a model that obeyed it couldn't ship a number that isn't in the evidence.
- ❌ An empty index must not call the model. "No workbooks" is answered in code, cheaply and honestly.

## 18. Slice 10: the command line and the sources list

**Goal.** `xlqa index` and `xlqa ask`: progress output, the answer, computed facts, the full sources
list with metadata, the tables consulted and a run line; `--json` for everything. Criteria `L1`–`L5`.

**Why now.** It only presents what slice 9 returns. It comes after slice 9 so that the sources list
shows exactly what the `Answer` holds, with nothing recomputed for display.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-10/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 137 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 10: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 10 in CRITERIA.md: create src/xlqa/cli.py and src/xlqa/__main__.py so they meet L1-L5.
Follow AGENTS.md. The tests are committed in src/xlqa/tests/test_cli.py: read it, do not change it.
USAGE is exactly the L1 text. The sources list prints every field L5 names from the Answer as it is;
it never recomputes a value. main() takes model_factory, data_dir and out so tests need no network.
Do not change other modules. Do not run xlqa ask. Do not start slice 11.
Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] Bad usage prints `USAGE` and returns 2 **before** building an index or a model.
- [ ] The default model factory reads `MISTRAL_MODEL` and `MISTRAL_API_KEY` and exits with a message if
      either is missing. It never prints the key.
- [ ] `print` appears only here, through the `out` stream.

**Beat 4 (tab 2):** expect `147 passed`. Then:

```bash
uv run xlqa index
# Indexed 6 files, 14 sheets, 16 tables, 151 data rows from .../excel-qa/data (index 5f07b971cb31).
#   superseded: loan_tape_2026Q3_draft.xlsx
#   skipped: loan_tape_2026Q3_FINAL.xlsx / Q2 working (do not use): hidden scratch sheet
uv run xlqa                         # usage, exit 2
```

To see the full sources list without a key, drive `main` with a scripted model:

```bash
uv run python -c "
from xlqa.cli import main
from xlqa.model_client import ScriptedModel
plan = {'calls': [{'tool': 'lookup', 'table_id': 'T3', 'columns': ['Threshold', 'Actual', 'Status'],
         'where': [{'column': 'Borrower', 'op': 'eq', 'value': 'Ironclad'}, {'column': 'Test Period', 'op': 'eq', 'value': 'Q3 2026'}]}]}
ans = {'status': 'answered', 'explanation': 'Tested at 5.09x against a 4.75x maximum: BREACH, but a note says the default was waived.', 'citations': ['E1', 'E2', 'E3']}
main(['ask', 'Did Ironclad pass its leverage covenant in Q3 2026?'], model_factory=lambda: ScriptedModel([plan, ans]))"
```

You should see the output in section 3, including the waiver note on `H17`.

**Beat 5: break one line.** Make bad usage return 0. Expect `test_bad_usage_prints_usage_and_does_nothing` to fail. Restore.

- ✅ The progress output is how users tell a search problem from an answer problem (requirements,
  acceptance criterion 13): a `tool found` line with the right cells but a wrong explanation is an
  answer-stage problem; a `catalog` line without the right table is a search problem.
- ❌ Don't format numbers again in the CLI. `display` and `unit_note` already say what the cell
  shows and means; a second formatter is a second place for a units bug.

## 19. Slice 11: evaluation by stage

**Goal.** Load the answer key, score each run stage by stage (catalog, tools, values, citations,
status), and report counts with denominators. Criteria `E1`–`E4`.

**Beat 1 (tab 2)**

```bash
cp $RE/kit/tests/slice-11/*.py src/xlqa/tests/
uv run pytest -q --continue-on-collection-errors    # 147 passed, 1 error
git add src/xlqa/tests && git commit -m "Slice 11: tests (red)"
```

**Beat 2 (inside Lunar)**

```
/new
```

```
Slice 11 in CRITERIA.md: create src/xlqa/evals.py so it meets E1-E4. Follow AGENTS.md.
The tests are committed in src/xlqa/tests/test_evals.py: read it, do not change it.
Read the cases from data/answer_key.json; do not change that file. evaluate returns counts, never
percentages. Do not change other modules. Run the three checks, then stop and write the AGENTS.md report.
```

**Beat 3: what to look for in this diff**

- [ ] `score` checks `required_cells` twice: against the tool evidence (`tools`) and against the
      answer's sources (`citations`). That's what separates a retrieval miss from an answer that under-cites.
- [ ] `evaluate` returns `(passed, total)` per stage.

**Beat 4 (tab 2):** expect `151 passed, 3 deselected`.

**Beat 5: break one line.** Make the `citations` stage always `True`. Expect
`test_a_model_that_under_cites_fails_only_the_citation_stage` to fail. Restore.

- ✅ Notice what that test shows: a model that cites only its first evidence id still scores 15/15 on
  tools, values and status, and drops only on citations. Scoring by stage tells you **which** stage to
  fix: here, the answer prompt, not retrieval.

## 20. Slice 12: end to end with the real model

**Goal.** Prove the whole path against `mistral-medium-3-5`. No new code, and no Lunar: this slice is yours.

**Step 1: add the live tests (tab 2)**

```bash
cp $RE/kit/tests/slice-12/*.py src/xlqa/tests/
uv run pytest -q                      # 151 passed, 3 deselected
git add src/xlqa/tests && git commit -m "Slice 12: live end-to-end tests"
```

**Step 2: run them with the key scoped to one command (tab 2 only)**

```bash
MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)" MISTRAL_MODEL=mistral-medium-3-5 \
  uv run pytest -q -m live
```

Expected: `3 passed, 151 deselected`. Q-1 checks the cited cell and its provenance; Q-2 checks that
the total came from a fact and that all three rows are cited; Q-13 checks that "not covered" invents nothing.

**Step 3: ask real questions and read the progress output (tab 2)**

```bash
export_key() { MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)" MISTRAL_MODEL=mistral-medium-3-5 "$@"; }
export_key uv run xlqa ask "Which covenants had less than 10% cushion in Q3 2026?"
export_key uv run xlqa ask "What is Northwind's funded balance?"
export_key uv run xlqa ask --json "What was Ironclad's LTM cash interest expense?" > q15.json
```

Read the first `Progress:` line that isn't `ok` or `found`: that is the stage to fix.

| What you see | Stage | Fix |
|---|---|---|
| The right table isn't in `catalog ok [...]` | catalog | A search problem. Add a test case, then improve the card text (I9) or k. Never the prompt first. |
| `tool error ... unknown_column` then success | plan | Normal: the error listed the valid columns and the model repaired its call. |
| `tool error` twice, `failed: tool_error:...` | plan | The model can't name the column. Check the card shows it clearly. |
| `answer invalid`, `numbers not supported: [85.5]` | answer | The model rounded. Expected, repaired once. |
| `answered` but a cell you expected isn't in `Sources` | answer | The model under-cited. Slice 11's citation stage measures this. |
| `final stop failed: model_auth_failed` | client | Key file empty or wrong. Never retried, by design. |

**Step 4: measure the answer key live (tab 2).** About 30 model calls.

```bash
MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)" MISTRAL_MODEL=mistral-medium-3-5 \
  uv run python - <<'EOF'
import asyncio

from xlqa.evals import evaluate, load_cases
from xlqa.index import build_index
from xlqa.model_client import MistralClient, ModelConfig
from xlqa.workbook import default_data_dir


async def main() -> None:
    index = build_index(default_data_dir())
    cases = load_cases(default_data_dir() / "answer_key.json")
    client = MistralClient(ModelConfig.from_env())
    try:
        scores = await evaluate(cases, lambda case: client, index)
    finally:
        await client.aclose()
    for stage, (passed, total) in scores.items():
        print(f"{stage:10} {passed}/{total}")


asyncio.run(main())
EOF
```

Copy the printed counts into your README with the date and the model id.

- ✅ Report "13/15 citations", never "87%". The denominator is part of the result.
- ✅ `"$(cat ...)"` puts the key in that one command's environment and nowhere else.
- ❌ Never run these in tab 1, and never `export` the key.
- ❌ If a live case fails, don't ask Lunar to "make the live test pass". Find the first failing stage,
  write a scripted test that reproduces it (`ScriptedModel` with the model's real output from
  `state.model_outputs`), commit it red, and run a normal slice loop for the fix.

## 21. Part D: challenge, document, submit

### Step D1: ask for gaps, read-only (inside Lunar)

```
/new
```

```
Do not edit any file. Read CRITERIA.md, rag-over-excel requirements section 7 (if present) and the
code and tests in src/xlqa/. List up to eight behaviors the tests do not cover, most consequential first.
For each, give the criterion id, a one-line scenario with a cell from data/, and the expected status.
Do not write the tests.
```

Good candidates: an aggregate over a hidden row, a question about the hidden scratch sheet's stale
value, a `wavg` whose weights include an error, a lookup of more than 25 rows, two drafts in one
family with no FINAL. For each one you take on, write the test yourself, commit it red, and run one slice loop.

### Step D2: write the README yourself (tab 2)

`AGENTS.md` forbids the agent to edit `README.md`, so it's yours. Keep it short:

- How to run: `uv sync`, `uv run pytest -q`, `uv run xlqa index`, the live command (variable **names** only).
- Design: the slice order and why (section 2), what the model decides versus what code decides, and
  the sources list with its metadata (section 3).
- Results: test counts per slice, and the live stage counts with denominators, date and model id.
- Limitations: the formula subset, the strict number check, regex-only injection stripping, no saved
  index, no cross-workbook joins, fictional data.
- AI use: point to `DECISIONS.md` and `git log --oneline`.

### Step D3: final checks (tab 2)

```bash
git status --short                                   # clean
uv run pytest -q && uv run ruff check && uv run ty check
uv build && tar tzf dist/*.tar.gz | grep -c '/tests/'   # 0: no tests in the sdist
grep -rIl --exclude-dir=.venv --exclude-dir=.git "$(cat ~/.config/mistral/api_key)" . ; echo "exit $? (1 means the key is nowhere)"
git log --oneline | head -30
```

**Checkpoint:** 151 passed (3 deselected), ruff and ty clean, the live run recorded, no key in the tree,
and a git log that tells the story: tests (red), slice, tests (red), slice, …

- ✅ Stop prompting at least 30 minutes before the end. Late agent changes are the ones you won't review properly.
- ❌ Don't reinstall or update Lunar on the morning of the assessment.

## 22. Debrief: what to show

| You may be asked | Show |
|---|---|
| Why this architecture? | Retrieval picks tables (catalog), the model picks typed calls, code reads cells and does all arithmetic, the model explains, code validates and attaches sources. The naive baseline (`test_naive.py`) is the simpler option you rejected. |
| Why this build order? | Section 2 and D-002: each layer was tested before anything depended on it; the tools answered the whole answer key before any model code existed; each slice passes alone. |
| How do you know an answer is correct? | Q-2 by hand (Part A), the tool test asserting 85,500,000 and cells G9, G14, G17, the validator, the sources list you can click through, and the live run. |
| Where did each number come from? | The sources list: file, sheet, cell, row and column labels, raw value, formula, origin, unit and scale, file hash and version. Code wrote all of it; the model wrote only `F1`. |
| What was hard about Excel? | Pick two of section 7 of the requirements with your fix: "Total Net Leverage" as a totals row (slice 4), formulas with no values (slice 2), the catalog missing Q-2 until you measured it (slice 5), the validator contradicting the prompt (slice 7). |
| What did you do, and what did the agent do? | `git log --oneline`: every "tests (red)" commit is yours, every slice commit is the agent's, reviewed by you. `DECISIONS.md` lists where you overrode it. |
| What would you improve with another day? | The largest measured gap in your live stage counts, and the test that would prove the fix. |

## 23. Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `/context` doesn't list `AGENTS.md` | Lunar started outside `$XQ` | `Ctrl+D`, `cd $XQ`, `lunar` |
| `Interrupted: N errors during collection` | A slice's tests are in, its module isn't yet | Expected red state; `--continue-on-collection-errors` shows the rest |
| `ModuleNotFoundError: No module named 'xlqa'` | Project not installed into `.venv` | `uv sync` (needs `[tool.uv] package = true`) |
| `fixture 'data_dir' not found` | Slice 1's `conftest.py` wasn't copied | `cp $RE/kit/tests/slice-1/conftest.py src/xlqa/tests/` |
| `uv run xlqa` fails with `No module named 'xlqa.cli'` | Before slice 10 | Expected; use `uv run python -c ...` checks until then |
| A formula cell reads as `None` | Reader used only `data_only=True` | W5: open twice, keep formula and cached value |
| Totals doubled, or a definitions row missing | `TOTAL_LABEL` matches a prefix | B4: match the whole cell |
| Q-2's table not in the catalog | Card values missing, or k too small | I9 values lines; I10 k = 8 |
| `numbers not supported by evidence: [82000.0]` on a conflict | Validator ignores conflicts | V2: allow each conflict's display numbers |
| `failed: missing_sources` | An `answered` draft cited nothing usable | Check H10's `sources_for`; check the validator requires a citation |
| ty: `truthiness-test-of-none-union` | `if cell.note:` on `str \| None` | `if cell.note is not None:` |
| ty: `unsound-return` on a regex group | `m.group(1)` is untyped | `str(m.group(1))` |
| ruff `TID252` / `BLE001` | Relative import / broad except | Absolute import / specific exception |
| Agent edited a test | It tried to make red go green the easy way | Reject the diff (`git restore`), log it, re-prompt quoting `AGENTS.md` section 7 |
| Lunar paused, asks you to type `continue` | 100 tool rounds | Usually a fix loop: stop, read the error, use the debugging prompt |
| Live tests show `3 skipped` | Key or model variable empty in that command | Check `cat ~/.config/mistral/api_key` prints a key (tab 2 only) |

## 24. Dos and don'ts

**Order and control**

- ✅ Build bottom-up: citations and the answer key first, the model last.
- ✅ One slice per prompt, tests committed red first, `/new` at the start of each slice.
- ✅ Reject any diff that creates a module from a later slice.
- ❌ Don't start with a model demo, or with row retrieval. Both make every later failure ambiguous.
- ❌ Don't rely on "do not edit" in a prompt. Check `git status` afterwards.
- ❌ Don't `export` your key in a terminal that runs Lunar.

**Spreadsheet correctness**

- ✅ Keep every cell's exact Excel address from the first line of code.
- ✅ Keep stored value, display and base-unit value apart, with the unit and scale.
- ✅ Treat empty, error, formula-without-value and unparsed text as what they are, never zero.
- ✅ Retrieve tables; filter and compute rows in code, over every match.
- ✅ Measure catalog recall on the answer key before touching prompts.
- ❌ Don't let the model add, convert, filter or pick periods.
- ❌ Don't let the model write a file name, sheet, cell or value into a source.
- ❌ Don't drop notes, footnotes, hidden flags or conflicts: they change what a number means.

**Record**

- ✅ One `DECISIONS.md` entry per real choice, referenced in the commit message.
- ✅ Report evaluation results as counts with denominators, with the date and the model id.
- ❌ Don't paste `/request` output, traces or logs anywhere before checking them for the key.

## 25. Extensions

Each one is a full slice loop: write the criteria and the test first, commit red, then prompt. They map
to the requirements' features that this build leaves out.

1. **Saved index (F-1, NF-6).** Write the index to `.xlqa/index.json` with its `index_id`; `ask` loads
   it and refuses a stale one (a file hash changed). Test with `tmp_path`.
2. **Trends (F-14).** An `aggregate` over a wide table's row with `columns` set to periods already
   sums; add a `series` tool that returns one evidence per period in date order, for "how has revenue moved".
3. **Joins across workbooks (F-16, H-13).** A `join` tool from the tracker's short names to the loan
   tape's borrowers via `normalize_name`, with ambiguous matches reported, never merged.
4. **Definitions (F-18, H-14).** Put each Definitions tab's terms on the catalog cards, and make the
   answer state the definition used.
5. **Follow-ups (F-19).** Keep the Ledger across turns in a session, so an `E` id from turn 1 can be cited in turn 2.
6. **Change detection (F-21).** A `compare` tool over two tables of one family (Q2 vs Q3) matched by Loan ID.
7. **More formats (F-24).** `.csv` through the same table model; legacy `.xls` reported as skipped with a reason.
8. **Checkpoint and replay.** Save `ExecutionState` after each stage, as the exposure harness does.

❌ Don't edit the files in `data/` to make a test pass. Build any extra workbook in `tmp_path` with openpyxl.

## 26. What was and was not verified

**Run and passing, on 2026-12-18.** A reference implementation (`reference-implementation/`) was built
from `CRITERIA.md` in a project set up as in Part A, with the dependency versions listed in step A3. Against it:

- all kit tests passed (151 passed, 3 live tests deselected), and `ruff check` and `ty check` (all rules as errors) passed;
- the project was rebuilt **one slice at a time**, with only that slice's and earlier slices' modules
  and tests present. After every slice, pytest, ruff and ty all passed, with the totals in section 2
  (17, 27, 66, 79, 90, 101, 112, 123, 137, 147, 151, then 151 + 3 deselected). This shows that no slice
  depends on a later one;
- every break-one-line check in this tutorial was applied and failed the tests named;
- all 15 answer-key cases were answered by the tools alone, and an oracle model scored 15/15 on every
  evaluation stage; a model that under-cites dropped only on citations;
- `uv run pytest -q -m live` with no key gave `3 skipped`, which confirms that `-m live` overrides the default;
- `uv build` produced a wheel and sdist with no `tests/` folders; `xlqa` installed as an editable package;
- every command in the Beat 4 checks and section 3 was run, with a scripted model in place of Mistral,
  and its output is the one shown (the `modified` times and the run ids differ on your machine);
- the licenses of `formulas` (EUPL 1.1+) and `pycel` (GPLv3) were read from PyPI on 2026-12-18.

Three gotchas in this tutorial were found by these tests, in the first draft of the reference
implementation: the "starts with Total" totals rule (slice 4), the catalog missing Q-2 at k = 6
(slice 5), and the validator rejecting conflict values that the prompt asks the model to mention (slice 7).

**Not run.**

- None of the Lunar prompts were run against Mistral, so the agent's behavior on each slice is a
  prediction. Expect to reject at least one diff, most likely in slices 4 and 6.
- The live tests and the live evaluation (slice 12) were not run, because they need your key and cost
  tokens. Run them during your rehearsal and record the counts.
- Workbooks saved by Excel itself (with cached values) were not tested; the evaluator path covers files
  without them, and cached values take precedence by design (X3).

**Sources:** [the requirements](rag-over-excel-requirements.md); the [exposure-harness tutorial](../running-example-demo/lunar-exposure-harness-tutorial-wsl.md)
and its kit (format, Lunar loop, model client criteria M1–M8); [Lunar WSL setup](../setup/lunar-wsl-setup.md);
PyPI for package versions and licenses on 2026-12-18.

# xlqa reference implementation

A finished build of `xlqa`, written from [../kit/CRITERIA.md](../kit/CRITERIA.md). It passes every test
in [../kit/tests/](../kit/tests/).

❌ **Don't read this before you finish your own build.** The tutorial teaches you to review an agent's
diff against a spec. With the answer open next to you, you check the diff against this code instead,
and you learn nothing about reviewing.

✅ Use it afterwards to compare designs, or to find out whether a failing kit test is your bug or the kit's.

## Run it

```bash
uv sync                      # creates .venv and installs xlqa as an editable package
uv run pytest -q             # 151 passed, 3 deselected (the live tests)
uv run ruff check
uv run ty check
uv run xlqa index            # Indexed 6 files, 14 sheets, 16 tables, 151 data rows ...
```

Asking questions needs a Mistral key. Keep it out of your shell's environment and pass it to one command:

```bash
MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)" MISTRAL_MODEL=mistral-medium-3-5 \
  uv run xlqa ask "What is our total funded exposure to Industrials?"
MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)" MISTRAL_MODEL=mistral-medium-3-5 \
  uv run pytest -q -m live
```

The live commands weren't run when this build was checked.

## Layout

| Module | Slice | Role |
|---|---|---|
| `schemas.py` | 1 | `CellRef`, `Evidence` (every provenance field), `Fact`, tool calls, `DraftAnswer`, `Answer` |
| `workbook.py` | 1 | Reads each workbook twice (formulas and cached values), with hidden parts, notes and merges |
| `formulas.py` | 2 | Read-only evaluator for SUM, SUMIF, COUNTIF, IF, MIN, MAX, AVERAGE |
| `values.py` | 3 | Display formatting, text-number and text-date parsing, unit and scale rules |
| `tables.py` | 4 | Table detection: headers, titles, totals, sections, notes, periods, labeled cells |
| `index.py` | 5 | Files, versions, hidden-sheet policy, conflicts, cards, the BM25 catalog |
| `tools.py` | 6 | `lookup` and `aggregate`, and the `Ledger` that creates every `E` and `F` id |
| `trace.py`, `validate.py` | 7 | Redacted trace events, instruction stripping, the draft-answer validator |
| `model_client.py`, `naive.py` | 8 | Mistral client with bounded retries, `ScriptedModel`, the naive baseline |
| `harness.py` | 9 | `ask()`: catalog, plan, tools, answer, sources built from cited ids |
| `cli.py`, `__main__.py` | 10 | `xlqa index`, `xlqa ask [--json]` |
| `evals.py` | 11 | Answer-key cases and stage-by-stage scoring |

`data/` is a copy of [../sample-data/](../sample-data/) (workbooks and `answer_key.json`). The tests live
in `src/xlqa/tests/`, the same files as the kit's slice folders.

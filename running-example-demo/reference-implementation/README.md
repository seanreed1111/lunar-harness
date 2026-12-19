# Reference implementation

A finished harness built from `kit/CRITERIA.md`, in a project made with Part A's commands. Section 19 of the tutorial says what was verified against it. Its tests and data are identical to `../kit/tests/` and `../data/`.

**Spoiler.** It is the answer to every slice. Do your own build with Lunar first. Afterwards, use this to compare diffs, or to check that a test can pass at all when an agent claims it cannot.

## Run it

```bash
uv sync
uv run pytest -q          # 91 passed, 2 deselected
uv run ruff check
uv run ty check
```

The two live tests call Mistral and are off by default. To run them, set the key for that one command only:

```bash
MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)" MISTRAL_MODEL=mistral-medium-3-5 uv run pytest -q -m live
```

## Modules

| Module | Slice | Criteria |
|---|---|---|
| `src/harness/data.py`, `schemas.py` | 1 | D1–D6, S1–S8 |
| `src/harness/model_client.py`, `naive.py` | 2 | M1–M8, N1 |
| `src/harness/tools.py` | 3 | T1–T7 |
| `src/harness/trace.py`, `validate.py` | 4 | R1–R5, V1–V4 |
| `src/harness/harness.py` | 5 | H1–H11 |
| `src/harness/evals.py` | 6 | E1–E5 |

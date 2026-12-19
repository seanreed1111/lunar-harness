# Acceptance criteria: `retrieve()`

This file is the spec. If code and this file disagree, this file wins.
If a rule here is unclear or two rules conflict, stop and ask. Do not guess.

## Function

File: `src/retrieval/search.py`

```python
def retrieve(query: str, docs: list[dict], k: int = 3) -> list[dict]: ...
```

- `docs` is a list of dicts. Each dict has an integer `"id"` and a string `"text"`.
- The function returns a new list. It never changes `docs` or the dicts inside it.
- The dicts in the result are the same objects as in `docs`, not copies.

## Criteria

Each criterion has a number. Reports and tests refer to these numbers.

1. **Tokens.** Make the text lowercase. Split it on anything that is not an ASCII letter (`a-z`) or digit (`0-9`). Drop empty pieces.
2. **Score.** A doc's score is the number of distinct query tokens that appear among the doc's tokens. A word repeated in the query or the doc counts once.
3. **No zero scores.** A doc with score 0 is never returned.
4. **Order.** Sort by score, highest first. Break ties by `"id"`, lowest first.
5. **Limit.** Return at most `k` docs. If `k <= 0`, return `[]`.
6. **Standard library only.** No new dependencies. Type hints on every public function.

## Examples

Use these to check your reading of the criteria. Each one must come out exactly as shown.

Docs used below:

```python
DOCS = [
    {"id": 2, "text": "Rate caps and floors"},
    {"id": 1, "text": "rate caps!"},
    {"id": 3, "text": "Covenant breach notice"},
]
```

| Call | Result (ids) | Criteria |
|---|---|---|
| `retrieve("RATE caps", DOCS, k=2)` | `[1, 2]` | 1, 2, 4 |
| `retrieve("caps", DOCS, k=3)` | `[1, 2]` | 3, 4 |
| `retrieve("liquidity", DOCS)` | `[]` | 3 |
| `retrieve("caps", DOCS, k=0)` | `[]` | 5 |
| `retrieve("caps", DOCS, k=-1)` | `[]` | 5 |
| `retrieve("rate rate rate", DOCS, k=3)` | `[1, 2]` | 2 |
| `retrieve("", DOCS)` | `[]` | 1, 3 |
| `retrieve("caps", [], k=3)` | `[]` | 3 |
| `retrieve("a-b", [{"id": 1, "text": "a b"}])` | `[1]` | 1 |

## Out of scope

Do not add any of these. If you think one is needed, stop and ask.

- Stemming, synonyms, stop words, or fuzzy matching.
- Non-ASCII letters. `café` splits into `caf`. This is intended.
- Input validation or custom exceptions. Bad input may raise the normal Python error.
- Caching, logging, or any I/O.
- Changing the `docs` format.

## Slices

Work on one slice per prompt. Stop after each slice.

| Slice | Criteria | What to do |
|---|---|---|
| A | 1, 2 | Tokenize and score |
| B | 3, 4 | Filter zeros and sort |
| C | 5 | Apply `k` |
| D | 6 | Check types and imports |

## Done means

- `uv run pytest -q` passes. The user runs it too.
- `git diff --stat` shows only files allowed by `AGENTS.md`.
- The final report lists every criterion as covered or not covered.

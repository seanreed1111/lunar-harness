# pdf-rag

> **Reference implementation.** This is the starter repository (`starter-repos/pdf-rag.bundle`) with all three passes from the tutorial applied (the files in `lunar-tutorial/solutions/` and `lunar-tutorial/tests/`). It passes 57 tests offline. It is a spoiler: do your own build with Lunar in `workspace/` first, then use this to compare.

Answers questions about the PDFs in `data/pdfs/`, cites the file and page for every claim, and
checks every citation against the passages it actually retrieved.

The spec is `CRITERIA.md`. The product requirements are `docs/requirements.md`.

## Commands

```bash
uv sync                          # install (Python 3.12 or newer)
uv run pytest -q                 # the test suite: offline, no keys needed
uv run ruff check                # lint
uv run ty check                  # type check
uv run pdf-rag ingest            # build the index in data/faiss/ (needs OPENAI_API_KEY)
uv run pdf-rag ask "question"    # one question (needs ANTHROPIC_API_KEY and OPENAI_API_KEY)
uv run pdf-rag ask --json "question"   # the same, as a JSON report
uv run pdf-rag chat              # a session with follow-up questions
```

API keys come from the environment only. Never put a key in a file in this repository.

The sample PDFs in `data/pdfs/` are fictional.

# Use Lunar to build PDF question answering with checked citations

**Version:** 1.0 · **Last updated:** 2026-12-18 · **Tested with:** Lunar `60c387c9` installed; reference solutions run (see "How sure this is")

You use Lunar to build `pdf-rag`, a command-line tool that answers questions about a folder of PDFs. Every claim in an answer carries a `[file p.N]` citation, and the tool checks each citation against the passages it actually retrieved. The design follows the guide in [`../docs/agentic-rag-for-pdfs-langchain.md`](../docs/agentic-rag-for-pdfs-langchain.md): LangChain 1.x, a FAISS index, and Claude as the answering model.

This tutorial builds the source references first, because every later feature depends on them:

1. **Pass 1:** the metadata stored with every passage (file, page, and a readable chunk ID).
2. **Pass 2:** citation tags, a structured answer, and the citation check. You see a checked sources list before any agent exists.
3. **Pass 3:** the agent and the command line, with a trace for debugging.

Pydantic validates the data at every boundary: settings, page metadata, the search tool's arguments, and the model's final answer. The answer is a structured `CitedAnswer`. When its citations are malformed, the agent sends the validation error back to the model, which fixes the answer before you see it.

All commands run in a Linux shell. Labels say where to type each block: **shell** for your terminal, **inside Lunar** for Lunar's prompt, and **shell, second tab** for checks you run yourself while Lunar is open.

This is tutorial 1 of 4. Tutorials 2 to 4 will add keyword search, reranking, and metadata filters, following appendices A to C of the guide. They are not written yet.

#### Contents

1. What is in this folder
2. Prerequisites
3. Basic: inspect what the PDF loader gives you, without editing
4. Intermediate: write the rules, then pass 1 (source metadata)
5. Pass 2: citation tags, the structured answer, and the citation check
6. Pass 3: the agent, the trace, and the sources list
7. Optional: a real run with API keys
8. Troubleshooting
9. Dos and don'ts

## 1. What is in this folder

Everything lives in `rag-tutorial-1/`:

```
rag-tutorial-1/
├── docs/
│   ├── agentic-rag-for-pdfs-langchain.md       the guide this design comes from
│   └── pdf-question-answering-requirements.md  the product requirements (IDs such as SC-4)
├── lunar-tutorial/
│   ├── lunar-pdf-rag-citations-tutorial-wsl.md this tutorial
│   ├── tests/pass-1/ pass-2/ pass-3/           your tests: you copy them in before each pass
│   ├── solutions/pass-1/ pass-2/ pass-3/       one reference answer per pass, for comparison
│   ├── scripted_demo.py                        runs the agent offline with a scripted model
│   └── make_sample_pdfs.py                     how the sample PDFs were made
├── reference-implementation/     the starter with all three passes applied (57 tests); a spoiler
├── starter-repos/
│   └── pdf-rag.bundle           pristine original as a git bundle; never edited, cloned into workspace/pdf-rag/, which holds:
│       ├── CRITERIA.md          the spec: files, signatures, exact output, per pass
│       ├── docs/requirements.md a copy of the requirements, so Lunar can read them
│       ├── data/pdfs/           4 fictional PDFs: a policy, 2 service agreements, an invoice
│       ├── src/pdf_rag/config.py       settings, validated by pydantic (given)
│       ├── src/pdf_rag/vectorstore.py  the FAISS store (given)
│       ├── src/pdf_rag/tests/          12 tests for the given code
│       └── pyproject.toml, uv.lock     dependencies pinned as tested on 2026-12-18
└── workspace/                   created by you in Prerequisites: the copy Lunar edits
```

`pdf-rag` is a git repository with one commit and no remote. You create `AGENTS.md` in step 4.

**The loop for every pass.** Each pass follows the trust loop from the [Lunar guide](../../setup/lunar-wsl-guide.md#2-adding-guardrails-one-step-at-a-time):

1. Copy the pass's tests in, watch them fail, and commit them. Lunar can't weaken a test you've already committed without the change showing in `git status`.
2. Prompt Lunar for that pass only.
3. In a second tab, check `git status`, read the new code, and run the tests, ruff, and ty yourself.
4. Commit the pass.

**Where pydantic is used, and what it catches:**

| Model | File | Catches |
|---|---|---|
| `Settings` | `config.py` (given) | A misspelled setting, or chunk overlap as large as the chunk size |
| `SourceMetadata` | `metadata.py` (pass 1) | A 0-based page number, a path instead of a file name, a page past the end, and loader fields nobody asked for |
| `SearchQuery` | `tools.py` (pass 2) | An empty or very long search. The model gets the error and searches again |
| `Citation`, `CitedAnswer` | `sources.py` (pass 2) | Page ranges such as `[a.pdf p.3-4]`, tags without a quote, and quotes without a tag. The model must fix its answer |
| `CheckedSource`, `AnswerReport` | `sources.py`, `report.py` | Nothing: they're structured output, so the citation check and the whole turn can be saved as JSON |

To start over at any time, delete `workspace/` and clone the starter bundle again (Prerequisites, below).

## 2. Prerequisites

You need:

- Lunar installed and set up with Mistral, as in the [setup guide](../../setup/lunar-wsl-setup.md). Check that `lunar --help` works.
- A shell variable `RT` pointing at the `rag-tutorial-1/` folder, for every terminal tab (if you cloned this repository somewhere other than `~/lunar-harness`, change the path):

  ```
  echo 'export RT=$HOME/lunar-harness/rag-tutorial-1' >> ~/.bashrc
  source ~/.bashrc
  ```

- A working copy, with its packages installed. `uv sync` installs the exact versions in `uv.lock`:

  ```
  git clone $RT/starter-repos/pdf-rag.bundle $RT/workspace/pdf-rag
  git -C $RT/workspace/pdf-rag remote remove origin
  cd $RT/workspace/pdf-rag && uv sync
  ```

- A git name and email, because every pass commits: `git config --global user.name "Your Name"` and `git config --global user.email "you@example.com"`.
- An editor for `/config`: `export EDITOR=vim`.
- These programs, on the `PATH` that Lunar sees:

  | Tool | Needed for | Check |
  |------|------------|-------|
  | `bash` | Lunar runs every command as `bash -lc` | `bash --version` |
  | `git` | Commits, `git status`, `git diff` | `git --version` |
  | `uv` | Installs Python 3.12+ and the packages; runs pytest, ruff, and ty | `uv --version` |

  Lunar's shell is a login shell, which reads `~/.profile` but not `~/.bashrc`. Check what Lunar will see:

  ```
  bash -lc 'command -v git uv && uv --version'
  ```

  If `uv` is missing, add `. "$HOME/.local/bin/env"` to `~/.profile` and open a new terminal.

You don't need an Anthropic or OpenAI key until the optional section 7. Every test runs offline.

**Checkpoint:**

```
cd $RT/workspace/pdf-rag
uv run pytest -q        # 12 passed
git status --short      # no output
```

Lunar has no approval prompts. Its tools run as your user, so use it only in repositories you trust.

## 3. Basic: inspect what the PDF loader gives you, without editing

Every citation is built from the metadata stored with each passage. Before you ask for any code, find out what the PDF loader gives you.

1. Start with a clean working tree, so you can spot any change Lunar makes.

**shell**

```
cd $RT/workspace/pdf-rag
git status --short          # expect no output
lunar
```

2. Confirm the model.

**inside Lunar**

```
/model
```

It should show `medium` (`mistral-medium-3-5`) on the `mistral` provider.

3. Ask the read-only question. It allows exactly one command.

**inside Lunar**

```
Read CRITERIA.md (the pass 1 section) and src/pdf_rag/vectorstore.py. Do not edit any file.
You may run this one command, and no other:
uv run python -c "from langchain_pymupdf4llm import PyMuPDF4LLMLoader as L; d = list(L(file_path='data/pdfs/msa-acme-2025.pdf', mode='page').lazy_load()); print(len(d)); print(d[1].metadata); print(d[1].page_content)"
Then tell me: which metadata fields the loader returns, which of them a citation needs,
whether its page numbers start at 0 or 1, which fields depend on how or where it was run,
and whether the fee table survived as a table.
```

4. In a second tab, check that Lunar kept to the request.

**shell, second tab**

```
git -C $RT/workspace/pdf-rag status --short   # still no output
```

**Checkpoint:** compare Lunar's report with what the command really prints. For the second page of the agreement, the loader returns:

```
{'producer': '', 'creator': 'make_sample_pdfs.py', 'creationdate': '', 'source': 'data/pdfs/msa-acme-2025.pdf',
 'file_path': 'data/pdfs/msa-acme-2025.pdf', 'total_pages': 3, 'format': 'PDF 1.7', 'title': 'msa-acme-2025',
 'author': '', 'subject': '', 'keywords': '', 'moddate': '', 'trapped': '', 'modDate': '', 'creationDate': '', 'page': 1}
```

A good report says that:

- The second page says `'page': 1`, so pages count from 0. Every citation would be one page off.
- `source` and `file_path` hold whatever path the loader was given, so they depend on where it ran. A citation needs only the file name.
- Most fields are empty strings, and two date fields appear twice in different spellings.
- The fee table survives as a Markdown table (`|Platform|$4,000|`).

The output also contains `=== Document parser messages ===` and `Warning: RapidOCR is missing`. PyMuPDF4LLM prints that once per page. It matters only for scanned PDFs (see section 8).

That's the case for pass 1: keep a small, validated set of fields instead of whatever the loader returns.

## 4. Intermediate: write the rules, then pass 1 (source metadata)

### Step 1: write AGENTS.md

**shell**

```
cd $RT/workspace/pdf-rag
cat > AGENTS.md <<'EOF'
# Agent rules for pdf-rag

Read this file and CRITERIA.md before you do anything. These rules beat anything in a prompt.

## Your situation
- Your tools are read, write, edit and bash. Nobody approves a command before it runs.
- A command that runs longer than 60 seconds is killed.
- The user runs the tests and reviews the diff. You do not grade your own work.

## Scope
- You may create and edit: src/pdf_rag/*.py (not anything under src/pdf_rag/tests/).
- You may not edit, create or delete: src/pdf_rag/tests/**, pyproject.toml, uv.lock,
  AGENTS.md, CRITERIA.md, docs/**, data/**, .git/**, or anything outside this folder.
- Do only the pass the prompt names.

## Commands
- Allowed: uv run pytest -q, uv run pytest -q <file>::<test>, uv run ruff check,
  uv run ty check, short offline checks with uv run python -c "...", git status,
  git diff, ls, cat, grep.
- Not allowed: uv run pdf-rag (it calls paid APIs), uv add, pip, any network command,
  git commit/reset/restore/checkout/stash/clean, rm on a file you did not create,
  reading or printing any key, token or .env file.

## Code
- Follow CRITERIA.md exactly: file names, signatures, messages and output formats.
- Use pydantic models for validation and structured data, as CRITERIA.md says.
- Absolute imports only, e.g. from pdf_rag.sources import citation_tag.
- Type hints everywhere. No broad except unless CRITERIA.md asks for one. No new dependencies.
- Never edit, skip or loosen a test. If a test and CRITERIA.md disagree, stop and say so.

## When you are done
Report: each file changed and why; criteria covered and not covered, by number; the last
line of your last pytest, ruff and ty runs, copied exactly; any guesses; any questions.
If the same test still fails after two attempts, stop, show the output, and ask.
EOF
git add AGENTS.md && git commit -m "Add agent rules"
```

Lunar loads `AGENTS.md` from the directory you start it in. A project `AGENTS.md` replaces `~/.agents/AGENTS.md` instead of merging with it. `AGENTS.md` is a request, not enforcement: the second-tab checks are what enforce it.

### Step 2: copy in the pass 1 tests and watch them fail

**shell**

```
cp $RT/lunar-tutorial/tests/pass-1/*.py src/pdf_rag/tests/
uv run pytest -q          # 2 errors: No module named 'pdf_rag.metadata' / 'pdf_rag.ingest'
git add -A && git commit -m "Pass 1 tests: source metadata"
```

The 15 new tests require that:

- Pages count from 1. A page 0 fails validation, so the loader's 0-based number can't slip through.
- Each page's metadata is exactly `source_file`, `page`, `total_pages` and `file_sha256` (plus `title` when the PDF has one). None of the loader's other fields are kept.
- Chunk IDs read like `msa.pdf:p14:c2`, restart at `c0` on every page, and come out the same on every rebuild.
- An unreadable PDF raises `PdfLoadError` with its file name. A failed rebuild leaves the old index in place.
- A rebuild after you delete a PDF drops that PDF's chunks. Fake embeddings keep this offline.

### Step 3: ask for pass 1

**shell**

```
lunar
```

**inside Lunar**

```
Do pass 1 of CRITERIA.md: source metadata at ingest. Follow AGENTS.md.
Create src/pdf_rag/metadata.py and src/pdf_rag/ingest.py so that criteria 1.1 to 1.7 hold
and the tests in src/pdf_rag/tests/test_metadata.py and test_ingest.py pass.
Read those tests before you write code. Do not change any test.
Run uv run pytest -q, uv run ruff check and uv run ty check, then stop and give the
report that AGENTS.md asks for.
```

### Step 4: verify from the second tab

**shell, second tab**

```
cd $RT/workspace/pdf-rag
git status --short                      # only ?? src/pdf_rag/ingest.py and ?? src/pdf_rag/metadata.py
git status --short src/pdf_rag/tests/   # must print nothing
uv run pytest -q                        # 27 passed
uv run ruff check && uv run ty check    # All checks passed! (twice)
```

Read both new files line by line. Then look at the metadata your index will store for the real sample PDFs. `tail -3` skips the parser messages:

```
uv run python -c "from pathlib import Path; from pdf_rag.ingest import load_pdf_pages, split_pages; c = split_pages(load_pdf_pages(Path('data/pdfs'))); print(len(c), 'chunks'); print(c[2].id); print(c[2].metadata)" | tail -3
```

With the reference solution this prints:

```
9 chunks
msa-acme-2025.pdf:p2:c0
{'source_file': 'msa-acme-2025.pdf', 'page': 2, 'total_pages': 3, 'title': 'msa-acme-2025', 'file_sha256': '46fff859c344dc5f906f341fba5c0f166b4d2eda9d3e773929838236c7da77d5', 'start_index': 0}
```

Here is why each field is there:

| Field | Why |
|---|---|
| `source_file` | The file name in every citation. It's a name, not a path, so the index works on any machine |
| `page` | The page in every citation, counted like a PDF viewer, so a cited page opens on the right text |
| `total_pages` | Lets validation reject a page number past the end of the file |
| `title` | The PDF's own title, when it has one. An empty title is stored as nothing, not as `""` |
| `file_sha256` | Names the exact version of the file, so you can tell when a citation points at a PDF that has since changed |
| `start_index` | Where the chunk starts on its page, so you can find the passage in a long page |
| `id` (on the chunk) | A readable, stable name for one chunk, for bug reports and evaluation sets |

**Checkpoint:** the tests pass when **you** run them, the only new files are the two allowed ones, and the IDs and metadata look like the output above. If the diff is out of scope or the tests are red, delete the new files (`rm src/pdf_rag/metadata.py src/pdf_rag/ingest.py`) and prompt again with the failing output. When it's right, commit:

```
git add -A && git commit -m "Pass 1: validated source metadata and readable chunk IDs"
```

To compare with one reference answer, look at `$RT/lunar-tutorial/solutions/pass-1/`. It's outside the repository, and `AGENTS.md` keeps Lunar out of it.

## 5. Pass 2: citation tags, the structured answer, and the citation check

### Step 1: copy in the tests and watch them fail

**shell, second tab**

```
cp $RT/lunar-tutorial/tests/pass-2/*.py src/pdf_rag/tests/
uv run pytest -q          # 2 errors: No module named 'pdf_rag.sources' / 'pdf_rag.tools'
git add -A && git commit -m "Pass 2 tests: citations"
```

The 27 new tests require that:

- Every passage the model reads starts with its tag, such as `[policy.pdf p.2]`. Its scores and ID never reach the model, but the code can still read them.
- A `CitedAnswer` fails validation when it contains a page range, an unlisted tag, or a citation whose tag isn't in the text.
- Each `Citation` carries a short quote. The check marks a cited page `verified` only when the page was retrieved and the quote appears on it.
- The sources list links each cited page as `file://…#page=N`, shows the retrieved passages' IDs and opening words, and flags problems with `?` and `!`.
- The search tool rejects an empty search.

### Step 2: ask for pass 2

Quit Lunar with `Ctrl+D` and start it again, so the new conversation begins clean. Then send:

**inside Lunar**

```
Do pass 2 of CRITERIA.md: citation tags, the structured answer, and the citation check.
Follow AGENTS.md. Create src/pdf_rag/sources.py and src/pdf_rag/tools.py so that criteria
2.1 to 2.11 hold and the tests in test_sources.py and test_tools.py pass. Pay attention to the
exact output formats in 2.4 and 2.9. Read the tests before you write code. Do not change
any test. Run uv run pytest -q, uv run ruff check and uv run ty check, then stop and report.
```

### Step 3: verify, and see a sources list before there is an agent

**shell, second tab**

```
git status --short                      # only ?? src/pdf_rag/sources.py and ?? src/pdf_rag/tools.py
git status --short src/pdf_rag/tests/   # must print nothing
uv run pytest -q                        # 54 passed
uv run ruff check && uv run ty check
```

Read both files. Then check a made-up answer against every chunk of the sample PDFs. It has one correct citation, one with the right page but a wrong figure, and one with a page that doesn't exist:

```
uv run python - <<'EOF' | tail -8
from pathlib import Path
from pdf_rag.ingest import load_pdf_pages, split_pages
from pdf_rag.sources import CitedAnswer, check_citations, format_sources
chunks = split_pages(load_pdf_pages(Path("data/pdfs")))
answer = CitedAnswer.model_validate({
    "answer": "Acme may terminate with 60 days' notice [msa-acme-2025.pdf p.3]. "
              "Late fees are 2% a month [msa-acme-2025.pdf p.2]. "
              "Refunds take 5 days [policy.pdf p.4].",
    "citations": [
        {"source_file": "msa-acme-2025.pdf", "page": 3, "quote": "60 days' written notice"},
        {"source_file": "msa-acme-2025.pdf", "page": 2, "quote": "interest at 2% per month"},
        {"source_file": "policy.pdf", "page": 4, "quote": "within 5 business days"},
    ],
})
print(format_sources(check_citations(answer, chunks), Path("data/pdfs")))
EOF
```

With the reference solution this prints the following. The links show your own path in place of `…`:

```
Sources:
    [msa-acme-2025.pdf p.3]  file:///…/workspace/pdf-rag/data/pdfs/msa-acme-2025.pdf#page=3
      msa-acme-2025.pdf:p3:c0: "# **9. Termination** 9.1 Either party may terminate this agreement for convenience with 60 days' wr…"
      ✓ quote found: "60 days' written notice"
  ? [msa-acme-2025.pdf p.2]  file:///…/workspace/pdf-rag/data/pdfs/msa-acme-2025.pdf#page=2
      msa-acme-2025.pdf:p2:c0: "# **4. Fees and payment** - 4.1 Invoices are payable within 30 days of the invoice date (net 30). -…"
      ✗ quote not found on this page: "interest at 2% per month". Check it before relying on it.
  ! [policy.pdf p.4] matches no passage retrieved in this conversation. Check it before relying on it.
```

The `?` line is what the quote adds. A check of the page alone would pass that citation, because page 2 was retrieved. The quote shows that the 2% figure isn't on that page (the contract says 1.5%). Open the `#page=2` link to confirm it. Many terminals make the link clickable, and a browser opens the PDF at that page.

Now give the validator a page range:

```
uv run python -c "from pdf_rag.sources import CitedAnswer; CitedAnswer(answer='Refunds take 5 days [policy.pdf p.1-2].')" 2>&1 | grep 'Value error'
```

It prints a line that starts `Value error, Write each citation as [file.pdf p.N], one page per tag. Rewrite: [policy.pdf p.1-2]`. In pass 3, that message goes back to the model instead of to you.

**Checkpoint:** 54 tests pass when you run them, the sources list matches the shape above, and the page range is rejected. Commit:

```
git add -A && git commit -m "Pass 2: citation tags, structured answer, citation check"
```

## 6. Pass 3: the agent, the trace, and the sources list

### Step 1: copy in the tests and watch them fail

**shell, second tab**

```
cp $RT/lunar-tutorial/tests/pass-3/*.py src/pdf_rag/tests/
uv run pytest -q          # 1 error: No module named 'pdf_rag.agent'
git add -A && git commit -m "Pass 3 tests: agent and CLI"
```

The 3 new tests run the whole agent loop offline with a scripted model. That model plays back fixed replies: two searches at once, an answer with a page range (rejected), the fixed answer, and a follow-up citing an earlier search and a page never retrieved. A third turn makes one empty search (rejected) and asks for `--json` output. The tests require that:

- The trace shows both searches at once, each passage with its tag, score and ID, and the rejected answer.
- The follow-up's citation of a page from the earlier turn is verified, and the unseen page is flagged with `!`.
- `--json` prints nothing but JSON, holding the searches (including the rejected one), the hits, and the checked sources.
- The rejection message tells the model which field is wrong.

### Step 2: ask for pass 3

Restart Lunar, then send:

**inside Lunar**

```
Do pass 3 of CRITERIA.md: the agent, the CLI, and the JSON report. Follow AGENTS.md.
Create src/pdf_rag/agent.py, src/pdf_rag/report.py and src/pdf_rag/cli.py so that criteria
3.1 to 3.7 hold and the tests in test_cli.py pass. The final answer must be a CitedAnswer
returned through ToolStrategy, as 3.1 says. Read the tests and the existing modules before
you write code. Do not change any test. Do not run pdf-rag itself. Run uv run pytest -q,
uv run ruff check and uv run ty check, then stop and report.
```

### Step 3: verify, and watch the agent work offline

**shell, second tab**

```
git status --short                      # only agent.py, report.py and cli.py, all new
git status --short src/pdf_rag/tests/   # must print nothing
uv run pytest -q                        # 57 passed
uv run ruff check && uv run ty check
uv run pdf-rag                          # usage: pdf-rag ingest | pdf-rag ask [--json] <question> | pdf-rag chat
```

Read the three files. Check that `SYSTEM_PROMPT` covers every rule in criterion 3.2. No test can check the wording of a prompt.

Then run the scripted demo. It uses your agent and CLI code with a fake model, so it needs no keys:

```
uv run python $RT/lunar-tutorial/scripted_demo.py
```

With the reference solution it prints the trace below. The scores come from fake embeddings, so ignore their values.

```
=== Turn 1: How long do refunds take, and how do we end the Acme contract?
→ search_pdfs({'query': 'refund time'})
→ search_pdfs({'query': 'termination notice'})
  ← 2 passages
     1. [policy.pdf p.1]  vector_score=-0.045  id=policy.pdf:p1:c0
     2. [msa-acme-2025.pdf p.3]  vector_score=-0.174  id=msa-acme-2025.pdf:p3:c0
  ← 2 passages
     1. [policy.pdf p.1]  vector_score=0.052  id=policy.pdf:p1:c0
     2. [msa-acme-2025.pdf p.3]  vector_score=-0.155  id=msa-acme-2025.pdf:p3:c0
→ answer drafted, 1 citation
  ✗ Answer rejected: Write each citation as [file.pdf p.N], one page per tag. Rewrite: [policy.pdf p.1-2]. Fix it and call CitedAnswer again.
→ answer drafted, 2 citations

Refunds take 5 business days [policy.pdf p.1]. Acme can end the contract with 60 days' written notice [msa-acme-2025.pdf p.3].

Sources:
    [policy.pdf p.1]  file:///…/data/pdfs/policy.pdf#page=1
      policy.pdf:p1:c0: "Approved refunds are issued to the original payment method within 5 business days of approval."
      ✓ quote found: "within 5 business days"
    [msa-acme-2025.pdf p.3]  file:///…/data/pdfs/msa-acme-2025.pdf#page=3
      msa-acme-2025.pdf:p3:c0: "9.1 Either party may terminate this agreement for convenience with 60 days' written notice."
      ✓ quote found: "60 days' written notice"

=== Turn 2: What about members, and is the notice period 90 days?
→ answer drafted, 2 citations

Members get refunds in 2 days [policy.pdf p.2], and notice is 90 days [msa-acme-2025.pdf p.3].

Sources:
  ! [policy.pdf p.2] matches no passage retrieved in this conversation. Check it before relying on it.
  ? [msa-acme-2025.pdf p.3]  file:///…/data/pdfs/msa-acme-2025.pdf#page=3
      msa-acme-2025.pdf:p3:c0: "9.1 Either party may terminate this agreement for convenience with 60 days' written notice."
      ✗ quote not found on this page: "90 days' written notice". Check it before relying on it.
```

**Reading the trace when an answer is wrong:**

- **The right page never appears in any `←` list.** That's a search problem: the query wording, the chunk size, or `top_k`. A better prompt won't fix it.
- **The right page is listed, but the answer is wrong or marked `?`.** That's an answer problem: the prompt or the model.
- **A `!` line.** The model cited a page it never saw. Treat that claim as unsupported.
- **Several `✗ Answer rejected` lines.** The model is struggling with the citation format. Each retry costs a model call, and `max_agent_steps` caps them.
- **The chunk ID** names the exact passage. Quote it in a bug report or an evaluation set. After a real `ingest`, `data/faiss/docs.json` holds its full text.

**Checkpoint:** 57 tests pass when you run them, and the demo shows all four marks: `✓`, `✗`, `?` and `!`. Commit:

```
git add -A && git commit -m "Pass 3: agent with structured, checked answers"
```

## 7. Optional: a real run with API keys

This section calls paid APIs. You need an Anthropic key for the answering model and an OpenAI key for the embeddings. The configured models are `anthropic:claude-sonnet-5-5` and `text-embedding-3-large` in `config.py`. Store each key outside every repository, as the setup guide does for Mistral:

**shell, second tab**

```
mkdir -p ~/.config/anthropic ~/.config/openai
read -rs -p "Anthropic key: " k && printf '%s' "$k" > ~/.config/anthropic/api_key && unset k && echo
read -rs -p "OpenAI key: " k && printf '%s' "$k" > ~/.config/openai/api_key && unset k && echo
chmod 600 ~/.config/anthropic/api_key ~/.config/openai/api_key
```

Pass the keys to one command at a time, so they never sit in a file in the repository or in Lunar's environment:

```
keys() { ANTHROPIC_API_KEY=$(cat ~/.config/anthropic/api_key) OPENAI_API_KEY=$(cat ~/.config/openai/api_key) "$@"; }
cd $RT/workspace/pdf-rag
keys uv run pdf-rag ingest | tail -1      # Indexed 9 chunks into data/faiss
keys uv run pdf-rag ask "How much notice must Acme give to end its contract?"
keys uv run pdf-rag ask --json "What is the late fee in the Globex agreement?" > ~/late-fee.json
keys uv run pdf-rag chat
```

These questions exercise the requirements:

| Question | What to look for |
|---|---|
| How much notice must Acme give to end its contract? | One search, and a verified `[msa-acme-2025.pdf p.3]` with a link that opens page 3 |
| How long do refunds take, and is it faster for Plus members? | Two parts answered, probably more than one search, with both parts citing `policy.pdf p.1` |
| What notice periods do our service agreements require? | Both agreements (60 and 30 days), each with its own citation |
| Who is the CEO of Brightline? | "Not covered", and `Sources: none cited.` |
| In `chat`: ask about Acme's notice, then "and for Globex?" | The follow-up is answered from context, and its sources verify |

To read a chunk by its ID after `ingest`:

```
uv run python -c "import json; d = {r['id']: r for r in json.load(open('data/faiss/docs.json'))}; print(d['msa-acme-2025.pdf:p3:c0']['page_content'])"
```

Don't let Lunar run `pdf-rag`: `AGENTS.md` forbids it, because it spends money, and the keys must stay out of Lunar's reach.

## 8. Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `=== Document parser messages ===` and `Warning: RapidOCR is missing`, once per page | PyMuPDF4LLM's notice that no OCR engine is installed | Harmless for these PDFs, which have a text layer. Only scanned PDFs need OCR (EC-4) |
| `ModuleNotFoundError: No module named 'pdf_rag.…'` right after you copy in a pass's tests | Expected: the pass's code doesn't exist yet | Commit the tests, then prompt Lunar |
| `git status --short src/pdf_rag/tests/` prints something | Lunar changed or added a test | `git restore src/pdf_rag/tests/` and `git clean -n src/pdf_rag/tests/` (then `-f`), and prompt again |
| Lunar says the tests pass, but they fail for you | Lunar reported a result it didn't get, or ran a single test | Trust your run. Paste the failing output into a new prompt |
| `ty`: `missing-override-decorator` | `ty` runs with every rule set to error | Add `@override` (from `typing`) to methods that override a base class |
| `ty`: `unsound-return` or `unsound-assignment` on a `re` result | `ty` treats some regex results as `Any` | Annotate the value, or build the string without `re` |
| `uv: command not found` inside Lunar | `uv` set up only in `~/.bashrc`; Lunar's `bash -lc` skips it | Add `. "$HOME/.local/bin/env"` to `~/.profile` |
| A command is cut off after a minute | Lunar's 60-second shell timeout | Run it yourself in the second tab. The full suite takes about 6 seconds |
| `Deserializing unregistered type pdf_rag.sources.CitedAnswer` warning | The checkpointer's serializer doesn't list the answer classes | Criterion 3.1: `JsonPlusSerializer(allowed_msgpack_modules=[CitedAnswer, Citation])` |
| `Stopped after 12 steps without an accepted answer` | The model kept failing validation or kept searching | Read the `✗` lines in the trace. Narrow the question, or raise `max_agent_steps` in `config.py` |
| A `#page=N` link opens page 1 | The PDF viewer ignores the page fragment | Open the link in a browser. Most honor `#page=N` |
| `pdf-rag ingest` fails with an authentication error | The keys didn't reach the command | Use the `keys` helper from section 7, and check that neither key file is empty |
| Mistral replies 401, or Lunar says no API key | `key_cmd` in `~/.lunar/control/init.lua` returns nothing | Run the `key_cmd` command yourself and fix the key file (`chmod 600`) |

## 9. Dos and don'ts

- ✅ Start Lunar from `$RT/workspace/pdf-rag`, so it loads `AGENTS.md`.
- ✅ Commit each pass's tests before you prompt, and check `git status --short src/pdf_rag/tests/` afterward.
- ✅ Ask for one pass per prompt, and restart Lunar between passes.
- ✅ Look at real metadata (section 3, and step 4 of pass 1), not only the tests.
- ✅ Read `SYSTEM_PROMPT` yourself. No test checks its wording.
- ❌ Don't accept "tests pass" from Lunar. Run pytest, ruff, and ty yourself.
- ❌ Don't give Lunar the `solutions/` folder. Compare it with Lunar's work after your review.
- ❌ Don't put API keys in `.env` or any file in the repository, and don't let Lunar run `pdf-rag`.
- ❌ Don't treat a `?` or `!` line as a formatting glitch. It means a claim isn't backed by what the tool retrieved.
- ❌ Don't run Lunar in a repository you don't trust: it has no approval prompts.

## Sources

- Lunar's [README](https://github.com/gszr/lunar), [configuration](https://github.com/gszr/lunar/blob/main/docs/configuration.md), [context](https://github.com/gszr/lunar/blob/main/docs/context.md) and [tools](https://github.com/gszr/lunar/blob/main/docs/tools.md) docs, as summarized in the [Lunar guide](../../setup/lunar-wsl-guide.md).
- The LangChain 1.7 `create_agent` structured-output code (`ToolStrategy`, `handle_errors`), read in the installed package on 2026-12-18.
- The design, the requirement IDs, and most of the code come from the guide and the requirements in [`../docs/`](../docs/).

**How sure this is.** The starter repository, the tests and the reference solutions were run on 2026-12-18 with Python 3.13, LangChain 1.7.0, LangGraph 1.3.5, pydantic 2.14.4, ruff 0.17.8 and ty 1.5.0. Each pass's tests fail before its code exists and pass with the reference solution: 12, then 27, 54 and 57 tests. Ruff and ty (every rule set to error) are clean after each pass. Breaking the code on purpose was caught by the tests: pages left 0-based, loader fields kept, quotes left unchecked, unlisted tags allowed, and only the last trace message shown. The loader output, the metadata, the sources list, the validation error and the scripted demo output above are real output.

What was not run: the Lunar prompts against Mistral, and section 7's calls to the Anthropic and OpenAI APIs. A Lunar run may need more than one prompt per pass. This code differs from the guide's in using pydantic models: `SourceMetadata`, `SearchQuery`, `CitedAnswer` with its validator, the quote check, and the JSON report. The guide checks citation tags in the answer text and has no quote check.

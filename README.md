# Lunar harness tutorials

Hands-on tutorials for building and fixing code with the Lunar coding agent on WSL. Each folder stands on its own: open its tutorial file and follow the Prerequisites section.

## Get started

1. Clone the repository. The tutorials assume `~/lunar-harness`; if you clone it elsewhere, change that path where a tutorial sets its shell variable.

   ```
   git clone https://github.com/seanreed1111/lunar-harness.git ~/lunar-harness
   ```

2. Install and configure Lunar with the [setup guide](setup/lunar-wsl-setup.md), then read the [Lunar guide](setup/lunar-wsl-guide.md).

## Setup and shared guides

| File | Contents |
|---|---|
| [`setup/lunar-wsl-setup.md`](setup/lunar-wsl-setup.md) | Install Lunar on WSL with Docker, Rust, uv and a Mistral key |
| [`setup/lunar-wsl-guide.md`](setup/lunar-wsl-guide.md) | How to run Lunar and add guardrails one step at a time |
| [`setup/AGENTS.sample.md`](setup/AGENTS.sample.md) | A sample `AGENTS.md` to adapt for your own repository |
| [`setup/CRITERIA.sample.md`](setup/CRITERIA.sample.md) | A sample `CRITERIA.md` acceptance-criteria file |

## Tutorials

| Folder | Tutorial | What you build |
|---|---|---|
| [`price-bug/`](price-bug/) | [Use Lunar to fix a checkout-price bug](price-bug/price-bug-tutorial/lunar-checkout-price-bug-tutorial-wsl-v3.md) | Find and fix a tax-rounding mismatch between a Python API and a JavaScript front end |
| [`rag-tutorial-1/`](rag-tutorial-1/) | [Use Lunar to build PDF question answering with checked citations](rag-tutorial-1/lunar-tutorial/lunar-pdf-rag-citations-tutorial-wsl.md) | Agentic RAG over PDFs with pydantic-validated page citations |
| [`rag-over-excel/`](rag-over-excel/) | [Use Lunar to build question answering over Excel](rag-over-excel/lunar-excel-qa-tutorial-wsl.md) | RAG over workbooks, with a sheet-and-cell citation for every answer |
| [`running-example-demo/`](running-example-demo/) | [Use Lunar to build the controlled exposure harness](running-example-demo/lunar-exposure-harness-tutorial-wsl.md) | The controlled exposure harness, step by step |

## Demo projects

| Folder | Contents |
|---|---|
| [`lunar-noob-demo/`](lunar-noob-demo/) | A first look at Lunar: notes on how it works and the data it keeps |
| [`lunar-retrieval-demo-claude/`](lunar-retrieval-demo-claude/) | Retrieval demo project skeleton (Claude variant) |
| [`lunar-retrieval-demo-mistral/`](lunar-retrieval-demo-mistral/) | Retrieval demo project with search code and tests (Mistral variant) |
| [`deprecated/`](deprecated/) | Old PDF versions of the price-bug tutorial, kept for reference |

## Starter repositories

Some tutorials start from a small git repository in their `starter-repos/` folder, stored as a git bundle (`*.bundle`) so its commits are kept intact. The tutorial's Prerequisites section clones it into `workspace/`, which is yours to edit and is not tracked here:

```
git clone price-bug/starter-repos/shop-api.bundle price-bug/workspace/shop-api
```

Delete `workspace/` and clone again to start over.

## Requirements

- WSL (Ubuntu) with git, Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Lunar installed and on your `PATH`
- Node.js for the `price-bug` JavaScript repository

Each tutorial lists exactly what it needs.

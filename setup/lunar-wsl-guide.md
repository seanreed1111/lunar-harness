# Lunar AI coding agent: a deep dive with WSL

**Setup**

Dec 18, 2026 · sean

Installing and configuring everything (WSL, Docker, Rust, Lunar, Mistral) is in the companion doc: [Lunar WSL setup](lunar-wsl-setup.md).

## What Lunar is, and how sure this guide is

This guide runs Lunar (gszr/lunar), an open-source terminal coding harness, entirely inside WSL on Windows 11. The agent, Python, git, and Docker Engine all live in one Ubuntu distro, and nothing Docker-related is installed on the Windows side. The case-study brief names the exact setup, so the brief wins wherever it differs from this guide.

Lunar is a Rust program run in a terminal. A Rust host owns the screen, the connection to the model, and four tools:

- `read`
- `write`
- `edit`
- `bash`

A Lua file tells it which models and providers to use.

Lunar has no plan mode, no sub-agents, and no approval prompts, so model shell commands run without asking you first. It is MIT licensed, written by Guilherme Salazar, and is an early, small project: version `0.1.0` in `Cargo.toml`, no tagged releases, and 21 GitHub stars.

Everything that makes the output trustworthy—scope, review, tests, and a record of decisions—is your responsibility.

| Fact | Status | Where from |
|---|---|---|
| Runs on macOS and Linux; called early software | Confirmed | README |
| Windows support | Not mentioned. Config commands run through `sh -c`, so run Lunar in WSL | Inferred |
| Install with `cargo install --git https://github.com/gszr/lunar` (or Homebrew on macOS) | Confirmed | README |
| Four tools run in parallel, no approval prompts; shell commands time out after 60 seconds; after 100 rounds you type `continue` | Confirmed | Tools doc |
| Config at `~/.lunar/control/init.lua`; project override at `.lunar/init.lua`; `LUNAR_HOME` moves the root | Confirmed | Configuration doc |
| `init.lua` returns a table with `models`, `providers`, and `defaults`; providers take `key_name` or `key_cmd`, and `base_url` or `base_url_cmd` | Confirmed | Configuration doc |
| Loads `AGENTS.md` from the current folder (else `~/.agents/AGENTS.md`), `CONTEXT.md` in full, and skill summaries from `.agents/skills/*/SKILL.md` | Confirmed | Context doc |
| Mistral is not named. Mistral serves an OpenAI-style chat-completions endpoint, so it should work as an `api = "completions"` provider | Inferred; untested | Mistral API format |
| Lua is vendored and HTTP uses `ureq 3`, so no system Lua or OpenSSL should be needed | Inferred | `Cargo.toml` |

If the brief means another product, such as Mistral Vibe, the workflow sections still apply unchanged.

## How to run Lunar (quick start)

Lunar is not a Windows program, a VS Code extension, or a web page. It is a full-screen terminal app that you start by typing `lunar` in an Ubuntu (WSL) terminal. Once the [WSL setup](lunar-wsl-setup.md) is done, this is the whole routine:

1. **Open an Ubuntu terminal.** Use the Ubuntu app, Windows Terminal's Ubuntu tab, or the terminal inside VS Code after `code .` from Ubuntu. A PowerShell prompt will not work. The prompt should look like `seanr@<machine>:~$`.
2. **Go to your project folder** (under `~/code`, not `/mnt/c`):

   ```bash
   cd ~/code/lunar-retrieval-demo
   ```

   Lunar works on the folder you start it in. It reads and writes files there, and it loads `AGENTS.md` from there.
3. **Start it:**

   ```bash
   lunar
   ```

   If you get `command not found`, run `source "$HOME/.cargo/env"` or open a new terminal. Lunar lives in `~/.cargo/bin`.
4. **Type a prompt and press Enter.** The screen is a transcript with a prompt box at the bottom. Type plain English, for example `create hello.py that prints OK and run it with python3`. Watch the transcript as the model reads files, edits them, and runs commands. There is no approval step.
5. **Check the result outside Lunar.** Open a second Ubuntu terminal in the same folder and run `git status` and `git diff`.
6. **Quit with `Ctrl+D`.**

### Keys you need

| Key | What it does |
|---|---|
| Enter | Send the prompt |
| Shift+Enter or Ctrl+J | New line in the prompt box |
| Esc | Stop the model mid-turn, or clear the prompt box |
| Ctrl+D | Quit (works at any time) |
| PageUp / PageDown or mouse wheel | Scroll the transcript |
| Tab, then Enter | Pick from the `/` command list, or from `@` file paths |
| `@` then part of a name | Insert a file path in your prompt (the path only, not the contents) |

### Slash commands

Type `/` at the start of the prompt box to see the list. The ones you will use:

| Command | What it does |
|---|---|
| `/help` | List every command |
| `/model` | Choose the model (this setup has `medium`, `large`, `small`, and `code`) |
| `/config` | Edit `~/.lunar/control/init.lua` in your editor and reload it on exit |
| `/request slim` | Show the exact request the next prompt will send (may include the key; check before pasting) |
| `/context` | Show where your tokens are going |
| `/compact` | Shrink a long conversation so it fits the context window |
| `/new` | Start a fresh conversation in the same folder |
| `/resume` | Search and reopen an earlier conversation |
| `/btw <question>` | Ask a side question while the model is working |
| `/quit` or `/q` | Quit |

Lunar calls each saved conversation a mission. They are stored as files under `~/.lunar`.

### Starting Lunar again later

```bash
lunar -c                  # continue the latest conversation for this folder
lunar -m                  # open the list of past conversations
lunar -m "fix login"      # resume one by its name
lunar --debug             # also log raw model requests to ~/.lunar/recorder/debug.log
```

Plain `lunar` always starts a new conversation.

### If it does not work

| What you see | Likely cause and fix |
|---|---|
| `lunar: command not found` | Run `source "$HOME/.cargo/env"`, or reinstall ([setup, step 4](lunar-wsl-setup.md#step-4-install-lunar-and-record-its-commit)) |
| Lunar exits with a config error before the screen opens | Mistake in `init.lua`. Fix it with `nano ~/.lunar/control/init.lua`, then rerun |
| A 401 or "unauthorized" error in the transcript | The key file is empty or wrong. Redo [setup, step 6](lunar-wsl-setup.md#step-6-store-the-mistral-key-outside-every-repo), then rerun the curl test in [step 9](lunar-wsl-setup.md#step-9-verify-every-layer) |
| A 404 or "model not found" error | The `id` in `init.lua` is wrong. Pick another with `/model`, or check it against `GET /v1/models` |
| Garbled screen or keys not working | Use a modern terminal such as Windows Terminal, not the legacy console window |
| Alt+Shift shortcuts do nothing | Your terminal is capturing them. Use the `/` commands instead |

---

## Contents

Setup lives in its own document: [WSL installation and setup](lunar-wsl-setup.md).

0. [How to run Lunar (quick start)](#how-to-run-lunar-quick-start)
1. [The running example, version 1](#1-the-running-example-version-1)
2. [Adding guardrails one step at a time](#2-adding-guardrails-one-step-at-a-time)
3. [Using it the way the case study asks](#3-using-it-the-way-the-case-study-asks)
4. [Dos and don'ts](#4-dos-and-donts)
5. [Versions and sources](#5-versions-and-sources)

---

## 1. The running example, version 1

### The example

A small keyword retriever: given a query and a list of documents, return the best `k` matches. It is a useful retrieval building block and has enough edge cases—case, punctuation, ties, and empty results—to expose guesses.

Scaffold it in the Linux file system:

```bash
mkdir -p ~/code/lunar-retrieval-demo
cd ~/code/lunar-retrieval-demo
git init
uv init --lib --build-backend hatch --name retrieval .
mkdir -p src/retrieval/tests
touch src/retrieval/tests/__init__.py
printf '\n[tool.pytest.ini_options]\ntestpaths = ["src"]\naddopts = ["--strict-markers"]\n' >> pyproject.toml
uv add --dev pytest
git add -A
git commit -m "Scaffold project"
```

### Version 1: one prompt, no guardrails

Start Lunar in the repository root and enter:

```text
Write src/retrieval/search.py with a function retrieve(query, docs, k=3)
that returns the k docs whose text shares the most words with the query.
```

Lunar sends the prompt and tool definitions to Mistral. The model answers with text or with tool calls. Lunar runs tool calls, sends their output back, and repeats until the model answers with text.

In a second Ubuntu terminal outside Lunar, check the result:

```bash
git status
uv run python -c "from retrieval.search import retrieve; print(retrieve('Rate Caps', [{'id': 2, 'text': 'rate caps and floors'}, {'id': 1, 'text': 'Rate caps!'}], k=1))"
```

Version 1 may run, but the model has filled every gap with a guess:

- Does `Rate` match `rate`?
- Does `caps!` match `caps`?
- Which document wins a tie?
- What does `k=0` return?
- Did it modify any other file?

The next three steps close those gaps.

---

## 2. Adding guardrails one step at a time

The trust loop is built one guardrail at a time:

1. Written criteria and scope.
2. A git review gate.
3. Independent tests the agent cannot modify.

### Step 2: write the criteria and scope down

First, acceptance criteria:

```text
retrieve(query: str, docs: list[dict], k: int = 3) -> list[dict]

1. Tokens: lowercase, split on anything that is not an ASCII letter or digit.
2. Score: number of distinct query tokens found in the doc's text.
3. Docs that score 0 are never returned.
4. Order: score descending, then doc "id" ascending.
5. k <= 0 returns [].
6. Standard library only; type hints on public functions.
```

Second, create `AGENTS.md` at the repository root:

```markdown
# Agent rules for this repo

## Scope
- You may edit: src/retrieval/**, except src/retrieval/tests/**
- You may not edit: src/retrieval/tests/**, pyproject.toml, uv.lock,
  AGENTS.md, .lunar/**, anything outside this repo

## Commands
- Allowed: uv run pytest -q, uv run python -c "..."
- Not allowed: installing packages, docker, git commit/push/reset,
  network calls

## Working style
- Make the smallest change that meets the criteria.
- If a criterion is ambiguous, stop and ask instead of guessing.
- When done, list every file you changed and why.
```

Lunar loads `AGENTS.md` from the folder where it is started.

Prompt the agent with the written criteria:

```text
Implement retrieve() in src/retrieval/search.py so it meets criteria 1-6 below.
Follow AGENTS.md. Do not write or change tests. Stop when done and list the
files you changed.
```

`AGENTS.md` is a request, not enforcement. Lunar has no permission system, and the model can still edit any file or run containers.

### Step 3: make git your approval step

Commit before every run, then review the entire diff after it:

```bash
git add -A
git commit -m "Checkpoint before retrieve() v2"

# ... run the prompt in Lunar ...

git status --short
git diff --stat
git diff
```

To accept:

```bash
git add -A
git commit -m "retrieve(): meet criteria 1-6"
```

To reject tracked changes:

```bash
git restore .
```

Preview untracked files:

```bash
git clean -n
```

Remove confirmed untracked files:

```bash
git clean -fd
```

In the diff, look for:

- Files outside the allowed scope, or changed tests and config.
- New imports or dependencies the criteria did not allow.
- Broad `try`/`except` blocks that hide errors.
- Behavior changes nobody asked for, such as a new default.
- Anything you could not explain line by line in the debrief.

Keep each run to one small slice, such as one or two criteria, so each diff remains readable. Also run `docker ps -a`; a container you did not start is a scope breach.

### Step 4: test independently

Write tests from the criteria and commit them while they still fail.

```python
# src/retrieval/tests/test_search.py
import pytest

from retrieval.search import retrieve


DOCS = [
    {"id": 2, "text": "Rate caps and floors"},
    {"id": 1, "text": "rate caps!"},
    {"id": 3, "text": "Covenant breach notice"},
]


def test_case_and_punctuation_are_ignored():
    assert [d["id"] for d in retrieve("RATE caps", DOCS, k=2)] == [1, 2]


def test_ties_break_by_id_ascending():
    assert [d["id"] for d in retrieve("caps", DOCS, k=3)] == [1, 2]


def test_zero_score_docs_are_excluded():
    assert retrieve("liquidity", DOCS) == []


@pytest.mark.parametrize("k", [0, -1])
def test_non_positive_k_returns_empty(k):
    assert retrieve("caps", DOCS, k=k) == []


def test_higher_score_wins():
    docs = [{"id": 1, "text": "caps"}, {"id": 2, "text": "rate caps"}]
    assert [d["id"] for d in retrieve("rate caps", docs)] == [2, 1]
```

Commit the tests, then run the agent. Afterwards, perform these checks yourself:

```bash
git diff --stat HEAD -- src/retrieval/tests/
uv run pytest -q
```

The first command must print nothing.

Reference implementation:

```python
# src/retrieval/search.py
import re

_TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_TOKEN.findall(text.lower()))


def retrieve(query: str, docs: list[dict], k: int = 3) -> list[dict]:
    if k <= 0:
        return []
    q = _tokens(query)
    scored = [(len(q & _tokens(d["text"])), d) for d in docs]
    hits = [(s, d) for s, d in scored if s > 0]
    hits.sort(key=lambda sd: (-sd[0], sd[1]["id"]))
    return [d for _, d in hits[:k]]
```

Sanity check the tests by deliberately breaking one line, such as removing `if s > 0`. With that filter removed, two of the six tests fail. A test that cannot fail proves nothing.

The tests are committed before the run and checked untouched afterward, so a green pytest run is evidence you produced, not the agent.

---

## 3. Using it the way the case study asks

This section fits the step 4 loop to a four-hour assessment and adds a decision log.

### Before the day

- Finish every check in [setup, step 9](lunar-wsl-setup.md#step-9-verify-every-layer).
- Run the whole loop once on the running example in under 45 minutes.
- Record every tool version and the Lunar commit used, and keep that build.
- If the brief requires a database or service, pull its image the day before:

```bash
docker pull <image>
```

### The four hours

1. **0:00 to 0:15: lock the configuration.** Open the repo in a WSL terminal under `~/code`. Set the model and provider exactly as the brief names them, reload with `/config`, and confirm with `/model` and `/request slim`.

   `/request slim` may include the key. Review it before using any of it in notes.

2. **0:15 to 0:45: write the spec.** Write acceptance criteria and `AGENTS.md`, then write and commit the first tests while they still fail.

3. **0:45 to 3:00: loop in slices.** For each slice: checkpoint, prompt, diff review, pytest, commit. Keep each slice to one or two criteria and make one decision-log entry per real choice.

4. **3:00 to 3:30: harden.** Cover edge cases and error handling, run the full test suite, and inspect `/context`. Lunar never compacts on its own. Run `/compact` or start a fresh session from the committed state when the session is near its limit.

5. **3:30 to 4:00: stop prompting.** Write up the work, tidy the decision log, and make the final commit. Late agent changes are unlikely to receive adequate review.

Lunar shell commands time out after 60 seconds. Run long jobs yourself in a second Ubuntu terminal, including Docker builds, Compose startup, and full test runs. Paste only the result the agent needs back into the prompt.

### Prompts for planning, generating, debugging, and validating

Lunar has no plan mode, so “do not edit” is only a request. Checkpoint before planning prompts too.

**Planning**

```text
Follow AGENTS.md and the criteria. Do not edit any file. Propose a plan of
at most five steps, name the files each step touches, and list any criterion
you find ambiguous.
```

**Generating**

Use the Step 2 prompt, limited to one slice, and end with:

```text
Stop and list the files you changed.
```

**Debugging**

```text
pytest fails with the output below. Explain the cause in two sentences
before changing anything, then make the smallest fix inside src/retrieval/,
outside its tests/ folder.
```

Paste the failing output.

**Validating**

Run pytest yourself and review the diff by hand. You can ask the agent to:

```text
List edge cases the tests do not cover, without editing files.
```

You decide which become tests.

### The decision log

Keep `DECISIONS.md` at the repository root. Write an entry whenever you choose between options, override the agent, or reject a diff. Reference the entry in the commit message.

```markdown
## D-003 · 14:52 · Tie-breaking rule

Context: two docs can score the same; the brief is silent.

Options:
- (a) keep input order
- (b) id ascending

Chose: (b), because the result is the same whatever order docs arrive in.

Agent's part: proposed (a); I overrode it.

Evidence: src/retrieval/tests/test_search.py::test_ties_break_by_id_ascending
```

Also log:

- The configuration you confirmed.
- Every rejected diff and why.
- Prompts you had to rewrite.
- Anything you could not verify.

In the debrief, the log and `git log --oneline` provide a path through where the agent helped and where you stepped in.

---

## 4. Dos and don'ts

### Do

- Run Lunar, git, uv, and Docker in the same WSL distro.
- Keep the repository on the Linux file system under `~/code`.
- Install Docker Engine from Docker's apt repository inside Ubuntu.
- Verify `docker run --rm hello-world` works without `sudo`.
- Commit before every prompt and read every diff before accepting it.
- Write acceptance criteria and tests before asking for code.
- Set the model and base URL exactly as the brief names them.
- Confirm the setup with `/model` and `/request slim`.
- Keep the key in a `chmod 600` file read by `key_cmd`.
- Use a dedicated key with a spending limit.
- Give each prompt one slice of work and an explicit stop condition.
- Run builds and long test runs in a second Ubuntu terminal.
- Log every real decision with time, options, choice, reason, and evidence.
- Record tool versions and the Lunar commit before the assessment.
- Keep the verified build for the assessment.

### Don't

- Don't run Lunar from PowerShell, Git Bash, or a repository under `/mnt/c`.
- Don't install Docker Desktop next to Docker Engine in WSL.
- Don't let the agent edit tests.
- Don't let the agent run containers.
- Don't let the agent run `git commit`, push, or reset.
- Don't accept “all tests pass” from the agent; run `pytest` yourself.
- Don't paste `/request` output or logs anywhere before checking for the key.
- Don't put a key in `init.lua`, a committed `.env`, or your shell history.
- Don't start Lunar in a repository whose `.lunar/init.lua` you haven't read.
- Don't reinstall Lunar from `main` on the morning of the test.
- Don't use Claude Code, Codex, or Cursor unless the brief allows it.

---

## 5. Versions and sources

Record the exact versions used on the assessment machine.

| Tool | Version | Check with |
|---|---|---|
| Lunar | No releases (`0.1.0` in `Cargo.toml`); latest `main` at install time | `cargo install --list` |
| Rust and Cargo | Current stable from rustup (1.85 or newer for the 2024 edition) | `rustc --version` |
| WSL | 3.0.5 | `wsl --version` in PowerShell |
| Ubuntu | 26.04.1 LTS (`resolute`), systemd on | `lsb_release -a` |
| Docker Engine | 29.10.2, from Docker's apt repository | `docker version` |
| Docker Compose / Buildx | v5.8.1 / v0.39.1 | `docker compose version`, `docker buildx version` |
| Python | 3.13 from uv (examples tested on 3.14.8) | `uv run python --version` |
| pytest | 9.2.0 | `uv run pytest --version` |
| uv | Latest from astral.sh | `uv --version` |
| Mistral API | `/v1/chat/completions` | [Setup, step 9](lunar-wsl-setup.md#step-9-verify-every-layer) test call |

### Sources opened for this guide

- gszr/lunar README: Lunar's purpose, platforms, installation, slash commands, and providers.
- Lunar configuration doc: config paths, `init.lua`, `key_cmd`, `base_url_cmd`, `LUNAR_HOME`, and project overrides.
- Lunar tools doc: four tools, no approval prompts, the 60-second shell timeout, and the 100-round limit.
- Lunar context doc: `AGENTS.md`, `CONTEXT.md`, and skills loading.
- Lunar `Cargo.toml`: Rust edition, vendored Lua, and HTTP client.
- Install Docker Engine on Ubuntu: apt repository steps.
- Mistral Vibe was named only to distinguish it from Lunar; it was not reviewed.

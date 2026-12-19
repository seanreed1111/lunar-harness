# Running example demo: build the controlled exposure harness with Lunar

This folder holds a hands-on tutorial, [lunar-exposure-harness-tutorial-wsl.md](lunar-exposure-harness-tutorial-wsl.md). You use Lunar, with Mistral as the model, to build the running example from [the controlled-harness design guide](../../../docs/claude-blue-torch-controlled-llm-harness-design-and-testing-guide.md). That example is a harness that answers credit-exposure questions over a small, fictional dataset. Code does the exact work, the model only picks a tool and phrases the answer, and every answer names its original sources.

You write the spec and the tests. Lunar writes the code, one slice at a time. You review every diff and run every check yourself. Allow 3 to 4 hours the first time, which is about the length of the real assessment.

## Why the tutorial works this way

Three ideas run through every section. Each one answers a specific risk.

- **Code does the exact work, the model does the language.** A model asked to add 1,500,000 and "250 USD_THOUSANDS" will often say 1,500,250, and a model asked for a line number will often forget the header row. So the model makes two decisions only: which tool to call with which arguments, and how to word the explanation. Dates, joins, units, sums, permissions and source references are all done in code, where tests can pin them down.
- **You stay in control of a coding agent that has no brakes.** Lunar runs every command the model picks at once, as you, with no approval prompt. `AGENTS.md` is a request, not a sandbox. The tutorial's safety comes from git (commit before every prompt), small slices (one diff you can read in full), tests committed before the agent runs (so it cannot quietly change them), and checks you run yourself (so a green result is your evidence, not the agent's claim).
- **Every claim leaves evidence for the debrief.** The red-then-green commits in `git log`, the decision log, the traces, and the counts out of a total are what you show when you are asked "how do you know it is right?" and "what did you do, and what did the agent do?"

## What is in this folder

| Path | What it is | Why it is there |
|---|---|---|
| [lunar-exposure-harness-tutorial-wsl.md](lunar-exposure-harness-tutorial-wsl.md) | The tutorial | The step-by-step build |
| [data/](data/) | Fictional input data: exposures, counterparty map, snapshots, user desks, policies and known answers | The guide's data, stored as files, so the harness must load and check it the way it would load a brief's data |
| [data/README.md](data/README.md) | Data dictionary, the traps built into the data, and the known answers worked out by hand | Lets you check every expected answer yourself before any code exists |
| [data/practice-brief.md](data/practice-brief.md) | A fictional brief that sets the task | Practice for reading a real brief on the day |
| [kit/AGENTS.md](kit/AGENTS.md) | Rules for the coding agent: what it may touch, which commands it may run, and its report format | Narrows what the agent does in each turn and makes its reports easy to check |
| [kit/CRITERIA.md](kit/CRITERIA.md) | The spec, slice by slice: every module, name, string and error code the tests check | Leaves the agent nothing to guess, so there is nothing to argue about in review |
| [kit/DECISIONS.md](kit/DECISIONS.md) | Decision-log template | Records each choice, override and rejected diff as it happens |
| [kit/tests/](kit/tests/) | One folder of tests per slice, added just before that slice's prompt | Keeps each turn to one slice, because the agent only sees the tests for the slice in hand |
| [reference-implementation/](reference-implementation/) | A finished harness built from `CRITERIA.md`, passing all 91 tests | Lets you compare your build afterwards. It is a spoiler, so do your own build first |

The data is small on purpose: four exposure rows and four mapping rows. Seven traps are hidden in it (two snapshot dates, a duplicate mapping row, mixed units, missing data versus a provable absence, a permission boundary and a prompt injection). Each trap turns a naive answer into a wrong one that you can tell apart: 3,500,000, 1,500,250, 3,000,500 and 2,950,000 are all wrong totals for KA-1, and each points to a different mistake. The right answer is 1,750,000 USD.

## The tutorial, section by section

### Before you start

#### 1. [What is in this folder](lunar-exposure-harness-tutorial-wsl.md#1-what-is-in-this-folder)

The data and kit files, and why the guide's data is stored as CSV and Markdown files instead of Python constants.

- **How.** A tree of the folder, with one line on what each file holds: four exposure rows across two dates, the duplicate `CP-001` mapping row, the two complete snapshots, the users' desks, three policy passages (one with an injection), and the six known-answer cases.
- **Why.** Data in Python constants cannot be malformed, cannot have line numbers and cannot point anywhere. Files make the harness do the real work: parse, check and fail loudly on a bad row, and record where each record came from. The tests and spec are written for you here so you can practice the Lunar loop. On the day you write them yourself from the brief, and the kit shows the level of detail that works.

#### 2. [The plan: seven slices](lunar-exposure-harness-tutorial-wsl.md#2-the-plan-seven-slices)

The seven slices, what each one delivers, and the running test count (91 at the end). It also shows how every answer carries source references from slice 1 on: the file, the line numbers and the original text of each record it cites.

- **How.** Each slice is one prompt, one diff and one commit, in the order of the guide's steps: data (27 tests), model client (38), tools (53), traces and validation (66), the request path (87), evaluation (91), then two live tests you run yourself. The section shows the finished KA-1 answer, with `exposures.csv` lines 3 and 4 quoted word for word, and anyone can check it with `sed -n 3,4p data/exposures.csv`.
- **Why.** A slice small enough to read in one sitting is a slice you can actually review. Source references start in slice 1 because a citation like `EXP-003` is only an id. A reviewer needs the record itself. The model writes ids only, and code looks up the file, line and quote, because a model that writes "exposures.csv line 3" could invent it just as easily as it could invent a total. The section also separates the evidence *rendering* (`Acme Corp as of 2026-12-31: 250 USD_THOUSANDS`, which joins in a name from another file) from the *quote* (the line exactly as it is in the file), and only the quote is the source.

#### 3. [Prerequisites](lunar-exposure-harness-tutorial-wsl.md#3-prerequisites)

The tools you need and how to check each one. It also sets up two terminal tabs, one for Lunar and one for review, and explains why your API key never goes in Lunar's tab.

- **How.** One command per tool (Lunar, cargo, uv, git, the `chmod 600` key file, the `key_cmd` line in Lunar's config, `$EDITOR`). Then two shell variables, `RX` for the tutorial folder and `HX` for your project, so every later command is copy-paste. The project lives under `~/code` on the Linux file system. Tab 1 runs Lunar only. Tab 2 is for git, tests and anything that needs the key.
- **Why.** Lunar's `bash` tool inherits its tab's environment, so an exported `MISTRAL_API_KEY` in tab 1 is one `env` command away from the model. Lunar gets its own key through `key_cmd`. The harness gets the key only for the length of one command, in tab 2. The Linux file system is used because git and builds are much faster there than under `/mnt/c`, and file permissions behave. And because Lunar has no approval prompts, git is your undo button: commit before every prompt.

### Setup and first contact

#### 4. [Part A: set up the project](lunar-exposure-harness-tutorial-wsl.md#4-part-a-set-up-the-project)

You set this up yourself, without Lunar: a src-layout package, a strict `pyproject.toml` (pytest, ruff, ty), dependencies, the data and kit files, then the first commit. You also work the first known answer (KA-1) out by hand.

- **How.** `uv init --lib` with the Hatch backend, then a full `pyproject.toml`: tests found under `src/`, live tests off by default (`-m "not live"`), async tests, ruff rules that ban relative imports (`TID`) and blind `except Exception` (`BLE`), ty with every rule as an error, and tests kept out of the wheel and sdist. Then `uv add` for `pydantic`, `httpx2` and `rank-bm25` plus the dev tools, the data and kit copied in, and a check that `import harness` resolves under `src/` and that ruff and ty pass on the empty package.
- **Why.** Each setting turns a review rule into a check that fails. `BLE` catches the agent's favorite way of hiding an error, and ty in strict mode catches real bugs (the guide's own `harness.py` fails it on a variable that may be unbound in the repair loop). You add every dependency now so that any change to `pyproject.toml` or `uv.lock` in a later diff can be rejected on sight. The test folders are *not* copied yet: with all of them present, the agent treats the whole harness as one task and hands you one diff too big to review. And you work KA-1 out by hand, with file and line for each row, because if you cannot get 1,750,000 USD yourself you cannot judge the agent's version.

#### 5. [Part B: first Lunar session, read-only](lunar-exposure-harness-tutorial-wsl.md#5-part-b-first-lunar-session-read-only)

Start Lunar and check the model and that `AGENTS.md` is loaded. Then ask a read-only question about the traps in the data and KA-1, with file and line references, and compare the reply with your own working.

- **How.** Start Lunar from the repo root. Check `/model` (`mistral-medium-3-5`), `/context` (is `AGENTS.md` loaded?) and `/request slim` (the exact request the next prompt sends). Then one prompt that may only read: list the traps, work KA-1 out with file, line and exact text for each row, and name any ambiguous criterion. Afterwards, `git status --short` in tab 2 must still print nothing.
- **Why.** Lunar loads `AGENTS.md` only from the folder it starts in, and nothing warns you if it is missing. The read-only question shows you how the model reads before it is allowed to write. If it gets the total wrong (3,500,000 and 1,500,250 are typical) or says "line 2" for `EXP-002` because it forgot the header, you now have a concrete reason, and a debrief story, for doing totals and line numbers in code. Watch how it handles the injection in `POL-003`: the coding agent reads your data too, so an injection can target the agent as well as the harness. Lunar has no plan mode, so "do not edit" is only a request, and `git status` is the check.

#### 6. [Part C: the slice loop](lunar-exposure-harness-tutorial-wsl.md#6-part-c-the-slice-loop)

The five steps every slice repeats: commit the slice's failing tests, give one bounded prompt, check the diff stays in scope, run every check yourself, then commit and break one line to prove the tests can fail. It also covers what to do when a step fails.

- **How.**
  1. Copy the slice's tests in and commit them while they fail.
  2. Run `/new`, then paste one prompt that names the slice, its criteria, its files and tests, what not to touch, when to stop and the report to write.
  3. In tab 2, a guard command must show no change to tests, data, `pyproject.toml`, `uv.lock` or the kit files. Then read every line of the diff, including new, untracked files.
  4. Run pytest, ruff and ty yourself.
  5. Commit, break the line the slice names, watch the named test go red, restore, and log any decision.

  When it fails: a short debugging prompt with only the failing test names and assertion lines, or reject the diff with `git restore` and `git clean` and re-prompt with a tighter prompt.
- **Why.** Tests committed before the agent runs mean `git diff HEAD -- src/harness/tests` proves the agent did not touch them, so green is evidence you produced. `/new` starts each slice from the committed state and `AGENTS.md`, not from an hour of old chat. You run the checks yourself because the agent's "all tests pass" is a claim, and models sometimes report runs they did not do. Breaking one line proves the tests can fail, because a test that cannot fail proves nothing. The order of beat 5 matters: commit *before* you break the line, or `git restore` throws away the whole slice. Two rejected attempts per slice is normal. After that, write the hard part yourself and say so in the log.

### Building the harness

#### 7. [Slice 1: data loader and contracts](lunar-exposure-harness-tutorial-wsl.md#7-slice-1-data-loader-and-contracts)

Load the data into typed models, and fail loudly on a bad file. Record a source reference for every record an answer can cite. Define the request and answer contracts and the four statuses.

- **How.** Lunar writes `data.py` and `schemas.py` to criteria D1–D6 and S1–S8 (27 tests). In review you check that `data/` is found from `__file__`, not from the current directory, and that nothing is read at import time. The loader keeps the duplicate `CP-001` row, and a pydantic error becomes a `DataError`. Each `quote` is the raw line as read, not a string rebuilt from parsed values. Line numbers count the header as line 1, and `DraftAnswer` has neither a `failed` status nor a `sources` field. You then print every source reference and compare one with `sed -n 4p data/exposures.csv`.
- **Why.** The loader is the only place that knows where each record lives, so it is the only place source references can be made. Keeping the duplicate row here leaves the trap visible to the tool and to your review. The model may never declare a run `failed` and may never fill `sources`: both are code's job. A rebuilt quote drifts from the file the first time a type or column order changes, and `enumerate` with no offset is the classic off-by-one. The break-one-line checks (keep the policy heading, shift every line number by one) show the tests catch both.

#### 8. [Slice 2: model client and the naive baseline](lunar-exposure-harness-tutorial-wsl.md#8-slice-2-model-client-and-the-naive-baseline)

One module talks to Mistral, with timeouts, limited retries and no retry when the key is rejected. Add a scripted model for tests, and a deliberately naive baseline for the rest of the harness to beat.

- **How.** Lunar writes `model_client.py` (plain REST over `httpx2`, criteria M1–M8) and `naive.py` (N1), for 38 tests in total. In review: `httpx2` is imported in that one module only. 401 and 403 are checked before the transient-error branch and raise at once. Retries are bounded and counted, and the key is a `SecretStr` unwrapped only where the header is built. The naive baseline stays naive.
- **Why.** One client module means one place for timeouts, retries, usage capture and the key, and the rest of the harness never sees HTTP. A rejected key will not start working on the next try, so retrying it only wastes time and hides the real error. An unbounded `while True` retry loop hangs the first time Mistral rate-limits you. `ScriptedModel` makes every later test fast and repeatable, with no network. The naive baseline puts every row in one prompt with no checks, and returns 3,000,500 USD for KA-1 with nothing to stop it: every later slice exists to make that impossible, and it is the "simpler option you rejected" in the debrief.

#### 9. [Slice 3: typed, read-only tools](lunar-exposure-harness-tutorial-wsl.md#9-slice-3-typed-read-only-tools)

The allowed tools, with permission checks inside them. All the exact work happens in code: date filter, removing the duplicate mapping row, unit conversion and the sum. "No data" is kept apart from "absent". Every piece of evidence carries its source reference.

- **How.** Lunar writes `tools.py` to T1–T7 (53 tests). This is the slice where correctness lives, so review it slowly. Inside `lookup_exposures` the order is: resolve the name, then check permission, then the snapshot, then read rows. Dedupe is keyed on `cp_id`, and an unknown unit raises. `no_data` and `absent` are separate branches. The evidence text keeps `250 USD_THOUSANDS` while `value_usd` holds `250000.0`, and every `Evidence` takes its `source` from the loaded dataset. You then run the real tool for KA-1 and see 1,750,000 with both source lines.
- **Why.** Permission must be enforced in the tool, not in the prompt: the model must never be what decides access, and a check that comes after reading rows still leaks data on an error path. `UNIT_FACTORS.get(unit, 1)` would silently turn euros into dollars. Keying the dedupe on `cp_id`, rather than taking the first row, keeps a genuinely ambiguous name (two different ids) visible. "No snapshot for that date" means we do not know. "A complete snapshot with no rows" means there is provably no exposure. These are different answers, and only the second has evidence to cite. Any total computed outside `tools.py`, or asked for in a prompt, is a reject: that is the guide's most important rule.

#### 10. [Slice 4: traces and output validation](lunar-exposure-harness-tutorial-wsl.md#10-slice-4-traces-and-output-validation)

Traces with keys redacted, flagging of injected instructions, and a validator that checks the model's status, citations and every number against the evidence.

- **How.** Lunar writes `trace.py` (R1–R5) and `validate.py` (V1–V4), for 66 tests. In review: the evidence text goes through `strip_instructions` before numbers are collected from it. `validate_draft` returns *all* errors, not just the first. `Tracer.emit` redacts before storing and before writing, and the regular expressions match `CRITERIA.md` character for character.
- **Why.** Without the stripping step, the `0` in POL-003's injected sentence would "support" an answer of 0. All errors are collected because slice 5's repair prompt sends the whole list back to the model in one turn. Traces must never hold prompts, document text or keys, because traces get shared. An "improved" regex is an untested regex. The strict number check rejects "1.75 million" on purpose: a false rejection costs one repair, while a false acceptance ships a wrong figure. Regex stripping alone is a weak defence. The real defence comes in slice 5.

#### 11. [Slice 5: the controlled request path](lunar-exposure-harness-tutorial-wsl.md#11-slice-5-the-controlled-request-path)

The whole request path: plan, run the tool, build a limited context, answer, then take the value and source references from code. Add budgets and a deadline, map every failure to one status, and support resume and replay. This is the largest slice.

- **How.** Lunar writes `harness.py` to H1–H11 (87 tests). If it stops at the 250-line limit in `AGENTS.md`, you approve up to about 350 lines. In review: `Answer.value` comes from the tool's `total_usd`, and `Answer.sources` comes from the cited evidence, one per citation, in order. An untraceable citation fails with `missing_source_reference`. Each stage gets at most one repair. Every error type in the H10 table maps to exactly one status, and model calls count client retries. The prompts are the H3 text byte for byte, and the context is capped at 8 items of 500 characters, each in `<evidence>` tags. You then run KA-1 through a scripted model and read the trace: six events, and source ids but no quotes in the trace.
- **Why.** This is where the earlier pieces add up to a guarantee. The model chooses a tool and phrases the answer, but the number and the sources it ships come from code, so even a model that obeys an injection cannot ship a `0`. Read `test_prompt_injection_in_a_document_cannot_change_the_answer` until you can explain its three layers, because you will be asked. One repair per stage because more repairs mostly burn budget. `no_tool_applies` is `unanswered`, not `failed`, because the model correctly declined. An untraceable citation is a code or data fault, so a repair prompt to the model cannot fix it. Budgets and a deadline keep a stuck run from spending without limit, and resume and replay let you turn a live failure into a repeatable test.

#### 12. [Slice 6: evaluation by stage](lunar-exposure-harness-tutorial-wsl.md#12-slice-6-evaluation-by-stage)

Score the known-answer cases stage by stage (retrieval, status, value, citations, completed), always as counts out of a total, and add a check of how well an LLM judge agrees with a human.

- **How.** Lunar writes `evals.py` to E1–E5 (91 tests), reading the cases from `data/known_answers.csv`. In review: `evaluate` returns `(passed, total)` per stage, never a percentage. `completed` passes a `failed` run only when `failed` was expected (KA-6). `judge_agreement` raises `ValueError` rather than using `assert`.
- **Why.** One overall score tells you something is wrong but not where. When the model cites only one of KA-1's two rows, retrieval still scores 1/1 and status 0/1, which tells you to fix the answer stage, not retrieval. The denominator is part of the result: "4/5" says how much evidence is behind it, and "80%" hides that. `assert` vanishes under `python -O`. Judge calibration exists because an LLM judge is only useful once you know how often it agrees with a person.

#### 13. [Slice 7: end to end with the real model](lunar-exposure-harness-tutorial-wsl.md#13-slice-7-end-to-end-with-the-real-model)

Your run, not Lunar's: the live tests against Mistral with the key set for one command only, how to read a failing trace, and a live score of the known answers.

- **How.** Add the two live tests (deselected by default, so the plain run still says 91 passed). Run them in tab 2 with `MISTRAL_API_KEY="$(cat ~/.config/mistral/api_key)"` in front of that one command. If one fails, run KA-1 with a tracer and find the first event that is not `ok` or `found`. A table maps typical findings (a bad date format, "1.75 million", a missing citation, a 401) to their stage and fix. Then score KA-1 to KA-5 live, in about 10 model calls, and copy the counts into your README with the date and the model id.
- **Why.** Scripted tests prove the logic. Only a live run proves the real model fits the contract. The key is set for one command so it never lands in a shell variable Lunar could read. Live tests check facts (status, value, citations, sources), never wording, because phrasing changes between runs even at temperature 0. KA-6 is left out because a real timeout cannot be scheduled. When a live case fails, don't ask Lunar to "make it pass". Copy the model's real output from `state.model_outputs` into a `ScriptedModel` test, commit it red, and run a normal slice loop. That is session replay, and it turns a flaky failure into a deterministic one.

### Finishing and the debrief

#### 14. [Part D: challenge, document, submit](lunar-exposure-harness-tutorial-wsl.md#14-part-d-challenge-document-submit)

Ask Lunar, read-only, for behavior the tests don't cover. Write the README yourself, then run the final checks: tests, build, and a scan to make sure your key is nowhere in the repo.

- **How.** A read-only prompt asks for up to eight untested behaviors, each with its criterion id, a scenario and the expected status. You pick which become tests (an ambiguous name, conflicting evidence, a missing counterparty, the deadline path) and run a slice loop for each. You write the README: how to run it, the design, results with denominators, limitations, and AI use (pointing to `DECISIONS.md` and `git log`). Final checks: a clean tree, all three gates, `uv build` with no tests in the sdist, and a `grep` for your key across the repo.
- **Why.** The agent has read every line of the code, so it can list gaps quickly, but deciding which gaps matter is your call, and so is writing the tests. The README is yours because it is your account of the work, and `AGENTS.md` forbids the agent to edit it. The key scan is the last line of defence before you submit. Stop prompting at least 30 minutes before the end, because late agent changes are the ones you won't review properly. And don't update Lunar on the morning: keep the build you rehearsed with.

#### 15. [Debrief: what to show](lunar-exposure-harness-tutorial-wsl.md#15-debrief-what-to-show)

Likely debrief questions, with the evidence for each: traces, tests, source references, `git log` and the decision log.

- **How.** A table of seven likely questions (why this architecture, how you know it is correct, where each fact came from, what failed, who did what, how you controlled the agent, what you would improve) and the artifact to open for each one.
- **Why.** A claim with an artifact behind it is far stronger than a claim alone. "Every 'tests (red)' commit is mine, every slice commit is the agent's, reviewed by me" is something the interviewer can check in `git log --oneline` while you talk.

#### 16. [Troubleshooting](lunar-exposure-harness-tutorial-wsl.md#16-troubleshooting)

Symptoms, likely causes and fixes, from collection errors to Lunar pausing after 100 tool rounds.

- **How.** A symptom, cause and fix table covering setup errors (`ModuleNotFoundError`, unknown marker, async tests not running), lint and type errors (`TID252`, `BLE001`, `possibly-unresolved-reference`), live-test surprises (`skipped` versus `deselected`), and agent behavior (an edited test, an invisible new file, the 100-round pause, a 401 inside Lunar).
- **Why.** Most of these come from a step skipped in Part A, or from something that is expected but looks like a failure, such as the collection error that is the normal red state. Under time pressure, a table is quicker than debugging from scratch.

#### 17. [Dos and don'ts](lunar-exposure-harness-tutorial-wsl.md#17-dos-and-donts)

The rules in brief, under three headings: controlling the agent, keeping answers correct, and keeping a record.

- **How.** Short ✅ and ❌ lists pulled from the rest of the tutorial.
- **Why.** It is the page to reread just before the assessment. Each rule there has its reason in the section it came from.

#### 18. [Extensions](lunar-exposure-harness-tutorial-wsl.md#18-extensions)

Four more slices to try: an ambiguous counterparty, an incomplete snapshot, conflicting evidence, and a command-line entry point.

- **How.** Each is a full slice loop in which you write the criteria and the test first. Test data is built in `tmp_path` with `HARNESS_DATA_DIR` and `load_dataset`, never by editing the real `data/` files.
- **Why.** These are the gaps most likely to come up in Part D or in the debrief. Practicing them is practicing the part you will do alone on the day: turning a brief into criteria and tests. Editing the real data to make a test pass would break the known answers every other test relies on.

#### 19. [What was and was not verified](lunar-exposure-harness-tutorial-wsl.md#19-what-was-and-was-not-verified)

What was run against a reference implementation, and what was not run: the Lunar prompts and the live tests.

- **How.** A reference implementation was built from `CRITERIA.md` in a fresh project made with Part A's commands. All 91 tests, ruff, ty, the build, every break-one-line check and the snippets were run against it. The nine source-reference tests were also run against a version without source references, and all nine went red. None of the Lunar prompts were run against Mistral, and neither were the live tests.
- **Why.** The tutorial asks you to separate what you checked from what you assume, so it does the same. Expect the agent's real behavior to differ from the predictions, and expect to reject at least one diff.

## Related material

- [Lunar WSL setup](../../setup/lunar-wsl-setup.md) and [Lunar WSL guide](../../setup/lunar-wsl-guide.md): installing and configuring Lunar, which section 3 relies on.
- [Price-bug tutorial](../price-bug/price-bug-tutorial/lunar-checkout-price-bug-tutorial-wsl-v3.md): a smaller Lunar tutorial in the same format.
- [AGENTS.sample.md](../../setup/AGENTS.sample.md) and [CRITERIA.sample.md](../../setup/CRITERIA.sample.md): general templates for the kit's rules and spec.

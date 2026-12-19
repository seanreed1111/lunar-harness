# Use Lunar to fix a checkout-price bug

**Version:** 3.0 · **Last updated:** 2026-12-18 · **Tested with:** Lunar `60c387c9`

You use Lunar to find and fix a checkout-price mismatch between a fictional `shop-api` and its sibling `shop-web`. For a basket of 3 × $1.99 + 1 × $0.05, the API charges **$6.51** and the web page shows **$6.52**. Three passes, each with more structure: inspect (read-only), fix one repository with rules, then connect both repositories.

All commands run in a Linux shell. Labels say where to type each block: **shell** for your terminal, **inside Lunar** for Lunar's prompt.

#### Contents

1. What is in this folder
2. Prerequisites
3. Basic: inspect the mismatch without editing
4. Intermediate: give the API repository clear rules and fix it
5. Advanced: connect the API and web repositories
6. Troubleshooting
7. Dos and don'ts

## 1. What is in this folder

Everything lives in `price-bug/`. The two sample repositories are the code you work on, and this tutorial is the only document you need.

```
price-bug/
├── price-bug-tutorial/
│   ├── lunar-checkout-price-bug-tutorial-wsl-v3.md   this tutorial
│   └── archive/lunar-checkout-price-bug-tutorial-wsl-v2.md   old version, kept for reference
├── starter-repos/             pristine originals as git bundles (shop-api.bundle, shop-web.bundle); never edited, cloned into workspace/ as:
│   ├── shop-api/              sample checkout API (Python), the repository Lunar fixes
│   │   ├── shop_api/pricing.py             price calculation: tax rounded on each cart line
│   │   ├── shop_api/tests/test_pricing.py  2 unit tests; neither covers the buggy basket
│   │   └── README.md                       test command: python3 -m unittest discover -v
│   └── shop-web/              sample checkout page logic (JavaScript), the sibling repository
│       ├── src/cart.js                     displayed total: tax rounded once on the subtotal
│       ├── test/cart.test.js               1 unit test; does not cover the buggy basket either
│       ├── .node-version                   pins Node 26
│       └── package.json, README.md         test command: node --test
└── workspace/                 created by you in Prerequisites: working copies Lunar edits
```

Both repositories are ordinary git repositories in their starting state (`shop-api` has one commit, `shop-web` has two). They have no remote. The tutorial creates `AGENTS.md` and `.lunar/init.lua` in `shop-api` as you go; they are not there yet.

**The bug.** For 3 × $1.99 + 1 × $0.05, `shop-api` rounds the tax on each line and charges **$6.51**. `shop-web` rounds once on the subtotal and shows **$6.52**. Each repository's own tests pass, because they only test a single $10.00 item. That is why the mismatch goes unnoticed until you compare the two sides.

To start over at any time, delete `workspace/` and clone the starter bundles again (Prerequisites, below).

## 2. Prerequisites

You need:

- Lunar installed and on your PATH (`lunar --help` works).
- A shell variable `PB` pointing at the `price-bug/` folder, set for every terminal tab you open (if you cloned this repository somewhere other than `~/lunar-harness`, change the path):

  ```
  echo 'export PB=$HOME/lunar-harness/price-bug' >> ~/.bashrc
  source ~/.bashrc
  ```

- Working copies of both sample repositories in `$PB/workspace/`, made from the originals in `$PB/starter-repos/`:

  ```
  for r in shop-api shop-web; do
    git clone $PB/starter-repos/$r.bundle $PB/workspace/$r
    git -C $PB/workspace/$r remote remove origin
  done
  ```

  Work only in `$PB/workspace/`, so `starter-repos/` stays clean. To start over, delete `$PB/workspace/` and run the clone commands again.
- A git name and email set, because the Intermediate step commits: `git config --global user.name "Your Name"` and `git config --global user.email "you@example.com"`.
- An editor for `/config`: `export EDITOR=vim` (Lunar opens `$VISUAL` or `$EDITOR`).
- The programs that run the tests. Lunar fixes the code and then runs the tests itself, so every program below must be installed and on your `PATH`:

  | Tool | Needed for | Required? | Check |
  |------|------------|-----------|-------|
  | `bash` | Lunar's shell tool runs every command as `bash -lc` | Yes | `bash --version` |
  | `git` | Clean-tree checks, `git diff`, the commit in Intermediate | Yes | `git --version` |
  | `python3` (3.12 or newer) | `shop-api` tests: `python3 -m unittest discover -v` | Yes | `python3 --version` |
  | `node` (26) | `shop-web` tests: `node --test`. `shop-web/.node-version` pins 26 | Yes | `node --version` |
  | `vim` (or any editor) | `/config` opens `$VISUAL` or `$EDITOR` | Yes, see the bullet above | `vim --version` |
  | `pnpm` | Only if you want `pnpm test`; `node --test` needs no install | No | `pnpm --version` |
  | `grep`, `ls`, `diff` | Lunar uses them to read code; they ship with Ubuntu | Yes (already there) | `grep --version` |

  There are no pip or npm dependencies to install: both repositories use only the standard library.

  **Why `~/.profile`.** Lunar's shell is a login shell (`bash -lc`). Login shells read `~/.profile` but not `~/.bashrc`. A tool you set up only in `~/.bashrc` (for example Node from a version manager such as `nvm` or `mise`) works in your terminal but is "not found" when Lunar runs it. Check what Lunar will see:

  ```
  bash -lc 'command -v git python3 node && node --version'
  ```

  All three paths and `v26.x` should print. If `node` is missing, add your version manager's setup line to `~/.profile`, then open a new terminal.

**Checkpoint:** `ls $PB/workspace` shows `shop-api` and `shop-web`, and `git -C $PB/workspace/shop-api status --short` prints nothing.

Lunar has no approval prompts. Its tools run as your user, so use it only in repositories you trust.

## 3. Basic: inspect the mismatch without editing

One repository, one read-only question.

1. Start with a clean working tree, so any change Lunar makes is easy to spot.

**shell**

```
cd $PB/workspace/shop-api
git status --short          # expect no output
lunar
```

2. Confirm the model. Your `~/.lunar/control/init.lua` already sets Mistral as the default provider, with the key read by `key_cmd`. There is no `/login` step.

**inside Lunar**

```
/model
```

It should show the `medium` model (`mistral-medium-3-5`) on the `mistral` provider. The other models in your init are `large` (`mistral-large-4`), `small` (`mistral-small-2603`) and `code` (`codestral-2508`). Use `/model` to switch if you want a different one.

3. Ask the read-only question.

**inside Lunar**

```
The checkout total shown by shop-api does not match the amount shown in shop-web.
Inspect the API's relevant tests and price-calculation code. Do not edit files or run
commands. Explain the current calculation, identify the relevant paths and tests,
and list what evidence is still missing.
```

4. In a **second** terminal tab, check that Lunar kept to the request.

**shell, second tab**

```
git -C $PB/workspace/shop-api status --short   # still no output
```

**Checkpoint:** Lunar names the files and tests it read and explains the calculation (the API rounds tax on each line). Check its claims against the source. `git status` is still empty.

## 4. Intermediate: give the API repository clear rules and fix it

Same task, now with project rules in `AGENTS.md` and a focused fix.

### Step 1: write AGENTS.md

**shell**

```
cd $PB/workspace/shop-api
cat > AGENTS.md <<'EOF'
# Shop API guidance

- Read the relevant tests and code before proposing a change.
- Keep this task within `shop-api` unless I request a cross-repository change.
- Use the repository's documented test command.
- Do not change API or persistence contracts without a test that demonstrates the change.
EOF
git add AGENTS.md && git commit -m "Add agent guidance"
```

Lunar loads `AGENTS.md` from the directory you start it in. A project `AGENTS.md` replaces `~/.agents/AGENTS.md` instead of merging with it, so copy any global rule you still need into this file.

### Step 2: ask for the focused fix

Start Lunar from the repository root, then send:

**shell**

```
cd $PB/workspace/shop-api && lunar
```

**inside Lunar**

```
Continue investigating the checkout-price mismatch in shop-api.
Use the relevant existing test as the behavior contract.
Add or update a focused regression test, make the smallest code change that satisfies it,
and run the test command documented by this repository.
If a command takes over a minute, stop and tell me the command.
Do not change shop-web, public API behavior, or persistence behavior.
At the end, report the test command and result, changed paths, and any remaining uncertainty.
```

Lunar stops a shell command after 60 seconds. If your suite is slower, run it yourself.

### Step 3: verify from the second tab

**shell, second tab**

```
cd $PB/workspace/shop-api
git status --short      # only shop-api paths; no surprise files
git diff --stat
git diff                # read every line
python3 -m unittest discover -v   # or the repository's documented test command
```

**Checkpoint:** you can point to the regression test, the code change, and a passing test result that **you** produced. Do not accept a pass that only Lunar reported. If the diff is out of scope or the tests are red, run `git restore .` and re-prompt with a tighter request.

When the diff is right, commit it:

```
git add -A && git commit -m "Fix checkout tax rounding"
```

## 5. Advanced: connect the API and web repositories

A stack reference tells Lunar where `shop-web` is, so it can compare both sides.

### Step 1: create a project config holding only the stack

Lunar reads two config files:

| File | Scope | What it holds here |
|------|-------|--------------------|
| `~/.lunar/control/init.lua` | You, in every repository | Mistral models, provider and `defaults`. **Leave it alone.** |
| `$PB/workspace/shop-api/.lunar/init.lua` | This repository only | The stack. You create it in this step. |

Lunar merges the project file on top of your own file. Models and providers are matched by key, and `defaults` is replaced only when the project file sets it. A project file that contains only `stack` therefore keeps your Mistral setup as it is. Do not copy `models`, `providers` or `defaults` into it.

Create the file in tab 2 (`/config` opens only your own file, not this one):

```
mkdir -p $PB/workspace/shop-api/.lunar
vim $PB/workspace/shop-api/.lunar/init.lua
```

Paste this, then save. The file **returns one table** with `stack` inside it. A bare `stack = { … }` stops Lunar with `init.lua must return a table`.

```lua
-- $PB/workspace/shop-api/.lunar/init.lua
return {
  stack = {
    components = {
      api = { location = ".",           notes = "Checkout API and price calculation" },
      web = { location = "../shop-web", notes = "Checkout UI that displays API prices" },
    },
  },
}
```

A relative `location` is resolved from the directory that contains `.lunar`, so `../shop-web` means `$PB/workspace/shop-web`. `~/` and absolute paths also work.

This file is Lua that Lunar runs automatically, so read it before you start Lunar in any repository you did not set up.

### Step 2: restart Lunar and check

Lunar reads the stack only when it starts or reloads its config, never on each prompt. A Lunar window that was already open when you saved the file still shows the old stack. Quit Lunar, then start it again **from `shop-api`**:

**shell**

```
cd $PB/workspace/shop-api
lunar
```

**inside Lunar**

```
/context     # shows AGENTS.md and the stack
```

Alternative, without quitting: run `/config`, which opens `~/.lunar/control/init.lua`, then close the editor without changes. Lunar reloads both files when the editor closes. If the stack still looks old after that, quit and restart as above.

`/context` should show something like:

```
files  AGENTS.md  8 lines
# Stack
- api: `<PB>/workspace/shop-api` — Checkout API and price calculation
- web: `<PB>/workspace/shop-api/../shop-web` — Checkout UI that displays API prices
```

The `..` stays in the path; that is fine. The stack does not check paths, so a typo shows up only here. Check both paths before you ask Lunar to compare anything.

### Step 3: confirm shop-web can run its tests

**shell**

```
cd $PB/workspace/shop-web
node --test      # sample shop-web: pass 1, fail 0
```

### Step 4: trace the mismatch across both repositories

**inside Lunar**

```
Compare the checkout amount produced by shop-api with the amount displayed by shop-web.
Inspect only the relevant calculation, formatting code, and tests in those two repositories.
Do not edit files or run commands. Report the exact paths, the amount each side expects,
and the tests that would prove the behavior.
```

Expected finding: the API rounds tax per line ($6.51), the web rounds once on the subtotal ($6.52). Decide which side is the source of truth, then ask for the change in that repository. If both need a change, ask for each separately.

Review and test each repository yourself:

**shell, second tab**

```
for r in shop-api shop-web; do echo "== $r"; git -C $PB/workspace/$r status --short; git -C $PB/workspace/$r diff --stat; done
# then run each repository's documented test command from inside that repository
```

**Checkpoint:** `/context` lists both components, Lunar cites files from both repositories, both suites pass when you run them, and the API and web now show the same amount.

## 6. Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `Error: init.lua must return a table` | Bare `stack = { … }` | Wrap it: `return { stack = { … } }` |
| `/config` fails or opens nothing | `EDITOR` and `VISUAL` unset | `export EDITOR=vim` |
| Lunar does not follow `AGENTS.md` | Started outside the repository root | `cd $PB/workspace/shop-api` before `lunar` |
| `/context` shows no stack, or an old one (for example only `api`) | Lunar was open before you saved `.lunar/init.lua`, or was started outside `shop-api` | Quit Lunar, `cd $PB/workspace/shop-api`, run `lunar` again |
| `/context` shows a wrong `web` path | `shop-web` is not a sibling of `shop-api` | Move it there, or set `location = "<absolute path to shop-web>"` |
| `Author identity unknown` on `git commit` | No git name or email | `git config --global user.name …` and `user.email …` |
| `node` works in your terminal but the agent says "command not found" | Tool set up only in `~/.bashrc`; Lunar's `bash -lc` skips it | Move the setup to `~/.profile` |
| Test command cut off after a minute | Lunar's 60-second shell timeout | Run the suite yourself in tab 2 and paste back only the failure |
| Mistral replies 401 or Lunar says no API key | `key_cmd` in `~/.lunar/control/init.lua` returns nothing (key file missing or empty) | Run the `key_cmd` command in a shell and fix the key file it reads (`chmod 600`) |

## 7. Dos and don'ts

- ✅ Start Lunar from the repository root.
- ✅ Keep `shop-api` and `shop-web` side by side in `workspace/`.
- ✅ Keep a second terminal tab for `git status`, `git diff` and the tests you run yourself.
- ✅ Ask for read-only investigation first, then a focused fix.
- ✅ Put `stack` inside the `return { … }` table, and check it with `/context`.
- ✅ Give Lunar a scope: which repository it may change and which it may not.
- ❌ Don't accept "tests pass" from Lunar; run each repository's tests yourself.
- ❌ Don't ask for changes in both repositories in one prompt; review and test each separately.
- ❌ Don't run Lunar in a repository you do not trust: it has no approval prompts.
- ❌ Don't use a Claude Pro or Max sign-in with Lunar before you check Anthropic's current policy. Lunar's README warns that it may break the policy and risk a ban.

## Sources

Lunar's [README](https://github.com/gszr/lunar), [configuration](https://github.com/gszr/lunar/blob/main/docs/configuration.md), [models](https://github.com/gszr/lunar/blob/main/docs/models.md), [context and skills](https://github.com/gszr/lunar/blob/main/docs/context.md), [stack references](https://github.com/gszr/lunar/blob/main/docs/stacks.md) and [coding tools](https://github.com/gszr/lunar/blob/main/docs/tools.md), read on 2026-12-18.

**How sure this is.** The shell steps, the `init.lua` format, `/context` output and both sample test suites were run against sample repositories with this exact mismatch. The Mistral setup follows your `~/.lunar/control/init.lua`. The three Lunar prompts were not run against Mistral.

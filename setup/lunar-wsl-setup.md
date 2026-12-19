# Lunar WSL setup and usage: Ubuntu, Docker, Rust, Lunar, Mistral

**Setup**

Dec 18, 2026 · sean

This doc covers installing, configuring, and running Lunar day to day, plus the dos and don'ts. For the worked example and the case-study workflow, see the [main guide](lunar-wsl-guide.md).

## Contents

1. [What Lunar is, and how sure this guide is](#what-lunar-is-and-how-sure-this-guide-is)
2. [Why WSL only](#why-wsl-only)
3. [Step 1: check WSL and the Ubuntu distro](#step-1-check-wsl-and-the-ubuntu-distro)
4. [Step 2: install Docker Engine inside Ubuntu](#step-2-install-docker-engine-inside-ubuntu)
5. [Step 3: build tools and Rust](#step-3-build-tools-and-rust)
6. [Step 4: install Lunar and record its commit](#step-4-install-lunar-and-record-its-commit)
7. [Step 5: Python, uv, and the editor](#step-5-python-uv-and-the-editor)
8. [Step 6: store the Mistral key outside every repo](#step-6-store-the-mistral-key-outside-every-repo)
9. [Step 7: point Lunar at Mistral](#step-7-point-lunar-at-mistral)
10. [Step 8: keep secrets out of commits](#step-8-keep-secrets-out-of-commits)
11. [Step 9: verify every layer](#step-9-verify-every-layer)
12. [How to run Lunar (quick start)](#how-to-run-lunar-quick-start)
13. [Dos and don'ts](#dos-and-donts)

---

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

If the brief means another product, such as Mistral Vibe, the usage advice still applies unchanged.

---

This section gets Lunar running in an Ubuntu distro under WSL, with Docker Engine installed in the same distro, Mistral as the model provider, and the key kept out of git. Each layer is proven by a test before you build on it.

### Why WSL only

Lunar's README targets macOS and Linux. Its config runs `key_cmd` and `base_url_cmd` through `sh -c`, and its bash tool expects a Unix shell, so it belongs in Linux.

Docker Engine is installed into the same distro with `apt`, so Lunar, Python, git, and Docker share one Linux file system and one shell. Windows only hosts the WSL VM and the editor window.

There is no Docker Desktop, `docker.exe`, or Windows-side `PATH` to synchronize.

### Step 1: check WSL and the Ubuntu distro

In PowerShell, confirm WSL and a version 2 distro:

```powershell
wsl --version
wsl -l -v
wsl --install -d Ubuntu-26.04
```

On a fresh machine, install Ubuntu from an Administrator PowerShell, restart when asked, and create your Linux user name and password.

Docker Engine needs systemd in the distro. Check it from Ubuntu:

```bash
ps -p 1 -o comm=
```

It must print `systemd`. If not, add this to `/etc/wsl.conf`:

```ini
[boot]
systemd=true
```

Then run `wsl --shutdown` in PowerShell and reopen Ubuntu.

Optional: cap the VM in `C:\Users\<you>\.wslconfig` so builds do not starve Windows. For 16 GB of RAM and 12 logical CPUs:

```ini
[wsl2]
memory=6GB
processors=10
```

It takes effect after `wsl --shutdown`. From here on, every command runs in the Ubuntu terminal unless it says PowerShell.

### Step 2: install Docker Engine inside Ubuntu

Use Docker's own apt repository:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update
sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Do not install Docker Desktop alongside Docker Engine.

Open a new Ubuntu terminal so the group applies, then verify:

```bash
docker version
docker run --rm hello-world
```

The output should show a Docker client and server and print the Hello World greeting.

A port published with `-p 127.0.0.1:8080:80` is reachable from a Windows browser at `http://127.0.0.1:8080` through WSL localhost forwarding.

### Step 3: build tools and Rust

Lunar has no prebuilt binary, so compile it with Cargo:

```bash
sudo apt install -y build-essential pkg-config git
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

Lunar's `Cargo.toml` uses the 2024 edition, which requires Rust 1.85 or newer. Lua is vendored, so no system Lua is needed. If the build stops on a missing OpenSSL header:

```bash
sudo apt install -y libssl-dev
```

Then rerun the build.

### Step 4: install Lunar and record its commit

```bash
cargo install --git https://github.com/gszr/lunar
lunar --help
cargo install --list | grep -A1 lunar
```

There are no tagged releases, so record the commit used to build Lunar. To pin that exact build later:

```bash
cargo install --git https://github.com/gszr/lunar --rev <commit> --force
```

### Step 5: Python, uv, and the editor

Keep code in the Linux file system, for example `~/code`, not under `/mnt/c`:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"
uv --version
uv python install 3.13
mkdir -p ~/code
cd ~/code
```

In VS Code on Windows, install the WSL extension. Running `code .` from an Ubuntu folder opens the editor with its server inside Linux.

### Step 6: store the Mistral key outside every repo

```bash
mkdir -p ~/.config/mistral
read -rs -p "Mistral API key: " k
printf '%s' "$k" > ~/.config/mistral/api_key
unset k
chmod 600 ~/.config/mistral/api_key
```

The file should be readable only by your Linux user. Lunar will read it through `key_cmd`.

Lunar has no approval prompts and its bash tool runs as you, so the model could read this file if it decided to. Use a dedicated key with a low spending limit and revoke it after the assessment.

### Step 7: point Lunar at Mistral

The user config is `~/.lunar/control/init.lua`. In Lunar, `/config` opens it in `$VISUAL` or `$EDITOR` and reloads it on exit.

```lua
-- ~/.lunar/control/init.lua
return {
  models = {
    brief_model = {
      id = "<model id named in the brief>",
      window = 128000,
      api = "completions",
    },
  },

  providers = {
    mistral = {
      base_url = "https://api.mistral.ai/v1",
      key_cmd = "cat ~/.config/mistral/api_key",
      models = { "brief_model" },
    },
  },

  defaults = { provider = "mistral", model = "brief_model" },
}
```

Set `window` to the model's actual context size. Invalid configuration stops Lunar before its screen opens.

If the brief provides a project config, put it in `.lunar/init.lua` at the repository root. Its defaults replace the user defaults, and Lua in a project runs automatically. Read it before starting Lunar.

### Step 8: keep secrets out of commits

```bash
printf '.env\n.env.*\n*.key\n.venv/\n__pycache__/\n' >> .gitignore
git diff --cached |
  grep -F "$(cut -c1-10 ~/.config/mistral/api_key)" &&
  echo "KEY FOUND, do not commit"
```

This covers:

- Never placing a key in a project file.
- Ignoring common secret and virtual-environment files.
- Searching the staged diff for the key before each commit.

### Step 9: verify every layer

Test from the bottom up:

1. **WSL:** `ps -p 1 -o comm=` prints `systemd`, and `pwd` is under `/home`, not `/mnt/c`.
2. **Docker:** `docker run --rm hello-world` prints a greeting without `sudo`.
3. **Mistral directly:** Test without Lunar:

```bash
curl -s https://api.mistral.ai/v1/chat/completions \
  -H "Authorization: Bearer $(cat ~/.config/mistral/api_key)" \
  -H "Content-Type: application/json" \
  -d '{"model":"<model id>","messages":[{"role":"user","content":"Reply with OK"}]}'
```

4. **Lunar config:** Start `lunar`, run `/request slim` to inspect the request, and `/context` to inspect token use.
5. **Lunar end to end:** In a throwaway repository, ask Lunar:

```text
create hello.py that prints OK and run it with python3
```

Then independently check:

```bash
git status
python3 hello.py
```

Quit Lunar with `Ctrl+D`.

**WSL setup: what runs where**

Lunar, Python, and Docker Engine all live in Ubuntu under WSL. Windows hosts the editor and browser. The only traffic leaving the machine is Lunar's call to Mistral.

---

## How to run Lunar (quick start)

Lunar is not a Windows program, a VS Code extension, or a web page. It is a full-screen terminal app that you start by typing `lunar` in an Ubuntu (WSL) terminal. Once the setup above is done, this is the whole routine:

1. **Open an Ubuntu terminal.** Use the Ubuntu app, Windows Terminal's Ubuntu tab, or the terminal inside VS Code after `code .` from Ubuntu. A PowerShell prompt will not work. The prompt should look like `<you>@<machine>:~$`.
2. **Go to your project folder** (under `~/code`, not `/mnt/c`):

   ```bash
   cd ~/code/<your-project>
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
| `/model` | Choose among the models defined in `init.lua` |
| `/config` | Edit `~/.lunar/control/init.lua` in your editor and reload it on exit |
| `/request slim` | Show the exact request the next prompt will send (may include the key; check before pasting) |
| `/context` | Show where your tokens are going |
| `/compact` | Shrink a long conversation so it fits the context window |
| `/new` | Start a fresh conversation in the same folder |
| `/resume` | Search and reopen an earlier conversation |
| `/btw <question>` | Ask a side question while the model is working |
| `/quit` or `/q` | Quit |

Lunar calls each saved conversation a mission. They are stored as files under `~/.lunar`.

Lunar never compacts on its own. Watch `/context`, and run `/compact` or start a fresh session with `/new` when a conversation nears the context window.

Lunar's shell commands time out after 60 seconds. Run long jobs yourself in a second Ubuntu terminal, including Docker builds, Compose startup, and full test runs, and paste only the result the agent needs back into the prompt.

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
| `lunar: command not found` | Run `source "$HOME/.cargo/env"`, or reinstall ([step 4](#step-4-install-lunar-and-record-its-commit)) |
| Lunar exits with a config error before the screen opens | Mistake in `init.lua`. Fix it with `nano ~/.lunar/control/init.lua`, then rerun |
| A 401 or "unauthorized" error in the transcript | The key file is empty or wrong. Redo [step 6](#step-6-store-the-mistral-key-outside-every-repo), then rerun the curl test in [step 9](#step-9-verify-every-layer) |
| A 404 or "model not found" error | The `id` in `init.lua` is wrong. Pick another with `/model`, or check it against `GET /v1/models` |
| Garbled screen or keys not working | Use a modern terminal such as Windows Terminal, not the legacy console window |
| Alt+Shift shortcuts do nothing | Your terminal is capturing them. Use the `/` commands instead |

---

## Dos and don'ts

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

Next: [The running example](lunar-wsl-guide.md#1-the-running-example-version-1) in the main guide.

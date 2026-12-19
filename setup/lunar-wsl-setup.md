# Lunar WSL setup: Ubuntu, Docker, Rust, Lunar, Mistral

**Setup**

Dec 18, 2026 · sean

This is the install and setup half of the Lunar guide. For what Lunar is, how to run it day to day, the worked example, and the case-study workflow, see the [main guide](lunar-wsl-guide.md).

## Contents

1. [Why WSL only](#why-wsl-only)
2. [Step 1: check WSL and the Ubuntu distro](#step-1-check-wsl-and-the-ubuntu-distro)
3. [Step 2: install Docker Engine inside Ubuntu](#step-2-install-docker-engine-inside-ubuntu)
4. [Step 3: build tools and Rust](#step-3-build-tools-and-rust)
5. [Step 4: install Lunar and record its commit](#step-4-install-lunar-and-record-its-commit)
6. [Step 5: Python, uv, and the editor](#step-5-python-uv-and-the-editor)
7. [Step 6: store the Mistral key outside every repo](#step-6-store-the-mistral-key-outside-every-repo)
8. [Step 7: point Lunar at Mistral](#step-7-point-lunar-at-mistral)
9. [Step 8: keep secrets out of commits](#step-8-keep-secrets-out-of-commits)
10. [Step 9: verify every layer](#step-9-verify-every-layer)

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

Next: [How to run Lunar (quick start)](lunar-wsl-guide.md#how-to-run-lunar-quick-start) in the main guide.

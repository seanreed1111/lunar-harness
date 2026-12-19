# **Use Lunar in WSL to fix a checkout-price bug** 

**Version:** 2.0  · **Last updated:** 2026-12-18  · **Tested on:** Windows 11, WSL 2, Ubuntu 26.04.1 LTS, Lunar `60c387c9` · **Replaces, for WSL users:** `lunar-checkout-price-bug-tutorial-windows.pdf` 

This tutorial runs the same exercise as the earlier checkout-price tutorial: you use Lunar to find and fix a checkout-price mismatch between a fictional `shop-api` and its sibling `shop-web` . The difference is that every command here runs inside WSL on Windows 11, and every step says what WSL changes and why. 

The earlier tutorial says Lunar is "early software for macOS and Linux" and then uses a Linux shell without explaining how to get one on Windows. Its commands work in WSL only if you also do the WSL-specific setup that it leaves out. This tutorial adds that setup. 

**What changed in version 2.0.** Every shell step below was run on a real WSL machine against two sample repositories that have a real price mismatch (the API charges $6.51, the web page shows $6.52). Section 10 has the full test log. Changes from 1.0: 

- New: set your git name and email in WSL. Without them the tutorial's first `git commit` fails. 

- New: install Node and pnpm with **mise** , and put tool setup in `~/.profile` , because Lunar's shell tool runs `bash -lc` and skips `~/.bashrc` . 

- Fixed: `/login openai` uses a device code (open a URL, type a code), not a `localhost` callback. 

- Confirmed: the original tutorial's bare `stack = { … }` stops Lunar with `init.lua must return a table` . The `return { stack = … }` form works, even as the only thing in the file. 

- Updated: what `/context` really shows, the build facts (about 40 s, no OpenSSL needed) and the version table. 

#### **Contents** 

1. What changes in WSL, at a glance 

2. Where each piece runs 

3. Setup: shell, repositories, Rust and Lunar inside WSL 

4. Basic: inspect the mismatch without editing 

5. Intermediate: give the API repository clear rules 

6. Advanced: connect the API and web repositories 

7. WSL troubleshooting 

8. Dos and don'ts 

9. Versions and sources 

10. Test log 

Each command block has a label that says where to type it: **Ubuntu (WSL)** for the Ubuntu terminal, **PowerShell** for Windows, and **inside Lunar** for Lunar's prompt. 

## **1. What changes in WSL, at a glance** 

This section lists each command from the original tutorial with its WSL version. The sections after it explain each row. 

|**Original tutorial**|**WSL version**|**Why**|
|---|---|---|
|"Use a macOS or Linux<br>shell"|Open the**Ubuntu**profile in Windows<br>Terminal (<br>`wsl -d Ubuntu-26.04`)|Lunar runs its config commands through<br>`sh`<br>`-c`and needs a Unix shell. PowerShell and<br>Git Bash are not supported.|
|`cargo install --git`<br>`…`|Install<br>`build-essential`and rustup<br>**inside Ubuntu**first; check that<br>`command`<br>`-v cargo`prints<br>`~/.cargo/bin/cargo`|A Windows<br>`cargo.exe`reachable through<br>interop would build a Windows binary, which<br>is the wrong target.|
|`git commit`(first used<br>in the intermediate step)|Set<br>`user.name`and<br>`user.email`in<br>WSL's git first|WSL git is separate from Git for Windows. On<br>a new distro,<br>`git commit`fails with "Author<br>identity unknown".|
|`cd ~/work/shop-api`|Clone both repositories into<br>`~/work`in<br>the**Linux**file system, using WSL's<br>`git`|Files under<br>`/mnt/c`are slow, file watching is<br>unreliable there, and a checkout made by<br>Windows git can have CRLF line endings that<br>show up as whole-file diffs.|
|`/login openai`|The same command. It shows a URL and<br>a code. If no Windows browser opens,<br>open the URL yourself and type the code|Sign-in uses a device code, so no callback has<br>to reach WSL. Lunar opens the browser<br>through<br>`cmd.exe`or<br>`powershell.exe`,<br>which it finds on the Windows PATH.|
|`/config`|Set<br>`EDITOR`(or<br>`VISUAL`) in<br>`~/.bashrc`<br>first|`/config`opens<br>`$VISUAL`or<br>`$EDITOR`.<br>Neither is set on a new Ubuntu install, and<br>the docs list no fallback.|
|`stack = { … }`in<br>`.lunar/init.lua`|Put the<br>`stack`field**inside**the file's<br>`return { … }`table, with Linux paths<br>only|`init.lua`returns one table. A Windows<br>path such as<br>`C:\…`means nothing to Lunar.|
|"Run the repository's<br>documented test<br>command"|Install each toolchain**inside WSL**(Node<br>and pnpm through mise), set it up in<br>`~/.profile`, and run long suites<br>yourself|Lunar's shell tool runs<br>`bash -lc`, which<br>skips<br>`~/.bashrc`. WSL can also run<br>Windows<br>`.exe`files from your PATH, and<br>Lunar stops shell commands after 60<br>seconds.|
|"Use only environments<br>you trust"|Treat your**Windows**files as reachable<br>too|WSL mounts<br>`C:`read-write at<br>`/mnt/c`, and<br>its interop can start Windows programs. WSL<br>does not isolate the agent from Windows.|



## **2. Where each piece runs** 

This section draws the simplest working setup, so you know which side of the WSL boundary each command belongs to before you type anything. 



```mermaid
flowchart TB
  subgraph Win["Windows 11"]
    Term["Windows Terminal (Ubuntu tab)"]
    Browser["Browser (sign-in only)"]
    VSC["VS Code + WSL extension"]
    CDrive["C:\ drive and .exe programs"]
  end
  subgraph WSL["WSL 2 · Ubuntu-26.04 (Linux file system)"]
    Rust["rustup + cargo"] -->|builds| Lunar["lunar<br/>read · write · edit · shell"]
    Lunar --> API["~/work/shop-api"]
    Lunar -.-> Web["~/work/shop-web (later)"]
    Tools["git · python3 · mise shims (node, pnpm)"]
  end
  Term --> WSL
  VSC --> WSL
  Lunar -.-> Browser
  WSL ==>|"interop: reachable from WSL via /mnt/c (not wanted)"| CDrive
  linkStyle 8 stroke:#d00,stroke-width:3px
```

Version 0 · Lunar, the repositories and the test tools all live in Ubuntu. Windows only shows the terminal, the editor and the browser. The red arrow is the risk: WSL can reach `C:\` and Windows programs. 

## **3. Setup: shell, repositories, Rust and Lunar inside WSL** 

This section does everything the original tutorial's step 2 ("Install Lunar") assumes is already done. If you have finished `setup/lunar-wsl-guide.pdf` , run only the checks in each step and go on. 

### **Step 1: open the right shell** 

Check that WSL 2 and the Ubuntu distro are present, then open an Ubuntu terminal. On a new machine, install the distro from an Administrator PowerShell and restart when asked. 

**PowerShell** 

```
wsl --version
wsl -l -v                          # Ubuntu-26.04 must show VERSION 2
wsl --install -d Ubuntu-26.04      # only if it is missing
wsl -d Ubuntu-26.04                # or open the Ubuntu profile in Windows Terminal
```

##### **Ubuntu (WSL)** 

```
cd ~ && pwd                        # /home/<you>, not /mnt/c/...
uname -r                           # ends in microsoft-standard-WSL2
```

**Checkpoint:** `pwd` prints a path under `/home` . From here on, every command runs in this Ubuntu terminal unless its label says otherwise. 

### **Step 2: put both repositories in the Linux file system** 

The original tutorial uses `~/work/shop-api` and `~/work/shop-web` . In WSL, `~` means your **Linux** home directory, not `C:\Users\<you>` . Clone both repositories there with WSL's own git, so the line endings are right and the stack's relative path works later. 

##### **Ubuntu (WSL)** 

```
git config --global user.name "Your Name"           # WSL git has its own identity;
git config --global user.email "you@example.com"    # without it, git commit fails
git config --global core.autocrlf input   # keep LF in the repo; do not turn LF into CRLF
mkdir -p ~/work && cd ~/work
git clone <shop-api URL> shop-api
git clone <shop-web URL> shop-web
# Only on C: so far, with unpushed work? Clone from the Windows copy instead:
# git clone /mnt/c/Users/<you>/work/shop-api shop-api
```

Check that neither checkout has CRLF files that git will treat as changed: 

```
git -C ~/work/shop-api status --short      # expect no output
git -C ~/work/shop-api ls-files --eol | grep 'w/crlf'   # expect no output
```

**Checkpoint:** `ls ~/work` shows `shop-api` and `shop-web` side by side, and both `git status` outputs are empty. 

✘ **Gotcha:** Do not run Lunar against `/mnt/c/Users/<you>/work/shop-api` . It works, but every file read crosses the Windows boundary, file watchers miss changes, and a checkout made by Windows git with `autocrlf=true` turns line-ending noise into large diffs you then have to review. 

### **Step 3: install build tools, Rust and Lunar inside Ubuntu** 

Lunar has no prebuilt binary, so Cargo compiles it. Cargo needs a C linker, and it has to be the Linux one. 

**Ubuntu (WSL)** 

```
sudo apt update
sudo apt install -y build-essential pkg-config git curl
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
command -v cargo                     # must print /home/<you>/.cargo/bin/cargo
rustc --version                      # 1.85 or newer (Lunar uses the 2024 edition)
cargo install --git https://github.com/gszr/lunar
command -v lunar                     # /home/<you>/.cargo/bin/lunar
lunar --help
cargo install --list | grep -A1 lunar   # note the commit it was built from
```

Lunar has no tagged releases, so `cargo install --git` builds whatever is on `main` that day. Write down the commit. To rebuild that exact version later, run `cargo install --git https://github.com/gszr/lunar --rev <commit> --force` . On the test machine the build took about 40 seconds and installed `lunar v0.1.0 (https://github.com/gszr/lunar#60c387c9)` . `build-essential` was required (a new Ubuntu 26.04 has no `cc` ). `libssl-dev` was not: Lunar uses `rustls` for TLS. 

✘ **Gotcha:** If `command -v cargo` prints a path under `/mnt/c/` , you are calling the Windows Rust toolchain through interop. It builds a Windows `.exe` , not a Linux binary. Install rustup inside Ubuntu as shown, then open a new terminal. 

### **Step 4: give** **`/config` an editor** 

Lunar's `/config` opens your user config in `$VISUAL` or `$EDITOR` and reloads it when the editor exits. A new Ubuntu install sets neither, so choose one: 

##### **Ubuntu (WSL)** 

```
echo 'export EDITOR=nano' >> ~/.bashrc              # simplest: edits inside the terminal
# or, with VS Code and its WSL extension (opens a VS Code tab, waits until you close it):
# echo 'export VISUAL="code --wait"' >> ~/.bashrc
source ~/.bashrc
```

**Recommendation:** use `nano` . The `code --wait` option needs WSL interop to start the Windows VS Code, so it stops working if you turn interop off (see section 5). `~/.bashrc` is fine for `EDITOR` , because Lunar reads it from the terminal you start Lunar in. 

### **Step 5: install Node and pnpm with mise, in** **`~/.profile`** 

This step gives the agent's own shell a working Node and pnpm. It matters because of how Lunar runs commands: its shell tool calls `bash -lc "<command>"` , a _login, non-interactive_ shell. That shell reads `~/.profile` . Ubuntu's `~/.bashrc` stops on its first lines when the shell is not interactive. So a version manager set up only in `~/.bashrc` works in your terminal but not in the agent's commands. 

|**Tool**|**Status, 2026-12-18**|**Inside Lunar's**<br>**`bash -lc`**|
|---|---|---|
|**mise**<br>2026.12.x|Released often|✅Shims pick the Node version from the folder (<br>`.node-`<br>`version`,<br>`.nvmrc`) on every call, so<br>`shop-web`and<br>`shop-api`<br>each get the right version|
|fnm 1.39.0|Maintained|⚠Switches version through a<br>`cd`hook that only runs in<br>interactive shells. The agent keeps the version that was active<br>when Lunar started|
|Volta 2.0.2|❌Its README says "Volta is<br>unmaintained" and points to mise|Avoid for new setups|
|nvm|Maintained|⚠A shell function loaded from<br>`~/.bashrc`, so the same<br>problem as fnm|



**Recommendation: mise for Node, pnpm for packages.** mise is the only one here that resolves the version per repository inside the agent's shell. pnpm replaces npm as the package manager. Node 26 no longer bundles Corepack, so install pnpm with mise too. Nothing here needs `sudo` . 

**Ubuntu (WSL)** 

```
curl -fsSL https://mise.run | sh                  # installs ~/.local/bin/mise
~/.local/bin/mise use -g node@26 pnpm@12          # Node 26 LTS and pnpm 12 as your defaults
~/.local/bin/mise settings add idiomatic_version_file_enable_tools node   # read .node-version /
.nvmrc
```

```
echo 'eval "$($HOME/.local/bin/mise activate bash --shims)"' >> ~/.profile
# check it the way Lunar will run it: clean environment, login shell
env -i HOME="$HOME" TERM=dumb bash -lc 'command -v node pnpm; node --version; pnpm --version'
```

**Checkpoint:** the last command prints paths under `~/.local/share/mise/shims/` and two versions. On the test machine: `v26.15.0` and `12.30.1` . In a new Ubuntu tab, `mise doctor` reports `shims_on_path: yes` . ("activated: no" is expected with shims.) 

✘ **Gotcha:** mise's installer suggests adding `mise activate bash` to `~/.bashrc` . That works for you, but not for the agent, for the reason above. Use the `--shims` line in `~/.profile` . 

## **4. Basic: inspect the mismatch without editing** 

This section runs the original tutorial's first pass unchanged: one repository, one read-only question. The WSL additions are the sign-in and a check, from a second terminal, that nothing changed. 

1. Check that the API working tree is clean, so any change Lunar makes is easy to spot. **Ubuntu (WSL)** 

```
cd ~/work/shop-api
git status --short          # expect no output
lunar
```

2. Sign in and pick a model. **inside Lunar** 

```
/login openai
/model
```

Lunar's source shows that `/login openai` uses a **device code** : Lunar shows a URL and a short code, you approve it in a browser, and Lunar polls until the sign-in is done. No callback has to reach WSL. To open the browser, Lunar's `webbrowser` 1.2.4 crate detects WSL and starts `cmd.exe` or `powershell.exe` , which it finds by looking for `…/Windows/System32` on your PATH. If you removed the Windows PATH (option B in section 5) or turned interop off, no browser opens. Open the URL in Windows yourself and type the code. _Checked in the source. A real sign-in was not run for this tutorial._ 

Already followed `setup/lunar-wsl-guide.pdf` ? Then your default provider comes from `key_cmd` in `~/.lunar/control/init.lua` . Skip `/login` and run `/model` to confirm the model. 

3. Ask the read-only question, exactly as in the original: **inside Lunar** 

```
The checkout total shown by shop-api does not match the amount shown in shop-web.
Inspect the API's relevant tests and price-calculation code. Do not edit files or run
commands.
```

```
Explain the current calculation, identify the relevant paths and tests,
```

```
and list what evidence is still missing.
```

4. Open a **second** Ubuntu tab in Windows Terminal and check that the model kept to the request: **Ubuntu (WSL), second tab** 

```
git -C ~/work/shop-api status --short   # still no output
```

**Checkpoint:** Lunar names the files and tests it read and explains the calculation. Check that against the source. `git status` in the second tab is still empty. 



```mermaid
flowchart LR
  You1["You (tab 1)"] --> Lunar["lunar in WSL"]
  Lunar -->|read| Repo["~/work/shop-api"]
  Lunar --> Model["Model provider<br/>(signed in via browser)"]
  You2["You (tab 2): git status"] --> Repo
```

Version 1 · one repository, read-only. The new part is the second Ubuntu tab, which checks the working tree, because Lunar has no approval prompts. 

✘ **Gotcha (WSL-specific):** Lunar's tools run as your Linux user, without approval prompts. In WSL that user can also write to `/mnt/c` (your Windows files) and start Windows programs such as `powershell.exe` . "Use a trusted repository" therefore covers your Windows files too. WSL is not a sandbox. 

## **5. Intermediate: give the API repository clear rules** 

This section keeps the same price-mismatch task but adds three things before Lunar may change code: project rules in `AGENTS.md` (with WSL-specific lines), Linux-only test tools, and a test run you do yourself. 

### **Step 1: write AGENTS.md from inside WSL** 

Create the file from the Ubuntu terminal, so it gets LF line endings. These are the original tutorial's rules plus two WSL lines at the end. 

**Ubuntu (WSL)** 

```
cd ~/work/shop-api
cat >> AGENTS.md <<'EOF'
# Shop API guidance
```

- `Read the relevant tests and code before proposing a change.` 

- `Keep this task within `shop-api` unless I request a cross-repository change.` 

```
- Use the repository's documented test command.
```

- `Do not change API or persistence contracts without a test that demonstrates the change.` 

```
- Run commands only with Linux tools in this WSL distro. Never run `.exe` programs.
- Never read or write paths under `/mnt/`.
EOF
file AGENTS.md          # must not say "with CRLF line terminators"
```

Lunar loads `AGENTS.md` from the directory you start it in, and falls back to `~/.agents/AGENTS.md` only when there is none. In WSL, that fallback is `/home/<you>/.agents/AGENTS.md` , not `C:\Users\ <you>\.agents` . A project `AGENTS.md` replaces the global one instead of merging with it, so copy any global rule you still need into this file. 

### **Step 2: make sure test tools resolve to Linux binaries** 

WSL adds your Windows PATH to the end of the Linux PATH by default. If a tool such as `node` is missing in Ubuntu but installed on Windows, a test command can quietly run the Windows version against Linux paths. Check before Lunar runs anything: 

##### **Ubuntu (WSL)** 

```
env -i HOME="$HOME" TERM=dumb bash -lc 'for t in git python3 node pnpm; do printf "%-8s " "$t";
command -v "$t" || echo MISSING; done'
# runs the check in the same kind of shell Lunar uses
# any path under /mnt/c is a Windows tool: install the Linux version inside Ubuntu
```

Install whatever is missing inside Ubuntu, at the version each repository pins (for example `.pythonversion` , `.nvmrc` or `engines` in `package.json` ). On the test machine, before setup step 5, `git` and `python3` were Linux binaries, `node` and `npm` were missing, and `code` resolved to the Windows VS Code under `/mnt/c` . After step 5, `node` and `pnpm` resolve to mise shims. 

**Should you turn interop off?** There are three options: 

|**Option**|**What it does**|**Cost**|
|---|---|---|
|A. Keep the defaults|Nothing changes|Windows tools can stand in for missing<br>Linux ones without warning|
|B.|Removes Windows folders from the|`code .`needs an alias to its full path, and|
|`appendWindowsPath=false`|Linux PATH. Windows programs still<br>run, but only when called by full path|`/login`can no longer open the browser<br>for you (you open the URL yourself)|
|C.<br>`enabled=false`|Stops WSL from starting any Windows<br>program|Breaks<br>`code .`,<br>`wslview`and<br>`code --`<br>`wait`as an editor.<br>`C:`is still mounted<br>and writable|



**Recommendation: option B.** It fixes the real problem in this tutorial, a test suite that silently uses a Windows tool, and keeps VS Code usable. Option C costs more and still leaves `/mnt/c` open, so it does not isolate Windows either. For real isolation, use a separate distro or a container. To apply B, add these lines to `/etc/wsl.conf` with `sudo` , then run `wsl --shutdown` in PowerShell and reopen Ubuntu: 

```
[interop]
appendWindowsPath=false
```

```
# then, in ~/.bashrc, keep VS Code reachable (adjust the path to your install):
alias code='"/mnt/c/Users/<you>/AppData/Local/Programs/Microsoft VS Code/bin/code"'
```

### **Step 3: ask for the focused fix** 

Start Lunar from the repository root, so it loads this `AGENTS.md` , and send the original prompt with one added line: 

##### **Ubuntu (WSL)** 

```
cd ~/work/shop-api && git add AGENTS.md && git commit -m "Add agent guidance" && lunar
```

##### **inside Lunar** 

```
Continue investigating the checkout-price mismatch in shop-api.
Use the relevant existing test as the behavior contract.
Add or update a focused regression test, make the smallest code change that satisfies it,
and run the test command documented by this repository.
```

```
Run tests only with Linux tools in this WSL distro; if a command takes over a minute, stop and
tell me the command.
```

```
Do not change shop-web, public API behavior, or persistence behavior.
```

```
At the end, report the test command and result, changed paths, and any remaining uncertainty.
```

The added line is there because Lunar stops a shell command after 60 seconds. A full test suite in WSL, especially one that starts a database or builds a frontend, can take longer than that. When it does, run the suite yourself. 

### **Step 4: verify from the second tab** 

##### **Ubuntu (WSL), second tab** 

```
cd ~/work/shop-api
git status --short      # only shop-api paths; no surprise files
git diff --stat
git diff                # read every line; a whole-file diff usually means CRLF
<the repository's documented test command>   # you run it; you read the result
```

**Checkpoint:** you can point to the regression test, the code change and a test result that **you** produced in the second tab. Do not accept a pass that only Lunar reported. 



```mermaid
flowchart LR
  A["AGENTS.md<br/>LF · WSL-only rules"]:::new --> B["Linux tools<br/>no /mnt/c on PATH"]:::new
  B --> C["Checkpoint<br/>git commit"]:::new
  C --> D["lunar run<br/>test + fix · 60 s cap"]
  D --> E["Tab 2: diff + tests<br/>run by you"]:::new
  E -->|pass| F["commit"]
  E -->|"scope breach, CRLF noise or red tests"| G["git restore, re-prompt"]
  G --> D
  classDef new fill:#dbeafe,stroke:#2563eb
```

Version 2 · rules and Linux-only tools come before the run, and your own check in tab 2 comes after it. Blue boxes are new in this step. 

✔ **Best practice:** Start Lunar from the repository root inside `~/work` . Lunar finds its context from the current directory, and in WSL a `cd` into `/mnt/c/…` is easy to make by accident. 

## **6. Advanced: connect the API and web repositories** 

This section adds a stack reference so that Lunar knows about `shop-web` . In WSL, the main rule is that every stack path is a Linux path. This section also corrects the original tutorial's Lua snippet. 

### **Step 1: confirm the layout** 

**Ubuntu (WSL)** 

```
ls -d ~/work/shop-api ~/work/shop-web
# ~/work/
# ├── shop-api/
# └── shop-web/
```

### **Step 2: add the stack to** **`shop-api/.lunar/init.lua`** 

Lunar's config files **return one table** , and `stack` is a field inside it, next to `models` , `providers` and `defaults` . The original tutorial shows `stack = { … }` on its own line. Put it inside the `return { … }` : 

```
-- ~/work/shop-api/.lunar/init.lua
return {
  -- keep any models / providers / defaults already here
  stack = {
    components = {
      api = { location = ".",           notes = "Checkout API and price calculation" },
      web = { location = "../shop-web", notes = "Checkout UI that displays API prices" },
    },
  },
}
```

Lunar resolves a relative project path from the directory that contains `.lunar` , so `../shop-web` means `~/work/shop-web` . Absolute paths and `~/` also work, so `location = "~/work/shop-web"` does the same thing. Never use `C:\…` . A `/mnt/c/…` path works, but it brings back the speed and line-ending problems from section 3. 

This file is project Lua, and Lunar runs it automatically, so read it before you start Lunar in any repository you did not set up. Any `defaults` in it replace your user defaults. An invalid config stops Lunar before its screen opens, so a syntax mistake shows up at once. 

**Tested:** this file, with only `stack` in it and no user config at all, is accepted and Lunar opens. The original tutorial's bare `stack = { … }` (with no `return` ) stops Lunar before its screen opens with: 

```
Could not load Lunar configuration
 File: /home/<you>/work/shop-api/.lunar/init.lua
 Error: init.lua must return a table
```

### **Step 3: reload and check** 

**inside Lunar** 

```
/config      # opens $VISUAL or $EDITOR; save and close to reload
/context     # shows AGENTS.md and the stack
```

On the test machine, `/context` showed: 

```
files  AGENTS.md  8 lines
# Stack
- api: `/home/seanr/work/shop-api` — Checkout API and price calculation
- web: `/home/seanr/work/shop-api/../shop-web` — Checkout UI that displays API prices
```

Lunar keeps the `..` in the path instead of cleaning it up. That is fine: it still points at `~/work/shop-web` . What you must not see is `/mnt/c` or a Windows path. 

### **Step 4: give shop-web its own Linux toolchain** 

Before Lunar compares the two sides, make sure `shop-web` can run its tests inside WSL. A web repository usually needs Node.js, which was not installed in Ubuntu on the machine checked. 

**Ubuntu (WSL)** 

```
cd ~/work/shop-web
echo 26 > .node-version            # or keep the repo's own .nvmrc / .node-version
env -i HOME="$HOME" TERM=dumb bash -lc 'cd ~/work/shop-web && node --version && pnpm install &&
pnpm test'
# install node_modules from inside WSL; never reuse a node_modules built on Windows
```

On the test machine this printed `v26.15.0` and `pass 1, fail 0` for the sample `shop-web` . 

### **Step 5: trace the mismatch across both repositories** 

**inside Lunar** 

```
Compare the checkout amount produced by shop-api with the amount displayed by shop-web.
Inspect only the relevant calculation, formatting code, and tests in those two repositories.
Do not edit files or run commands. Report the exact paths, the amount each side expects,
and the tests that would prove the behavior.
```

If the evidence supports a change in both repositories, ask for it, then review and test each repository separately in tab 2: 

##### **Ubuntu (WSL), second tab** 

```
for r in shop-api shop-web; do echo "== $r"; git -C ~/work/$r status --short; git -C ~/work/$r
diff --stat; done
```

```
# then run each repository's documented test command from inside that repository
```

**Checkpoint:** `/context` lists both components with `/home/…` paths (a `..` in the web path is normal), Lunar cites files from both repositories, and you have run both test suites yourself. 



```mermaid
flowchart TB
  subgraph WSL["WSL 2 · Ubuntu-26.04 · ~/work"]
    subgraph API["shop-api ( . )"]
      Rules["AGENTS.md<br/>scope + WSL rules"]
      Code["price calculation + tests"]
    end
    subgraph Web["shop-web ( ../shop-web )"]
      WCode["display + tests<br/>node via mise shims"]
    end
    Lunar["lunar"] --> API
    Init[".lunar/init.lua<br/>return { stack = … }"] -->|"stack: names + notes only"| Web
    Lunar --> Init
  end
```

Version 3 · the stack only tells Lunar where `shop-web` is. It does not load the files or grant access. Both repositories sit side by side in the Linux file system, so `../shop-web` resolves correctly. 

✘ **Gotcha:** The stack does not check paths. A typo, or a repository that is only on `C:` , shows up only as a wrong or missing path in `/context` . Check it there before you ask Lunar to compare anything. 

## **7. WSL troubleshooting** 

This section matches the WSL problems you are most likely to hit in this tutorial with their cause and fix. 

|**What you see**|**Likely cause**|**Fix**|
|---|---|---|
|`cargo: command not`<br>`found`right after rustup|The current shell has not loaded Cargo's<br>env|`source "$HOME/.cargo/env"`or open a<br>new tab|
|`linker 'cc' not`<br>`found`during<br>`cargo`<br>`install`|No C toolchain in Ubuntu|`sudo apt install -y build-`<br>`essential pkg-config`|
|`command -v cargo`or<br>`npm`prints<br>`/mnt/c/…`|A Windows tool reached through the<br>appended Windows PATH|Install the Linux version in Ubuntu;<br>consider<br>`appendWindowsPath=false`<br>(section 5)|
|`/config`fails or opens<br>nothing|`EDITOR`and<br>`VISUAL`are unset|`export EDITOR=nano`in<br>`~/.bashrc`|
|`/login`opens no<br>browser|No<br>`Windows/System32`on the PATH<br>(<br>`appendWindowsPath=false`) or interop<br>off|Open the URL Lunar prints in a Windows<br>browser and type the code|
|Every line of a file shows<br>as changed in<br>`git diff`|CRLF line endings, from a Windows editor<br>or a Windows-git checkout|`core.autocrlf input`, clone inside<br>WSL, edit through VS Code's WSL mode|
|Lunar does not follow<br>`AGENTS.md`|Started outside the repository root, or in a<br>`/mnt/c`copy|`cd ~/work/shop-api`before<br>`lunar`|
|`/context`shows a<br>wrong<br>`web`path|`shop-web`is not a sibling of<br>`shop-api`in<br>`~/work`|Move or clone it there, or use<br>`location`<br>`= "~/work/shop-web"`|
|Test command cut off<br>after a minute|Lunar's 60-second shell timeout|Run the suite yourself in tab 2 and paste<br>only the failure back|
|`git status`is very slow|Repository under<br>`/mnt/c`|Clone into<br>`~/work`|
|`Author identity`<br>`unknown`on<br>`git`<br>`commit`|WSL git has no name or email yet|`git config --global user.name …`<br>and<br>`user.email …`|
|`Error: init.lua must`<br>`return a table`|Bare<br>`stack = { … }`, as in the original<br>tutorial|Wrap it:<br>`return { stack = { … } }`|
|`node`works in your<br>terminal but the agent<br>gets "command not<br>found"|Node set up only in<br>`~/.bashrc`; Lunar's<br>`bash -lc`skips it|Put<br>`mise activate bash --shims`in<br>`~/.profile`(setup step 5)|



## **8. Dos and don'ts** 

This section sums up the tutorial as rules you can check before and during a session. 

- ✅ Run Lunar, git and every test tool in the same Ubuntu distro, from an Ubuntu terminal. 

- ✅ Keep `shop-api` and `shop-web` side by side in `~/work` in the Linux file system, cloned with WSL's git. 

- ✅ Set `core.autocrlf input` and check that `git ls-files --eol` shows no `w/crlf` files before you start. 

- ✅ Install rustup and `build-essential` inside Ubuntu, and check that `command -v cargo` and `command -v lunar` print `/home/…` paths. 

- ✅ Set your git name and email inside WSL before the first commit. 

- ✅ Set `EDITOR` (or `VISUAL` ) before you use `/config` . 

- ✅ Install Node and pnpm with mise, and put its `--shims` line in `~/.profile` ; check with `env -i HOME="$HOME" bash -lc 'command -v node'` . 

- ✅ Keep a second Ubuntu tab open for `git status` , `git diff` and the test commands you run yourself. 

- ✅ Write `AGENTS.md` from WSL, and add rules against `.exe` programs and `/mnt/` paths. 

- ✅ Put `stack` inside the `return { … }` table and use only Linux paths; check it with `/context` . 

- ✅ Record the Lunar commit you built ( `cargo install --list` ) and rebuild that commit with `--rev` if `main` breaks. 

- ❌ Don't run Lunar from PowerShell, cmd or Git Bash, or in a repository under `/mnt/c` . 

- ❌ Don't build Lunar with a Windows `cargo.exe` reached through interop. 

- ❌ Don't let tests run with Windows `node` , `npm` or `python` through the appended Windows PATH. 

- ❌ Don't reuse a `node_modules` or `.venv` built on Windows inside WSL. 

- ❌ Don't set up tools the agent needs only in `~/.bashrc` ; Lunar's `bash -lc` never reads it. 

- ❌ Don't start new setups on Volta; its README says it is unmaintained. 

- ❌ Don't treat WSL as a sandbox: Lunar can reach `/mnt/c` and Windows programs without asking. 

- ❌ Don't edit repository files with a Windows editor through `\\wsl$` unless it keeps LF line endings. 

- ❌ Don't accept "tests pass" from Lunar; run each repository's tests yourself. 

- ❌ Don't use the Claude Pro or Max sign-in with Lunar before you check Anthropic's current policy. Lunar's README warns that it may break the policy and risk a ban. 

## **9. Versions and sources** 

This section lists each component this tutorial depends on, the version found on 2026-12-18, and the command that shows your own version. 

|**Component**|**Version tested, 2026-12-18**|**Check with**|
|---|---|---|
|Lunar|`0.1.0`built from<br>`main`at<br>`60c387c9`(2026-11-<br>05); 2024 edition; no tagged releases|`cargo install --list`|
|Rust|1.100.1 stable from rustup (<br>`rustc 1.100.1`<br>`(20ddd0171 2026-11-25)`); 1.85 or newer is<br>needed for the 2024 edition|`rustc --version`|
|WSL|WSL 2; kernel<br>`6.18.58.1-microsoft-`<br>`standard-WSL2`on the checked machine|`wsl --version`(PowerShell)|
|Ubuntu|26.04.1 LTS, systemd on|`lsb_release -a`|
|git|Ubuntu's package (<br>`/usr/bin/git`)|`git --version`|
|build-essential,<br>pkg-config|Ubuntu 26.04 packages, installed with<br>`sudo apt`|`cc --version`|
|mise|2026.12.10 (from<br>`mise.run`; 2026.12.12 was the<br>newest GitHub release that day)|`mise --version`|
|Node.js|26.15.0, the 26 LTS line (Lithium), through mise.<br>nodejs.org listed 26.15.1 on 2026-12-17; mise had<br>not picked it up yet|`node --version`|
|pnpm|12.30.1, through mise|`pnpm --version`|
|webbrowser<br>crate|1.2.4 (Lunar's browser opener)|`~/.cargo/registry/src/*/webbrowser-`<br>`*`|
|Other test<br>toolchains|Whatever each repository pins; install them inside<br>WSL|`command -v`plus each tool's<br>`--version`|



**Sources:** the Lunar <u>[README,](https://github.com/gszr/lunar) [configuration,](https://github.com/gszr/lunar/blob/main/docs/configuration.md) <u>[models and subscriptions,](https://github.com/gszr/lunar/blob/main/docs/models.md) [context and skills,](https://github.com/gszr/lunar/blob/main/docs/context.md) <u>[stack](https://github.com/gszr/lunar/blob/main/docs/stacks.md) [references,](https://github.com/gszr/lunar/blob/main/docs/stacks.md) <u>[coding tools,](https://github.com/gszr/lunar/blob/main/docs/tools.md) [Cargo.toml](https://github.com/gszr/lunar/blob/main/Cargo.toml) [and commit history, all read on 2026-12-18; the companion](https://github.com/gszr/lunar/commits/main/) `setup/lunar-wsl-guide.pdf` ; the `wsl.conf` interop settings ( `enabled` , `appendWindowsPath` ) are standard WSL options, described from experience and not re-read for this tutorial; the mise, fnm, Volta, pnpm, Corepack and Node.js release pages and READMEs, read on 2026-12-18; and Lunar's own source at `60c387c9` ( `src/tools.rs` for `bash -lc` , `src/auth/openai.rs` for the device code). 

**How sure this is.** Every shell step was run on the test machine (section 10). Lunar was built and started, and `/context` was run in its screen. Not run: `/login` and the three prompts, because they need a signed-in model and a person at the keyboard. The sign-in flow and the shell tool's `bash -lc` come from Lunar's source, not from a live run. 

## **10. Test log** 

This section records what was run on 2026-12-18, so you can see which claims are tested. The sample repositories were bare git repos in `~/lunar-tutorial-fixtures` : a Python `shop-api` that rounds tax on each line, and a JavaScript `shop-web` that rounds once on the subtotal. For 3 × $1.99 + 1 × $0.05, the API charges **$6.51** and the web page shows **$6.52** . 

|**Step**|**Result**|
|---|---|
|3.1 shell checks|✅<br>`/home/seanr`; kernel<br>`6.18.58.1-microsoft-standard-WSL2`|
|3.2 clone into<br>`~/work`,<br>`autocrlf`<br>`input`, CRLF check|✅clean status, no<br>`w/crlf`files|
|3.3 Rust and Lunar|❌first try: no<br>`cc`,<br>`sudo`needed for<br>`build-essential`.✅after that:<br>built in about 40 s,<br>`lunar --help`works|
|3.4<br>`EDITOR=nano`|✅set in interactive shells|
|3.5 mise, Node, pnpm|✅<br>`bash -lc`in a clean environment finds the shims;<br>`v26.15.0`,<br>`12.30.1`|
|5.1<br>`AGENTS.md`from WSL|✅<br>`ASCII text`(LF)|
|5.3<br>`git commit`|❌"Author identity unknown" until the git name and email were set (now<br>in step 3.2).✅after|
|shop-api test command|✅<br>`python3 -m unittest discover -v`: 2 tests OK|
|6.2<br>`return { stack = … }`|✅accepted; the original bare form fails with "init.lua must return a table"|
|6.3<br>`/context`|✅<br>`AGENTS.md`loaded; both stack paths under<br>`/home`|
|6.4 shop-web<br>`pnpm test`|✅pass 1, fail 0|
|`/login`and the three prompts|⏳not run (needs a signed-in model)|




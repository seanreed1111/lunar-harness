# Decision log

One entry per real choice: choosing between options, overriding the agent, rejecting a diff,
rewriting a prompt, or something you could not verify. Reference the entry id in the commit message.

Entry template:

```markdown
## D-000 · HH:MM · <short title>

Context: <what forced a choice>
Options:
- (a) ...
- (b) ...
Chose: <option>, because <reason>.
Agent's part: <what Lunar proposed or did; "none" if this was yours alone>
Evidence: <test id, commit, or trace line>
```

---

## D-001 · HH:MM · Configuration confirmed

Context: the practice brief names the model; the harness and Lunar must use it.
Options:
- (a) `mistral-medium-3-5` (default in `~/.lunar/control/init.lua`)
- (b) another model from `/model`
Chose: (a), because the practice brief names it.
Agent's part: none.
Evidence: `/model` shows medium on provider mistral; `/request slim` shows `"model": "mistral-medium-3-5"`;
Lunar build `<commit from cargo install --list>`.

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

Context: the brief names the model; the tool and Lunar must use it.
Options:
- (a) `mistral-medium-3-5` (default in `~/.lunar/control/init.lua`)
- (b) another model from `/model`
Chose: (a), because the brief names it.
Agent's part: none.
Evidence: `/model` shows medium on provider mistral; `/request slim` shows `"model": "mistral-medium-3-5"`;
Lunar build `<commit from cargo install --list>`.

## D-002 · HH:MM · Build bottom-up: citations first, the model last

Context: twelve slices; the order decides what each slice can be tested against.
Options:
- (a) Model first: get a demo answering questions early, then harden it.
- (b) Bottom-up: contracts and the answer key, then each deterministic layer (formulas, units, tables,
  index, tools), then the validator, then the model client and request path.
Chose: (b). Each slice is tested against layers that are already proven, so a failure points at the
slice in front of you. The tools answer all 15 answer-key cases before any model code exists (slice 6),
so later model failures can only be routing or wording, never wrong numbers.
Agent's part: none.
Evidence: each slice passes on its own with only earlier modules present; `test_every_answer_key_case_is_answered_by_the_tools`.

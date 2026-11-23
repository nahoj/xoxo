# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `project/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives" (one home per kind of fact; on a conflict, report, don't pick). Nothing waits for you by default; an agent's choice stands until revisited.
- M24 "one home per fact" is the plan in `project/TASKS.md`. Done in this session, not committed: T24.1–T24.4.
  - T24.1: the tags are gone from `docs/` and the generated xonsh page; `gen_docs --pending` is gone. The `[open]` sections now state the current behaviour; their options are in TASKS.md "Choices to revisit" (67, 85, 88, 135, 137, 138, 142, 143, 144) and in the decisions.
  - Also: 19 indented code blocks of `docs/language.md` that `tools/unwrap_md.py` had joined (again) are restored.
  - T24.2: `project/architecture/decisions.md` is 145 numbered entries, readable without rendering. "Confirm" became "By: the PO / an agent". New entries add "Options:".
  - T24.3: `docs/glossary.md`, a first draft: please read it, the terms then name things in code, tests and docs.
  - T24.4: `tools/test.py` runs `tests/test_layers.py` first and stops if it fails (`XOXO_TEST_NO_ARCH=1` skips that step).
- M23's fixes (T23.0a–c) are done and still not reviewed.

## What I need from you

- A look at `docs/glossary.md` and at the M24 tasks (T24.5–T24.10) before a session starts on them. T24.5 asks you to look at the first `.xo` case file before the rest is converted.

## Resuming (for agents)

- Next: T24.5, then T24.6–T24.10 in order, one new session each (T24.7 in 2–3). T24.9 updates `.claude/workflows/xoxo-milestones.js`: until then, do not run that workflow; its prompts still describe the old process (Confirm values, `--pending`, ARCHITECTURE as the reference).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `project/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives" (one home per kind of fact; on a conflict, report, don't pick). Nothing waits for you by default; an agent's choice stands until revisited.
- M24 "one home per fact" is the plan in `project/TASKS.md`. T24.1–T24.4 are done (commit 8f173f0).
  - T24.1: the tags are gone from `docs/` and the generated xonsh page; `gen_docs --pending` is gone. The `[open]` sections now state the current behaviour.
  - Also: 19 indented code blocks of `docs/language.md` that `tools/unwrap_md.py` had joined (again) are restored.
  - T24.2: `project/architecture/decisions.md` is 145 numbered entries, readable without rendering. "Confirm" became "By: the PO / an agent". New entries add "Options:".
  - T24.3: `docs/glossary.md`, a first draft: please read it, the terms then name things in code, tests and docs.
  - T24.4: `tools/test.py` runs `tests/test_layers.py` first and stops if it fails (`XOXO_TEST_NO_ARCH=1` skips that step).
- M23 reviewed (2026-11-23), accepted. T23.0a–c meet their criteria (the 50-run measurement of T23.0c is in its commit; no failure). One finding, fixed in the review: since T23.0b, `$PWD = "/x"` lasts only until the next read (`echo $PWD` prints the real directory; bash prints `/x`). The docs and A§10.6 said the assignment "wins", and its row could not fail. Now: rows that read `$PWD` again, the `cd` docs and decision 143 say so, with option (c) (sync only when the cwd changed since the last sync, as bash). Yours if you care; the interim stands otherwise.

## What I need from you

- A look at `docs/glossary.md` and at the M24 tasks (T24.5–T24.10) before a session starts on them. T24.5 asks you to look at the first `.xo` case file before the rest is converted.

## Resuming (for agents)

- Next: T24.5, then T24.6–T24.10 in order, one new session each (T24.7 in 2–3). T24.9 updates `.claude/workflows/xoxo-milestones.js`: until then, do not run that workflow; its prompts still describe the old process (Confirm values, `--pending`, ARCHITECTURE as the reference).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

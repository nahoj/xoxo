# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `project/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives" (one home per fact; on a conflict, report, don't pick). Nothing waits for you by default; an agent's choice stands until revisited.
- M24 "one home per fact" is done, reviewed by Opus, fixes in. Left: T24.9 (marked SKIP FOR NOW, yours: the milestones workflow still describes the old process) and T24.10 (examples in `docs/language.md`, `interactive.md`, `config.md`, each run; your reading pending).
- M25 is done, reviewed by Opus, fixes in (`M25 review: fixes`):
  - T25.1: xonsh's colour style built on first use (about 13 ms off start-up).
  - T25.2: variable patterns (`runtime/xonsh_env.py`, decision 151): `Env()` 15 -> 1.3 ms, first prompt about 250 -> 240 ms. Expected gain about 50 ms, measured about 15 ms, about 4% of start-up: say if that is worth the patch (it is removed when xonsh fixes it upstream; the proposal is in "Later").
  - T25.3: p-strings (decision 152): `p"…"` is a `pathlib.Path` through xonsh's `expand_path`; `os.p"x"` is an error; `case p"x":` is not a pattern (documented).
- M23 reviewed, accepted.

## What I need from you

- p-strings (decision 152), your choice. `$` and `~` in a p-string follow xonsh's `expand_path`, not xoxo's word rules: `${NAME}` and an unset `$NAME` stay as typed. Options: (a) xonsh's expansion (interim, "like strings.rst"); (b) xoxo's word rules (`$NAME`, `${NAME}`, unset is an error, `~` as in a word), which changes only `semantics.path` and the docs. With (a), `p"~/a"` uses the process HOME (`os.path.expanduser`) while a word's `~` uses `$HOME`: after `$HOME = "/foo"`, `echo ~/a` and `p"~/a"` differ (xonsh gives the old home for both). Documented in "Path strings" and decision 152; behaviour unchanged.
- Decision 143 (`$PWD = "/x"` lasts only until the next read; option (c): sync only when the cwd changed since the last sync, as bash) and 144 (`$?` after a Python statement) are "Interim" while the docs state them as settled: confirm or pick another option.
- Decision 150 (a `Job` is not awaitable; alternative: a "not implemented yet" diagnostic).
- Decision 151's value (see above).
- Reading T24.10's examples, `docs/glossary.md`, and `project/ARCHITECTURE.md` (the cut is an agent's choice: say if something you need is gone).

## Resuming (for agents)

- Next: a new milestone, planned from `project/TASKS.md` "Later" or the PO's request. Do not run `.claude/workflows/xoxo-milestones.js` until T24.9 updates it.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `project/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives" (one home per kind of fact; on a conflict, report, don't pick). Nothing waits for you by default; an agent's choice stands until revisited.
- M24 "one home per fact" is the plan in `project/TASKS.md`. T24.1–T24.4 are done (commit 8f173f0).
  - T24.1: the tags are gone from `docs/` and the generated xonsh page; `gen_docs --pending` is gone. The `[open]` sections now state the current behaviour.
  - Also: 19 indented code blocks of `docs/language.md` that `tools/unwrap_md.py` had joined (again) are restored.
  - T24.2: `project/architecture/decisions.md` is 145 numbered entries, readable without rendering. "Confirm" became "By: the PO / an agent". New entries add "Options:".
  - T24.3: `docs/glossary.md`, a first draft: please read it, the terms then name things in code, tests and docs.
  - T24.4: `tools/test.py` runs `tests/test_layers.py` first and stops if it fails (`XOXO_TEST_NO_ARCH=1` skips that step).
- T24.5 (with the PO, 2026-11-23): `GOLDEN` and `COMMANDS` are now 7 case files, `tests/cases/*.xo` (format: `tests/xocases.py`; decision 146). The expected lowering is Python code after `#=`, compared as an AST, so it is highlighted and laid out freely (long ones re-laid by Haiku). 6434 tests before and after. `tests/cases.py` → `tests/programs.py` (inputs without expectations). The other tables (`LISTS`, `GROUPS`, `ERRORS`, `QUOTING`, `BRACE_RUNS`…) are still Python: a later task if wanted.
- T24.6 (2026-11-24): `runtime/semantics.py` defines each form (`run`, `start`, `feed`, `capture`, `result`, `subshell`, `block`, `check`, `text`, `display`) over `destination`/`subshell`/`TempFiles`; plumbing is in `runtime/pipeline.py`; `Ops` delegates. No behaviour change. SPEC §12–13 can go in T24.7; A§10.1–10.3 shrink in T24.8.
- T24.7 (a–c, 2026-11-24) done and ticked: `project/SPEC.md` is deleted. §1–10 are `docs/language_reference.md` (§6–10: The Python side, Where things end, Conversions, Evaluation details, Lines, comments, continuation). §11 is a position table in `docs/interactive.md` ("What each position offers", rows already in `tests/completion/contexts.py`); §12–13 are `runtime/semantics.py`; §13.1 is `docs/language_reference.md`, Aliases (rows already in `tests/cases/aliases.xo`); §14–15 are decision 150 (what the language leaves out, `OPEN-x` settled in decisions 8–19) and `tests/programs.py` (`SPEC_14`/`SPEC_12` renamed `EXAMPLES`/`FORMS`). About 45 case rows were added in 7a/7b. Decisions 147–150. Citations of S§ are gone from src, tests, docs; ARCHITECTURE.md (T24.8) and `.claude/workflows/xoxo-milestones.js` (T24.9, still tells agents to write in SPEC.md) still cite it.
- Spec and code disagreed three times, the code and decisions won (the third: SPEC §13's `await job`, never built): SPEC §6.3 specified arrow lambdas (decision 39: not built, the reference says so; the Model line no longer lists them); SPEC §6.2 said `f <| g <| x` is `(f <| g) <| x` (decision 12 and the code: chained `<|` is an error).
- M25 planned (2026-11-24, your request): two start-up wins found by measuring the REPL's start (about 300 ms to the first prompt): xonsh's colour style built on first use (about 14 ms), xonsh's variable patterns not scanned for every variable (about 50 ms). The dataclasses stay.
- M23 reviewed (2026-11-23), accepted. T23.0a–c meet their criteria (the 50-run measurement of T23.0c is in its commit; no failure). One finding, fixed in the review: since T23.0b, `$PWD = "/x"` lasts only until the next read (`echo $PWD` prints the real directory; bash prints `/x`). The docs and A§10.6 said the assignment "wins", and its row could not fail. Now: rows that read `$PWD` again, the `cd` docs and decision 143 say so, with option (c) (sync only when the cwd changed since the last sync, as bash). Yours if you care; the interim stands otherwise.

## What I need from you

- A look at `docs/glossary.md` and at the M24 tasks (T24.8–T24.10) before a session starts on them.

## Resuming (for agents)

- Next: T24.8–T24.10 in order, one new session each. T24.9 updates `.claude/workflows/xoxo-milestones.js`: until then, do not run that workflow; its prompts still describe the old process (Confirm values, `--pending`, ARCHITECTURE as the reference).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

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
- T24.7a, T24.7b (2026-11-24): SPEC §1–10 are `docs/language_reference.md` (§6–10 added as: The Python side, Where things end, Conversions, Evaluation details, Lines, comments, continuation), without status lines, `OPEN-x` tags and dates. Their citations in src, tests and docs point there ("language reference, <section>"); about 45 case rows were added to `tests/cases/` (value pipes, `$?`, the session object, conversions, failures, continuation). Decisions 147–149 (the `it` placeholder, syntax not taken from Coconut and xonsh, `$?` as a `Result`) hold the reasons; decision 39 gives the arrow lambdas' syntax. SPEC.md now starts at §11; T24.7c (§11–15, with §12–13 replaced by `runtime/semantics.py`) remains; T24.7 is not ticked. Citations of SPEC §11+ and the ones in ARCHITECTURE.md (T24.8) are untouched.
- Spec and code disagreed twice, the code and decisions won: SPEC §6.3 specified arrow lambdas (decision 39: not built, the reference says so; the Model line no longer lists them); SPEC §6.2 said `f <| g <| x` is `(f <| g) <| x` (decision 12 and the code: chained `<|` is an error).
- M25 planned (2026-11-24, your request): two start-up wins found by measuring the REPL's start (about 300 ms to the first prompt): xonsh's colour style built on first use (about 14 ms), xonsh's variable patterns not scanned for every variable (about 50 ms). The dataclasses stay.
- M23 reviewed (2026-11-23), accepted. T23.0a–c meet their criteria (the 50-run measurement of T23.0c is in its commit; no failure). One finding, fixed in the review: since T23.0b, `$PWD = "/x"` lasts only until the next read (`echo $PWD` prints the real directory; bash prints `/x`). The docs and A§10.6 said the assignment "wins", and its row could not fail. Now: rows that read `$PWD` again, the `cd` docs and decision 143 say so, with option (c) (sync only when the cwd changed since the last sync, as bash). Yours if you care; the interim stands otherwise.

## What I need from you

- A look at `docs/glossary.md` and at the M24 tasks (T24.6–T24.10) before a session starts on them.

## Resuming (for agents)

- Next: T24.7–T24.10 in order, one new session each (T24.7 in 2–3). T24.9 updates `.claude/workflows/xoxo-milestones.js`: until then, do not run that workflow; its prompts still describe the old process (Confirm values, `--pending`, ARCHITECTURE as the reference).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

# Where we are

Updated 2026-11-16 night (M5 review). Short orientation for the author; details live in the files below.

## Read in this order

1. This file.
2. `ARCHITECTURE.md` §17 (decision table): every interim choice made by agents, with a
   "Confirm" column. §18 is the MVP in/out list.
3. `TASKS.md`: milestone table at the top; ticked boxes show progress. Each milestone's
   review fixes are the first task of the next one (T3.0, T4.0, T5.0…).
4. Background, only if needed: `NOTES/2026-11-16_spec-review-fable.md`,
   `NOTES/2026-11-16_completion-study.md`, `NOTES/2026-11-16_oils-runtime-study.md`.

## Progress

| Milestone | State |
|---|---|
| M1 Walking skeleton | done, reviewed |
| M2 Scanner, input status, completion contexts | done, reviewed |
| M3 Unix words, redirections, stdin values | done, reviewed |
| M4 Completion engine | done, reviewed (fixes in T5.0) |
| M5 Python side | done, reviewed (fixes in T6.0); 3.12 and 3.13 checked |
| M6 Chains and semantics | **paused by the author after T6.3** (T6.0–T6.3 done, not yet reviewed; T6.4–T6.10 not started) |
| M7 Shell complete | outline (history and Tab decisions recorded) |

Process: one Sonnet session per milestone (one commit per task), then one Opus review
that updates ARCHITECTURE.md/TASKS.md, writes the fixes as the next milestone's first
task, and details the next milestone.

## Resuming M6

- The M6 review covers T6.0–T6.3 together with the rest of M6.
- Ready for T6.4 (groups): `ULowering.ulist(node, *, checked)`, `abi.SUBSHELL`, `Ops.subshell`.
- Operand `PRegion`s are single-hole pipelines; T6.5 extends them for value pipes.
- Each remaining task removes only its own row of the parser's `_NOT_IMPLEMENTED`
  table (GROUP_OPEN, CAPTURE, VPIPE, LPIPE, UPIPE, AMP), and adds its SPEC §14 lines to
  `LOWERED_IN_M6`.
- Open from T6.0–T6.3, for the reviewer:
  - subshell env snapshot still ≈7 ms per `$(…)`, because xonsh's `EnvPath.__eq__`
    expands every path when the env is compared at restore;
  - a last operand `! p` is never checked, like bash `set -e`;
  - `&& a` at statement start reports "`&`: not implemented yet" instead of
    "missing command" (revisit in T6.9);
  - one flaky `-m perf` run during T6.2, which passed on a re-run.
- Run the 3.12 suite at the end of each task.

## Decisions waiting for the author

All in ARCHITECTURE.md §17; the ones that matter most:

- **7** `&&`/`||`: only the last operand may be Python (`make && @ notify()`).
- **8** `&` only on a single pipeline (not `a && b &`, not `( … ) &`).
- **13** `?>` out of the MVP until the operator spelling pass (`make >?> .out` truncates a
  file with one missing space; the review counted 8 constructs that change meaning with
  one space).
- **18** OPEN-8 failure rules (when a failing command raises).
- **20** `and as in is or` no longer start Python at statement start.
- **3** output destination via fd swap (`dup2`) rather than §12's ContextVar.
- **46** redirections xonsh cannot run (`a 1>&2 | b`, `a > f | b`) are compile errors
  until xoxo has its own runtime.
- Lighter: 6, 14, 15, 22, 24, 28, 32, 34, 36, 41, 44, 45, 47; new with the M5 review:
  **49** a script stopped by a failed command exits with that command's status (bash
  `set -e`); **50** group redirections follow bash's order, while a command's follow
  xonsh's (decision 28) until xoxo has its own runtime.

From the xonsh comparison (2026-11-17): **51** `CommandError` subclasses
`CalledProcessError`, **52** xonsh forms reserved (both specified, not implemented);
the rest is in `NOTES/2026-11-17_xonsh-alignment.md` (decision 41 recommended).

Also open: `MODULE` root frame vs reusing `P_REGION` (M1 review); `xoxo -c`/script on ^C
(exit 130 vs traceback, M7); `$?` after an error reported at the prompt (M7).

## Decided by the author (2026-11-16)

- Runtime: xonsh. Oils studied, not adopted. Async/await for jobs not required.
- Completion speed is a requirement; execution speed is secondary.
- Python globs and splitting `$()` output: out of the MVP, sugar later.
- Tab on an empty command name: ask first, like bash's "Display all N possibilities?"
  (decision 48, M7).
- History: the author uses atuin. Use what prompt_toolkit does by default (`FileHistory`,
  auto-suggest, its search); nothing beyond that (decision 5, M7).

## Known limits worth trying by hand

`cd \~/⇥` in a dir containing `~/`; `l⇥` at the first prompt; `vim $HOME/.con⇥`; `./⇥`;
`git checkout ⇥`; `ls my⇥` with a `my dir` folder; `ls nosuch/⇥` (lone marker not shown,
M7); `@ import o⇥`. xonsh costs about 28 ms per command (scripts in loops are slow).

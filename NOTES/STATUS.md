# Where we are

Updated 2026-11-18 (M8 reviewed: accepted with fixes; resume at **T9.0a**, the fixes,
for a Sonnet implementer, and **T9.1**, the M9 design, for an Opus session of its own,
in parallel). Short orientation for the author; details live in the files below.

## Read in this order

1. This file.
2. `ARCHITECTURE.md` §17 (decision table): every interim choice made by agents, with a
   "Confirm" column. §18 is the MVP in/out list and what came after it.
3. `TASKS.md`: milestone table at the top; ticked boxes show progress. Each milestone's
   review fixes are the first task of the next one (T3.0, … T8.0a–d, T9.0a–c). The M8
   review's outcome is at the end of M8.
4. `XONSH.md`: every user-visible difference from xonsh.
5. Background, only if needed: `NOTES/2026-11-19_jedi-measurement.md`,
   `NOTES/2026-11-16_completion-study.md`, `NOTES/2026-11-16_spec-review-fable.md`,
   `NOTES/2026-11-17_xonsh-alignment-2.md`.

## Progress

**Since you left:**

1. M8 is done and reviewed: colours as you type, jedi after `f(x).`, smart case.
2. Accepted with fixes T9.0a–c (`os.…().⇥` empty, P2 holes, GC on 3.12, ^D during the warm-up (not a hang: a harness race, T9.0c), …).
3. To confirm: **85** (jedi gets no live object, now measured). New: **88**, **84**.
4. Suite and seeds pass on 3.14 and 3.12; `-m perf`: 2 F2 rows fail on 3.12 (T9.0c).
5. Next: T9.0a–c (Sonnet) with T9.1, M9's design (Opus), which stops for you.

| Milestone | State |
|---|---|
| M1 Walking skeleton | done, reviewed |
| M2 Scanner, input status, completion contexts | done, reviewed |
| M3 Unix words, redirections, stdin values | done, reviewed |
| M4 Completion engine | done, reviewed (fixes in T5.0) |
| M5 Python side | done, reviewed (fixes in T6.0); 3.12 and 3.13 checked |
| M6 Chains and semantics | done, reviewed (fixes in T7.0a–b); 3.12 checked |
| M7 Shell complete | done, reviewed (fixes in T8.0a–d); **MVP complete** |
| M8 Highlighting and Python inference | done, reviewed 2026-11-18: accepted with fixes (T9.0a–c); 3.12 checked (two F2 perf rows fail there until T9.0c) |
| M9 One-line nested blocks | T9.0a–c detailed; T9.1 (design, Opus) next, stops for the author; T9.2+ detailed by T9.1's session |

## Process

- One Sonnet implementer session per milestone, one commit per task.
- The orchestrator (Opus) settles the design gaps the implementer reports, records them
  in ARCHITECTURE.md §17 marked "to confirm", and stops for the author only for a
  language (SPEC) change or a large gap.
- One Opus review per milestone: it checks the work, writes the next milestone's first
  task (the fixes) and details the next milestone. M9 differs: its design task T9.1 is
  an Opus session of its own, which details T9.2 and later after the author's answer.
- Post-MVP milestones follow the author's priorities: syntax highlighting, jedi-based
  completion (both M8), Coconut-like one-line nested blocks (M9), then polish.

## Resuming

- T9.0a: frozen modules for jedi, identity-only checks, a wrapper of jedi's one import
  function (decision 85), `jedi>=0.19,<0.21`. T9.0b: highlighting keeps one reading per
  statement (decision 90). T9.0c: `-m perf` back near 20 s, `gc.freeze()` after
  jedi's warm-up (decision 88's interim), ^C in a script's first
  half second, the ^D hang, `cd -` before any `cd`, tidying.
- T9.1 (Opus, no code): `TASKS.md` says what to read and decide, including what M8's
  highlighting and jedi shadow must do after a header colon.
- Never run anything against the real HOME: manual runs use temp `HOME`/`XDG_*`/`TMPDIR`
  (`tests/e2e/README.md`, Setup); the suite checks the real `~/.local/state/xoxo`,
  `~/.config/xoxo`, `~/.cache/xoxo` at the end of each run.
- `-m perf` before a commit that touches a budgeted path and at a milestone's end; the
  3.12 suite at the end of each task; seeds 1–6 after a scanner change.

## For the author to check by hand

- Scenario 11 of `tests/e2e/README.md` in a real terminal: the completion markers in the
  bottom toolbar (decision 79). agent-tui cannot draw ptk's toolbar.
- The colours on your own terminal (decision 84): `ls -la | grep py`, `x = $(ls) |> len
  # c`, `echo "a $HOME" e> f`. The review computed the contrast with xterm, Tango,
  Solarized and VS Code palettes (A§12.1); blue operators on dark, comments on Solarized
  Dark and yellow strings on light xterm are the weak spots.

## Decisions waiting for the author

All in ARCHITECTURE.md §17; the ones that matter most:

- **7** `&&`/`||`: only the last operand may be Python (`make && @ notify()`).
- **8** `&` only on a single pipeline (not `a && b &`, not `( … ) &`).
- **18** OPEN-8 failure rules (when a failing command raises).
- **20** `and as in is or` no longer start Python at statement start.
- **3** output destination via fd swap (`dup2`) rather than §12's ContextVar.
- **46** redirections xonsh cannot run (`a 1>&2 | b`, `a > f | b`) are compile errors
  (xonsh refuses them; not planned).
- Lighter: 6, 14, 15, 22, 24, 28, 32, 34, 36, 44, 45, 47, 49 (a script stopped by a
  failed command exits with its status), 50 (group redirections in bash's order), 51
  (`CommandError` subclasses `CalledProcessError`), 52 (xonsh forms reserved).

From the M6 review:

- **67** `$?` after an error reported at the prompt. Interim: a run-time error other
  than a failed command sets `$?` to `<returncode=1>`; a failed command's `Result` is
  already `$?`; a syntax error leaves `$?` alone. Options: (a) the interim; (b) decision
  30 as written: only pipelines set `$?`, so `@ 1/0` leaves the previous status; (c)
  bash: syntax errors set it too (bash uses 2).
- **68** ^C in `xoxo -c` / `xoxo FILE`. Interim: no traceback, temp dir removed, the
  process dies of SIGINT (what bash does; a calling loop can stop). Options: (a) the
  interim; (b) one line `^C` and `exit(130)`; (c) Python's traceback.
- Lighter: **62** the first-word look-ahead stops at the line end; **63** a P statement
  that is a chain ending in a command (`@ rows |$ jq .`) is checked in scripts like a U
  statement; **64** xonsh's `@thread`-style aliases are removed; **65** `rc.xo` is read
  by the interactive shell only, run as a script, an error in it does not stop the
  shell; **66** bash-style job notices for `p &` at the prompt only; **69** `xoxo`
  reading a non-terminal stdin runs it as a script; **70** a command not found prints
  one line `xoxo: NAME: command not found` (with decision 73's additions); **71** a call
  in the first word wins over the P2 assignment-target error.

New with the M7 review (2026-11-18):

- **87** `type`. `$ type ls` (SPEC §14's example) is a command not found: xonsh has no
  `type`, and `type` at a statement start is Python (decision 20). Interim: (a) as now,
  with a hint pointing to `which`; the README uses `which`. Options: (b) a xoxo `type`
  command with bash's answer (alias, builtin or file); (c) SPEC §14's example becomes
  `$ which ls`. M8 does not depend on it.
- **Atuin.** atuin records nothing from xoxo today (it needs shell hooks; the README
  said otherwise and is corrected). Options: (a) nothing (interim); (b) xoxo calls
  `atuin history start`/`end` around each command and binds ^R to `atuin search`, as
  its bash and zsh hooks do (a polish task, A§20); (c) read atuin's database for the
  history. No decision number yet; nothing in M8 depends on it.
- Lighter: **72** no `history` command (xonsh's alias only said its backend was not
  ready); **73** the not-found line follows the command's `2>` and gets one hint line
  (`x |> len` → "`x` is a Python name: `@ x` for its value"; `export`, `unset`,
  `alias`, `history`, `type`); **74** `jobs`/`fg`/`bg` in bash's words, `%N` accepted;
  **75** `cd -` prints the directory; **76** Enter during ^R runs the line; **78** a
  failed `$(…)`'s `CalledProcessError.output` holds the captured text; **79** completion
  markers in the bottom toolbar; **84** highlighting is lexical (scanner tokens), ANSI
  color names, `config.highlight` and `config.style` (the colours: M8 review block);
  **86** smart case for in-process completion kinds.

New with the M8 review (2026-11-18):

- **85** jedi gets no live object (answered by measurement; confirm). jedi's
  `Interpreter`, even over a namespace filtered to plain objects, runs user code
  (T8.3: traps held by containers and by attributes of plain instances fire), so jedi
  gets source only: the expression plus declarations of the free names from their
  importable types (`rows: list[pathlib.Path]`); a name whose type cannot be named gets
  a marker, not a guess. T8.3 left one exception (jedi imports a compiled module not
  loaded yet); the review found it runs package `__init__`s too, and T9.0a closes it by
  wrapping jedi's one import function. To confirm: design B, and "completion imports
  nothing" with no exception.
- **88** Where jedi runs. Typing never loses a key, but a full GC collection holds the
  GIL: up to 93 ms on 3.12 during the warm-up (under 26 ms on 3.14), and afterwards it
  walks jedi's 400 k objects at every full collection (a Tab listing 5k commands: 24 →
  108–140 ms p95 on 3.12). Interim (measured, T9.0c): the thread plus `gc.freeze()`
  after jedi's import and each warm-up shape (that Tab back to 20–23 ms; the worst
  warm-up pause 29 ms on 3.12). Options: (a) the thread alone; (b) a helper process (no
  shared GIL or GC, killable on timeout, nothing loaded in the shell, 56 MB less; costs
  a process and its lifecycle). M9 does not depend on it.
- **84** the default colours (the implementer's): (a) keep; (b) operators, redirections
  and pipes bold without colour, comments italic without colour; (c) yours.
- Lighter: **89** jedi is told only about modules read from files (and frozen ones);
  **90** highlighting reads per statement. Added to M7's **74**: ended jobs are not
  listed by `jobs`; to **75**: `cd -` before any `cd` gets bash's "OLDPWD not set"
  (T9.0c).

Also open: `MODULE` root frame vs reusing `P_REGION` (M1 review).

## Decided by the author (2026-11-17)

Feedback in `NOTES/2026-11-17_xonsh-alignment-feedback.md` and
`NOTES/2026-11-17_xonsh-alignment-2.md`. **41** a `(` in the first word makes a
statement P; **53** after `;` the mode of the previous statement; **54**
`.returncode`/`.pipestatus` (no `.rc`/`.rcs`); **55** `$LAST_RETURN_CODE`; **56**
`source` runs xoxo (post-MVP), `source-xonsh`/`source-bash`; **57** capture forms
`$(…)` `str`, `![…]` `Result`, `!(…)` `Job`, flags `-o`/`-e`/`-O`/`-E`; **58** no
decorator aliases; **59** `~` after any `=`; **60** prompt `xoxo$ `; **61** xonsh's
`e>` family is an error. `#` stays a comment at the start of a word only. The own
runtime is a possibility, not a plan. All are implemented (56's `source` is a polish
candidate, A§20).

## Decided by the author (2026-11-16)

- Runtime: xonsh. Oils studied, not adopted. Async/await for jobs not required.
- Completion speed is a requirement; execution speed is secondary.
- Python globs and splitting `$()` output: out of the MVP, sugar later.
- Tab on an empty command name: ask first, like bash's "Display all N possibilities?"
  (decision 48, T7.4).
- History: the author uses atuin. Use what prompt_toolkit does by default (`FileHistory`,
  auto-suggest, its search); nothing beyond that (decision 5, T7.3).

## Known limits worth trying by hand

`cd \~/⇥` in a dir containing `~/`; `l⇥` at the first prompt; `vim $HOME/.con⇥`; `./⇥`;
`git checkout ⇥`; `ls my⇥` with a `my dir` folder; `@ import o⇥`. Until T9.0a:
`@ os.getcwd().⇥`, `@ os.path.join(a, b).⇥` and other calls through `os`, `os.path`,
`codecs`, `stat` (frozen modules) give no candidates. Until T9.0b: typing inside a
pasted literal of a few hundred lines lags. A class defined at the prompt is never
inferred (`k.m().⇥`), nor the name of a `for` header on the same line
(`for p in ps: p.⇥`). xonsh costs about 28 ms per command (scripts
in loops are slow); each `$(…)` about 7 ms more for the subshell snapshot.

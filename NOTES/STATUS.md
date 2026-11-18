# Where we are

Updated 2026-11-18 (M8 reviewed and fixed (T9.0a–c); M9 designed (T9.1); resume at
**T9.2** or **T9.3**, for a Sonnet implementer, on the interims of decisions 93 and
94). Short orientation for the author; details live in the files below.

## Read in this order

1. This file.
2. `ARCHITECTURE.md` §17 (decision table): every interim choice made by agents, with a
   "Confirm" column. §18 is the MVP in/out list and what came after it.
3. `TASKS.md`: milestone table at the top; ticked boxes show progress. Each milestone's
   review fixes are the first task of the next one (T3.0, … T8.0a–d, T9.0a–c). The M8
   review's outcome is at the end of M8.
4. `XONSH.md`: every user-visible difference from xonsh.
5. For M9's two questions: `NOTES/2026-11-18_nested-blocks-design.md` (§2, Q3 and
   Q6), or SPEC §2 "One-line blocks" in the T9.1 commit's diff.
6. Background, only if needed: `NOTES/2026-11-19_jedi-measurement.md`,
   `NOTES/2026-11-16_completion-study.md`, `NOTES/2026-11-16_spec-review-fable.md`,
   `NOTES/2026-11-17_xonsh-alignment-2.md`.

## Progress

**Since you left:**

1. M8 is done and reviewed: colours as you type, jedi after `f(x).`, smart case.
2. T9.0a–c fixed the review's findings (`os.…().⇥`, P2 holes, GC on 3.12, `-m perf` 30 s; ^D was a harness race, not a hang).
3. T9.1 designed one-line nested blocks: SPEC §2 rewritten, decisions 91–96; for you: **93** and **94**.
4. To confirm from M8: **85** (jedi gets no live object, now measured), **88**, **84**.
5. Next: T9.2–T9.8 (Sonnet) build M9 on the interims of 93 and 94; your answers stay cheap.

| Milestone | State |
|---|---|
| M1 Walking skeleton | done, reviewed |
| M2 Scanner, input status, completion contexts | done, reviewed |
| M3 Unix words, redirections, stdin values | done, reviewed |
| M4 Completion engine | done, reviewed (fixes in T5.0) |
| M5 Python side | done, reviewed (fixes in T6.0); 3.12 and 3.13 checked |
| M6 Chains and semantics | done, reviewed (fixes in T7.0a–b); 3.12 checked |
| M7 Shell complete | done, reviewed (fixes in T8.0a–d); **MVP complete** |
| M8 Highlighting and Python inference | done, reviewed 2026-11-18: accepted with fixes (T9.0a–c); 3.12 checked (two F2 perf rows failed there; fixed in T9.0c) |
| M9 One-line nested blocks | T9.0a–c done; T9.1 done (design, `NOTES/2026-11-18_nested-blocks-design.md`); T9.2–T9.8 detailed, next; 93 and 94 for the author |

## Process

- Since 2026-11-18 the loop is the workflow `.claude/workflows/xoxo-milestones.js`
  (Claude Code's Workflow tool; run it by name `xoxo-milestones`). It plans from
  TASKS/STATUS/git, runs Sonnet implementers on 2–4 tasks each, an Opus arbiter on a
  stop, a cleanup pass, then the Opus review, design or direction session, and stops
  for the author, at a quota block (resumable) or when no clear direction remains.
- Sonnet implementer sessions of 2–4 tasks (formerly one per milestone), one commit per
  task.
- The orchestrator (Opus) settles the design gaps the implementer reports, records them
  in ARCHITECTURE.md §17 marked "to confirm", and stops for the author only for a
  language (SPEC) change or a large gap.
- One Opus review per milestone: it checks the work, writes the next milestone's first
  task (the fixes) and details the next milestone. M9 differs: its design task T9.1 was
  an Opus session of its own, which detailed T9.2 and later; with the author away, they
  build the interims of the two decisions that are the author's (93, 94).
- Post-MVP milestones follow the author's priorities: syntax highlighting, jedi-based
  completion (both M8), Coconut-like one-line nested blocks (M9), then polish.

## Resuming

- T9.2 (scanner: what may follow a header colon or a `;`, the backslash after a colon)
  or T9.3 (Python's `line N` and warnings at source lines; independent). Then T9.4 (the
  nesting plan, `syntax.nesting`), T9.5 (the rewriting to indented Python, with the
  golden table and the collapse property), T9.6 (completion and highlighting rows),
  T9.7 (optional: the line's headers in jedi's shadow), T9.8 (end to end, XONSH.md's
  rows). `TASKS.md` M9 has the order and what T9.1 learned.
- Decision 93 is built as an error with its final wording; decision 94 needs nothing
  (its interim is today's behaviour); T9.4b is added only if you answer U.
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

New with T9.1, one-line nested blocks (2026-11-18; SPEC §2 "One-line blocks"):

- **93** The ambiguous `else`. In `if a: for f in fs: g(f)` then `else: y()` on the
  next line, Coconut gives the `else` to the loop (for-else); most readers expect the
  `if`'s. Interim: (b) an error when the innermost header that can take an `else` is a
  `for`, `while` or `try` and an outer header of the same line could take it too
  ("this `else` would belong to the `for` loop of line N, not to the `if`"). Options:
  (a) Coconut: the loop's or the `try`'s `else`, no error; (b) the interim; (c) C's:
  only an `if` takes the `else` of a nested line. The interim refuses exactly the
  disputed texts, so (a) or (c) later changes no working program.
- **94** The mode after a header colon. Interim: (a) P, as on the next line (today's
  rule, Python and Coconut): `for f in fs: $ rm @(f)`, and `for f in fs: rm @(f)` is
  the effect error with the hint `$ `. Options: (a) the interim; (b) U after a colon
  on a top-level line of a U file, as bash and xonsh's guess: `for f in fs: rm @(f)`
  and `if $ test -d x: cd x` run commands, but a body changes mode when moved to the
  next line, `if a: a, b = b, a` needs `@ `, and `if a: x |> f` changes meaning; (c) U
  after every colon. SPEC is unchanged for it; (b) is one extra task (T9.4b).
- Lighter: **91** every compound header may follow a colon on its line, and what may
  not (a clause, `case` or a decorator after a colon or `;`, a compound statement after
  `;`, anything after `match …:`) is a live error; a `case` body may nest, unlike
  Coconut's; **92** a clause on the next line binds to the innermost header of the
  line that can take it, skipping `with`, `def`, `class`, `match` and complete
  statements (Coconut, C); **96** jedi's shadow carries the line's headers, so `for p
  in ps: p.na⇥` completes (optional task T9.7). **95** (the rewriting to indented
  Python with tabs as virtual levels) needs no confirmation.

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
`git checkout ⇥`; `ls my⇥` with a `my dir` folder; `@ import o⇥`; `@ os.getcwd().⇥`
(frozen modules, fixed in T9.0a); typing inside a pasted literal of a few hundred lines
(T9.0b). A class defined at the prompt is never inferred (`k.m().⇥`), nor, until T9.7,
the name of a `for` header on the same line (`for p in ps: p.⇥`). Until T9.5,
`if a: if b: x()` is Python's "invalid syntax". xonsh costs about 28 ms per command (scripts
in loops are slow); each `$(…)` about 7 ms more for the subshell snapshot.

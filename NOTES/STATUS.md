# Where we are

Updated 2026-11-18 (M7 reviewed: **the MVP is complete**; M8 detailed; resume at
**T8.0a**). Short orientation for the author; details live in the files below.

## Read in this order

1. This file.
2. `ARCHITECTURE.md` §17 (decision table): every interim choice made by agents, with a
   "Confirm" column. §18 is the MVP in/out list and, since the M7 review, what comes
   after it.
3. `TASKS.md`: milestone table at the top; ticked boxes show progress. Each milestone's
   review fixes are the first task of the next one (T3.0, T4.0, … T8.0a–d). The M7
   review's outcome is at the end of M7.
4. `XONSH.md`: every user-visible difference from xonsh.
5. Background, only if needed: `NOTES/2026-11-16_spec-review-fable.md`,
   `NOTES/2026-11-16_completion-study.md`, `NOTES/2026-11-16_oils-runtime-study.md`,
   `NOTES/2026-11-17_xonsh-alignment-2.md`.

## Progress

| Milestone | State |
|---|---|
| M1 Walking skeleton | done, reviewed |
| M2 Scanner, input status, completion contexts | done, reviewed |
| M3 Unix words, redirections, stdin values | done, reviewed |
| M4 Completion engine | done, reviewed (fixes in T5.0) |
| M5 Python side | done, reviewed (fixes in T6.0); 3.12 and 3.13 checked |
| M6 Chains and semantics | done, reviewed (fixes in T7.0a–b); 3.12 checked |
| M7 Shell complete | done, reviewed 2026-11-18: accepted with fixes (T8.0a–d); 3.12 checked; **MVP complete** |
| M8 Highlighting and Python inference | implemented (T8.0a–T8.8), **awaiting the M8 review**; 3.12 checked |
| M9 One-line nested blocks | outlined; starts with an Opus design task that stops for the author |

## Process

- One Sonnet implementer session per milestone, one commit per task.
- The orchestrator (Opus) settles the design gaps the implementer reports, records them
  in ARCHITECTURE.md §17 marked "to confirm", and stops for the author only for a
  language (SPEC) change or a large gap.
- One Opus review per milestone: it checks the work, writes the next milestone's first
  task (the fixes) and details the next milestone.
- After the MVP (M7), post-MVP features follow the author's priorities: syntax
  highlighting, jedi-based completion, Coconut-like one-line nested blocks, then
  polish.
- Post-MVP milestones follow the same loop.

## M8 for the reviewer

- Done: T8.0a–T8.8. jedi measured (`NOTES/2026-11-19_jedi-measurement.md`): design B stays,
  warm-up list W2; the provider declares only modules that jedi reads from files (an
  import hook makes jedi import and read live objects); a `|$` stage and a Unix
  pipeline give `str` to the next `|>` (not `Result`, as T8.6's text said); carapace's
  values keep the exact prefix test in `rank`. The one measured P2 exception (jedi imports
  a not-yet-loaded compiled module that a parsed module imports) is in decision 85.
- jedi's cache: `$XDG_CACHE_HOME/xoxo/jedi` (`~/.cache/xoxo/jedi`), set once at first
  use; tests and manual runs have it under the temp `XDG_CACHE_HOME`.
- Known flaky: `tests/e2e/test_scripts.py::test_ctrl_c_kills_the_script_with_sigint_and_leaves_no_temp_dir`
  failed once in a full run ([code] variant, FileNotFoundError family) and passed on re-run.
- Free use: Tab after `.` on names that jedi cannot declare gives the marker (only
  visible in a real terminal's toolbar); a class defined at the prompt is never inferred.

## Resuming (history of M8's start)

- T8.0a–d fix what the M7 review found: the not-found line and its hints, a failed
  `$(…)` keeping its text, `history` removed (a); `jobs`/`fg`/`bg` in bash's words (b);
  Enter during ^R, a vanished history file, `cd -` (c); test isolation made autouse,
  small tidying (d).
- T8.1–T8.2: highlighting over the scan that completion already does (one shared
  cache), budget F8.
- T8.3 measures jedi before any code (decision 85: jedi gets no live object of the
  session); T8.4–T8.6 build the shadow Python and the provider; T8.7 smart case.
- Never run anything against the real HOME: manual runs use temp `HOME`/`XDG_*`/`TMPDIR`
  (`tests/e2e/README.md`, Setup); after T8.0d every test is isolated and a session-end
  check names any change to the real `~/.local/state/xoxo`, `~/.config/xoxo`,
  `~/.cache/xoxo`.
- Run the 3.12 suite at the end of each task; after a scanner change, the three
  properties with seeds 1–6.

## For the author to check by hand

- Scenario 11 of `tests/e2e/README.md` in a real terminal: the completion markers in the
  bottom toolbar (decision 79). agent-tui cannot draw ptk's toolbar.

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
- **85** jedi gets no live object of the session. jedi's `Interpreter` in "safe" mode
  still calls user `__getattr__` and `__dir__` and reads live containers (measured), so
  the interim gives jedi only source: the shadow expression plus declarations of the
  free names from their importable types (`rows: list[pathlib.Path]`). A name whose type
  cannot be named gets a marker, not a guess. T8.3 measured again
  (`NOTES/2026-11-19_jedi-measurement.md`): a filtered `Interpreter` still fires traps
  held by containers and by attributes of plain instances, so this interim stands. For
  the author: jedi imports a compiled module not yet loaded that a parsed module imports
  (its C initialisation runs, no user Python); P2's "no import of a module not yet
  imported" has that one measured exception, which the design cannot close from outside.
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
  color names, `config.highlight` and `config.style`; **86** smart case for in-process
  completion kinds.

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
`git checkout ⇥`; `ls my⇥` with a `my dir` folder; `@ import o⇥`. Until T8.0:
`jobs` prints xonsh's dicts, `fg` then ^C leaves `$?` at 0, Enter after ^R only ends
the search (End, then Enter), `nosuch 2>/dev/null` still prints its line. Until T8.5: `f(x).⇥`,
`"a".upper().⇥` and other calls or subscripts before a `.` give no candidates. xonsh costs about 28 ms per command (scripts in loops are
slow); each `$(…)` about 7 ms more for the subshell snapshot.

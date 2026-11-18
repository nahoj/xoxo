# Author notes

choix : sur une ligne, `defg:` se rattache au innermost `abc:` qui prend un `defg:`. eg ` if ...: for ...: ... else: ...` → else is 'for'. Same for try: and any other constructs.

à prioriser :
- hooks atuin
- différences avec xonsh : j'aimerais pouvoir trier par domaine comme maintenant mais aussi par catégorie de raison : xoxo intent, robustness, bash/posix compat, ... → soit un fichier genre toml qui est lu par une page html/js, soit du mk mais avec des classes et un js pour présenter différemment
- the amount of text in the project is overwhelming. i can't read it, esp compounding statuses and 100 decisions to confirm. i'd like each thing to be mostly written in 1-2 places. i'd like
  - a docs dir similar to xonsh (`../xonsh/docs/`) except should be smaller.
  - the docs show what matters. For details they can refer
    - to the spec
    - maybe to the code if readable
  - each aspect can be tagged "author", "agent decision", "author via agent" or some other system so that i can approve or amend it
  - it should be very easy to browse and read.
  - for decisions that are too minor to be in the docs, i probably don't need to confirm them. They can be forgotten or listed somewhere not prominent.
  - the doc for differences from xonsh has to duplicate some info ofc but if you can reduce redundancy, go for it
  - likewise the README has to duplicate info. it's not bad in its current form, but some details like config.style can be moved out.
  - list of key bindings?
  - some explanations can be removed. For instance, "Tab on an empty command name asks "Display all N possibilities?" first." doesn't need to be written anywhere. The code contains it; the user will benefit from it; I don't think it needs any amount of explanation. See if other things can just be dropped
  - STATUS should be *much* simpler and cleaned up over time.

# Where we are

Updated 2026-11-18 (M11 review: accepted with two fixes, T12.0a–b; next: their
implementers, then T12.1's design session). Short orientation for the author; details
live in the files below.

**Since you left:**

1. M8–M11 are done and reviewed. M11: your notes 2 and 4 (Enter mid-line; Alt+Right, Ctrl+Right, Up with a prefix), smart case through carapace, `from xoxo import CommandError`, `source FILE`, messages for a bare `$(…)` and `@if`.
2. The M11 review found two defects. Under load, a failed last command of a pipeline could read as success: xonsh reaps it twice (T12.0a). `cd my⇥⏎` with a `my dir/` folder still opened a new line inside the quote (T12.0b, decision 101).
3. Python 3.14 is now the only supported version (your decision; T12.0c: one suite, README install with `--managed-python`). Next: T12.1 designs your note 1 (clause lines in Python's columns).
4. For you: **94** (mode after a colon: P now), **93** (now T12.1's), **85**, **88**, **87** (`type`), atuin; the light ones 97–101 (interims built or planned).
5. By hand in Konsole: scenario 11 (toolbar).

## Your notes of 2026-11-18

Moved verbatim to `NOTES/2026-11-18_author-notes.md`. How each is taken:

1. Clause lines indented by Python's norms (`@ if …: …` ⏎ `  else: …`): a SPEC change of
   S§2 you asked for, so M12 starts with a design task (T12.1, an Opus session) that
   revisits decisions 92 and 93 (the column of the clause instead of the innermost
   header); M12 comes after M11.
2. Enter in the middle of a whole command: T11.1 (decision 97). It runs when the input
   is whole and nothing but blanks follows the cursor's line; with text below the
   cursor (editing a recalled block) Enter still inserts a newline, as xonsh does.
4. Accepting the grey suggestion: Right (or Ctrl+E, Ctrl+F) took it all and Alt+F a
   word, said only in the README. T11.2 (decision 98) adds xonsh's keys: Alt+Right and
   Ctrl+Right take a word, and Up with text typed searches the history by that prefix
   (so `ec` Up gives the last `echo …`).
5. Scenario 11 not tried: it stays below, in "For the author to check by hand".

## Read in this order

1. This file.
2. `ARCHITECTURE.md` §17 (decision table): every interim choice made by agents, with a
   "Confirm" column. §18 is the MVP in/out list and what came after it.
3. `TASKS.md`: milestone table at the top; ticked boxes show progress. Each milestone's
   review fixes are the first task of the next one (T3.0, … T9.0a–c, T10.0a–c,
   T12.0a–b). Each review's outcome is at the end of its milestone ("M11 review
   (outcome)").
4. `XONSH.md`: every user-visible difference from xonsh.
5. For M9's two questions: `NOTES/2026-11-18_nested-blocks-design.md` (§2, Q3 and
   Q6), or SPEC §2 "One-line blocks" in the T9.1 commit's diff. M12's plan: `TASKS.md`
   "M12" (T12.0a–b, then T12.1's questions).
6. Background, only if needed: `NOTES/2026-11-19_jedi-measurement.md`,
   `NOTES/2026-11-16_completion-study.md`, `NOTES/2026-11-16_spec-review-fable.md`,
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
| M7 Shell complete | done, reviewed (fixes in T8.0a–d); **MVP complete** |
| M8 Highlighting and Python inference | done, reviewed 2026-11-18: accepted with fixes (T9.0a–c); 3.12 checked (two F2 perf rows failed there; fixed in T9.0c) |
| M9 One-line nested blocks | done, reviewed 2026-11-18: accepted with fixes (T10.0a–c); 3.12 checked; 93 and 94 for the author (interims built; T9.4b only if 94 is answered U) |
| M10 M9 review fixes | done (T10.0a–c), reviewed 2026-11-18: accepted, the review fixed its own findings; 3.12 checked |
| M11 Everyday use | done, reviewed 2026-11-18: accepted with fixes (T12.0a–b: a pipeline's last status under load; `cd my⇥⏎` with a quoted directory); 3.12 checked |
| M12 Clause lines in Python's columns | T12.0a–c done (the M11 review's fixes; Python 3.14 only), then T12.1 (design, Opus), which details the rest |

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
  task (the fixes) and details the next milestone. M9's design task T9.1 was an Opus
  session of its own, which detailed T9.2 and later; with the author away, they built
  the interims of the two decisions that are the author's (93, 94). Nothing was planned
  after M9, so M10 held only the review's fixes. The workflow reviews a milestone as
  soon as its tasks are ticked, and runs the direction session only when the last
  review leaves no task: a milestone of fixes alone is reviewed and its review's fixes
  start the next one. The M10 review's findings were all small, so it fixed them itself;
  the direction session then planned M11 from your notes and A§20 (no SPEC change) and
  outlined M12 for your note 1 (a SPEC change you asked for, designed first).
- Since T9.4c the suite runs in parallel (`pytest -n auto`, about 75 s instead of 135 s);
  `-m perf` stays serial (refused under `-n`).
- Post-MVP milestones follow the author's priorities: syntax highlighting, jedi-based
  completion (both M8), Coconut-like one-line nested blocks (M9), then polish.

## Resuming

- Next: the implementers of T12.0a (xonsh reaps a pipeline's last process twice: a
  wrapper of `proc_untraced_waitpid` under the `Popen`'s lock) and T12.0b (Tab closes a
  quote it opened after a directory). Then T12.1's design session (`TASKS.md`, "M12").
- Nothing there needs you: decision 101 (T12.0b) is a light interim. A (b) for 97 or
  98 is one condition in `shell/keys.py` or one option of the `PromptSession`; a (b)
  for 101 is one branch of `completion/quoting.py`.
- Decision 93 is built as an error with its final wording; decision 94 needs nothing
  (its interim is the MVP's rule); T9.4b (detailed only as an outline in M9) is done
  first if you answer U.
- Give the temp HOME/XDG_* to xoxo only (`env HOME=… .venv/bin/python -m xoxo`), not to
  `uv`: under a temp HOME uv loses the user's `exclude-newer` and rewrites `uv.lock`
  (seen by the M9 review, restored). `uv run pytest` isolates every test by itself.
- Never run anything against the real HOME: manual runs use temp `HOME`/`XDG_*`/`TMPDIR`
  (`tests/e2e/README.md`, Setup); the suite checks the real `~/.local/state/xoxo`,
  `~/.config/xoxo`, `~/.cache/xoxo` at the end of each run.
- `-m perf` before a commit that touches a budgeted path and at a milestone's end;
  seeds 1–6 after a scanner change (Python 3.14 only, no second suite).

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
  interim; (b) one line `^C` and `exit(130)`; (c) Python's traceback. Before `main`
  runs it holds from the entry module's first line (T10.0b, also for the console
  script); a ^C in Python's own start (site, runpy) is out of reach.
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
  disputed texts, so (a) or (c) later changes no working program. Your note 1 points to
  a fourth answer, the clause's column (Python's rule): T12.1 designs it and revisits
  92 with it; no need to answer 93 before.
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
  Coconut's; a `match` or `case` with no subject before its colon is a name
  (`match: int = 1`, M10 review); **92** a clause on the next line binds to the innermost header of the
  line that can take it, skipping `with`, `def`, `class`, `match` and complete
  statements (Coconut, C); **96** jedi's shadow carries the line's headers, so `for p
  in ps: p.na⇥` completes (built in T9.7; since T10.0c a comprehension's or a lambda's
  names are not the header's). **95** (the rewriting to indented Python with tabs as
  virtual levels) needs no confirmation. The M9 and M10 reviews ask nothing new of you.

New with the M11 plan (direction session, 2026-11-18), all light, built as interims by
M11:

- **97** Enter away from the end runs a whole input when only blanks follow the
  cursor's line; with text below the cursor it inserts a newline (xonsh, IPython).
  Option: (b) run even with text below (a newline inside a recalled block then needs
  Alt+Enter).
- **98** xonsh's keys: Alt+Right and Ctrl+Right take a word of the suggestion; Up and
  Down with text typed search the history by prefix. Option: (b) Up as before (ptk's
  default, your decision 5), only the word keys.
- **99** `from xoxo import CommandError, Result, Job`; not bound in every session.
  Option: (b) bound in every session too, as xonsh links its error into `builtins`.
- **100** `source FILE ARGS…`: the file runs as a script (a failed command stops it;
  its status is `source`'s); ARGS set `sys.argv` meanwhile; no `$PATH` search; a hint
  toward `source-bash` for a file not named `.xo` that does not parse.
- **86** updated: smart case also for carapace's file values (`cat readme⇥` finds
  `README.md`), through carapace's `CARAPACE_MATCH`.
- **84** answered by your note 3: the colours stay.

New with the M11 review (2026-11-18), light:

- **101** Tab on a directory whose name needs quoting. Interim (T12.0b): a quote that
  Tab opened is closed, with no space: `cd my⇥` → `cd 'my dir/'` (xonsh), so ⏎ runs.
  A quote you typed stays open after a directory: `cd 'my⇥` → `cd 'my dir/` (zsh).
  Before, the quote stayed open and ⏎ continued the string. Options: (b) backslashes
  when the only specials are blanks: `cd my\ dir/` (bash, zsh, fish); (c) as before.
  The next Tab goes on either way.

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

Completion:

- `cd \~/⇥` in a directory that contains `~/`; `l⇥` at the first prompt;
  `vim $HOME/.con⇥`; `./⇥`; `git checkout ⇥`; `@ import o⇥`; `@ os.getcwd().⇥`
  (frozen modules, fixed in T9.0a).
- A class defined at the prompt is never inferred (`k.m().⇥`). A header of an earlier
  line is not in the shadow (`for p in ps:` ⏎ `p.⇥` gives the marker).
- `cd my⇥⏎` with a `my dir` folder starts a new line inside the open quote (T12.0b).

Editing and nested lines:

- Typing inside a pasted literal of a few hundred lines (T9.0b).
- Nested lines: `for f in fs: if f.endswith(".py"): $ wc -l @(f)`, then an `else:` line
  with Alt+Enter.

Runtime and scripts:

- Under load, `false | false | sh -c 'exit 5'` can report 0 for its last command
  (T12.0a).
- A script that catches a failed `$(…)` and ends with `print(…)` exits with the failed
  command's status: a script's status is `$?` (A§20).
- `for f in *.txt; do …; done` gives Python's "invalid syntax" (A§20).
- xonsh costs about 28 ms per command, so scripts with loops are slow. Each `$(…)` adds
  about 7 ms for the subshell snapshot.

M11 fixed the earlier entries: `@ ⇥` offered xonsh's builtins, `@if a:` said "xonsh
decorator aliases are not supported", Enter indented a block's empty first line by eight
spaces, one candidate left a menu, `cat readme⇥` found nothing, and `source
.venv/bin/activate` printed xonsh's exception.

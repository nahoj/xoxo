# Where we are

Updated 2026-11-18 (M7 implemented, **waiting for its review**). Short orientation
for the author; details live in the files below.

## Read in this order

1. This file.
2. `ARCHITECTURE.md` §17 (decision table): every interim choice made by agents, with a
   "Confirm" column. §18 is the MVP in/out list.
3. `TASKS.md`: milestone table at the top; ticked boxes show progress. Each milestone's
   review fixes are the first task of the next one (T3.0, T4.0, … T7.0a–e).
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
| M6 Chains and semantics | done, reviewed 2026-11-18: accepted with fixes (T7.0a–b); 3.12 checked |
| M7 Shell complete | implemented (T7.0a–T7.13, plus T7.6a); **to review** |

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

## M7 review: what to look at

Found by the implementer (not decided, not in TASKS):

- Free use of the shell (agent-tui, 3.12): `alias ll=…` and `export Z=9` are "command not
  found" (xonsh has no such commands; `aliases[...]` is Python), `history` prints
  xonsh's "history backend is not ready" text (the author uses atuin: remove the alias
  or give it a message), `x |> len` at a statement start is a command `x` (needs
  `@ x |> len`; a hint would help), `cd -` prints nothing.
- SPEC §14 `$ type ls` fails: `type` is a shell builtin, not a program.
- After `^R` ends, the cursor stays at the match, so a second Enter inserts a newline
  until End (ptk's multiline behaviour, T7.3).
- ptk raises at the next history save if the state directory is deleted mid-session.
- The bottom toolbar (T7.9 markers) cannot be seen in agent-tui (no CPR answer); check
  in a real terminal (`tests/e2e/README.md` scenario 11).
- A command-not-found line goes to the current fd 2, not to a per-command `2>` (T7.7).
- `Backend.job_mark` for a job already cleared from xonsh's queue says `+` (T7.5).
- The `Tab` question uses a pending flag in `shell.keys`; a ^C while it waits is taken as
  "any other key".
- Decision 71 (call before P2 error) is new and light; the P2/rule-6 interplay was
  found by the rule-1 property after T7.0d.
- During T7.3 a debug run of the implementer wrote one line to the real
  `~/.local/state/xoxo/history` (a script run before the test isolation fixture); the
  file and its directory were removed. No other run touched the real HOME.

## Resuming M7 (historical)

- T7.0a–b fix what the M6 review found; T7.0c–e implement the author's decisions of
  2026-11-17 that M6 left out (41, 51–55, 58, 59, 61; 56 and 60 come with T7.1 and
  T7.2). Until T7.0c, code and tests still show `.rc`, `.rcs` and `<rc=…>`.
- T7.6 and T7.7 implement the interim choices of decisions 68 and 67 (below) in one
  function each, so another option is a small change.
- Run the 3.12 suite at the end of each task; after a scanner change, the three
  properties with seeds 1–6.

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

New with the M6 review (2026-11-18):

- **67** `$?` after an error reported at the prompt. Interim: a run-time error other
  than a failed command sets `$?` to `<returncode=1>`; a failed command's `Result` is
  already `$?`; a syntax error leaves `$?` alone. Options: (a) the interim; (b) decision
  30 as written: only pipelines set `$?`, so `@ 1/0` leaves the previous status; (c)
  bash: syntax errors set it too (bash uses 2).
- **68** ^C in `xoxo -c` / `xoxo FILE`. Interim: no traceback, temp dir removed, the
  process dies of SIGINT (what bash does; a calling loop can stop). Options: (a) the
  interim; (b) one line `^C` and `exit(130)`; (c) Python's traceback (today).
- Lighter: **62** the first-word look-ahead stops at the line end (T6.10a); **63** a P
  statement that is a chain ending in a command (`@ rows |$ jq .`) is checked in
  scripts like a U statement; **64** xonsh's `@thread`-style aliases are removed from
  its alias table; **65** `rc.xo` is read by the interactive shell only, run as a
  script, an error in it does not stop the shell; **66** bash-style job notices for
  `p &` at the prompt only; **69** `xoxo` reading a non-terminal stdin runs it as a
  script; **70** a command not found prints one line `xoxo: NAME: command not found`; **71** a call in the first word wins over the P2 assignment-target error.

Also open: `MODULE` root frame vs reusing `P_REGION` (M1 review).

## Decided by the author (2026-11-17)

Feedback in `NOTES/2026-11-17_xonsh-alignment-feedback.md` and
`NOTES/2026-11-17_xonsh-alignment-2.md`. **41** a `(` in the first word makes a
statement P; **53** after `;` the mode of the previous statement; **54**
`.returncode`/`.pipestatus` (no `.rc`/`.rcs`); **55** `$LAST_RETURN_CODE`; **56**
`source` runs xoxo (post-MVP), `source-xonsh`/`source-bash`; **57** capture forms
`$(…)` `str`, `![…]` `Result`, `!(…)` `Job`, flags `-o`/`-e`/`-O`/`-E` (done in M6);
**58** no decorator aliases; **59** `~` after any `=`; **60** prompt `xoxo$ `; **61**
xonsh's `e>` family is an error. `#` stays a comment at the start of a word only. The
own runtime is a possibility, not a plan. All but 57 are implemented in T7.0c–e, T7.1
and T7.2.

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
`git checkout ⇥`; `ls my⇥` with a `my dir` folder; `ls nosuch/⇥` (lone marker not shown,
T7.9); `@ import o⇥`; `(echo a; echo b) |> len` (T7.0a). xonsh costs about 28 ms per
command (scripts in loops are slow); each `$(…)` about 7 ms more for the subshell
snapshot.

# xoxo build plan (MVP)

Details of done tasks are in git history: `git log -S "### T12.3" -- TASKS.md` (the last commit before this cut holds every section).

Reference: `ARCHITECTURE.md` (cited as "A§n"). Language: `SPEC.md` (cited as "S§n").
Milestones M1–M11 are detailed and reviewed (M9's tasks by its design task T9.1; M10
held only the M9 review's fixes, T10.0a–c, and its review fixed its own findings; M11,
everyday use, was detailed by the direction session after M10 from the PO's notes of
2026-11-18 and A§20's polish, and accepted with fixes). M12 starts with the M11 review's
fixes (T12.0a–b); its design task T12.1 (2026-11-19) detailed the rest (the PO's
note 1 and their choice of 2026-11-19). M12 was accepted by its review (2026-11-19); M13 starts with
its one fix (T13.0a), then the PO's priorities of 2026-11-19 (atuin, docs), planned
by the direction session after M12. M13 was accepted by its review (2026-11-19); M14
holds its two test fixes (T14.0a–b), then bash habits (planned by the direction session
after M13). M14 was accepted by its review (2026-11-19); M15 holds its fixes
(T15.0a–e), and its scope is the next direction session's.
M7 completed the MVP (A§18); M8 and M9 follow the PO's post-MVP order (A§18 "After
the MVP"), with the same loop: implementer sessions, one commit per task, then a
review.


## Conventions for implementers

- **Commands** (from the repo root):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about
    80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging
    a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is
    refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion
    tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that
    touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last
    task of a milestone (M8 review: it is not run for every task).
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short
  body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's
  checkbox in this file in the same commit.
- **ARCHITECTURE.md is the reference.** If a task shows that it is wrong, ambiguous or
  incomplete, stop and report (what, where, options you see). Do not improvise a design.
- **Scope.** Do only what the task says. A construct the task does not cover is a
  diagnostic "not implemented yet", never a different reading (A§1 principle 5).
- **Clean code.** One concern per module as in A§5.3; respect the import rules of A§5.2
  (`tests/test_layers.py` enforces them). When a change does not fit the current
  structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The
  last task of a milestone and its review also run the suite on 3.13:
  `UV_PROJECT_ENVIRONMENT=/tmp/xoxo-py313 uv run --python 3.13 pytest -n auto`.
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a
  set: sort it), or xdist's workers collect different tests. A test that fails only
  under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")`
  and write the reason next to it (the config would need `--dist loadgroup`).
- **Tests first-class.** Table-driven, one row per behaviour (A§15). No test may touch
  the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home`
  sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a
  test starts, and a session check fails the run if the real home's xoxo directories
  changed.


## Milestones

| | Milestone | Goal | Exit criteria |
|---|---|---|---|
| M1 | Walking skeleton | The whole pipeline end to end for literal commands and `\|` pipelines. | `uv run xoxo -c 'ls -la \| grep py'` prints the matching lines; the REPL runs the same line; scaffold, lint, types, layers and xonsh compat tests green. |
| M2 | Scanner, input status, completion contexts | The full mode scanner of A§7, `status()` with multiline REPL input, and table-driven `text\|cursor → context` analysis. | Scanner tables, rule-1 property and `status` tables pass; the completion context table (A§13.1, study §3.2) passes for every MVP row; REPL accepts `ls \|⏎ grep py`; analyze ≤ 1 ms p99 on 2 kB (missed: 2.7 ms; restated by decision 44, met in T4.2). |
| M3 | Unix words, redirections, stdin values | M2 review fixes and scanner restructure; every U word form and redirection of S§5 runs on xonsh, with temp-file wiring. | SPEC §14 lines that are pure U run in `xoxo -c`; expansion tables pass; `Ops.run` captures and stdin values pass with FakeBackend and real processes. |
| M4 | Completion engine | Per-keystroke analysis independent of buffer size; candidates in the REPL: commands, paths, env vars, `~user`, Python names, carapace arguments, xoxo quoting. | `xoxo --complete` works; Tab works in the REPL; scan cache, routing, ranking, quoting round-trip and properties pass; budgets F1 (decision 44), F2, F3, F5–F7 met. |
| M5 | Python side | Python statements and blocks, P regions with holes, `$ L`, `?(L)`, `$(L)`, `@(X)`, `$NAME`, `$?`, errors at xoxo positions. | Lowering golden table for these forms; tracebacks and syntax errors point at xoxo spans; Python completion on executed names. |
| M6 | Chains and semantics | Value pipes, `&&`/`\|\|`, groups, subshells, destination, captures, background, failure and display rules. | All SPEC §14 lines in the MVP run; failure-rule and display tables pass. |
| M7 | Shell complete | M6 review fixes and the PO's decisions 41, 51–55, 58, 59, 61; rc file, prompt, history, Tab on an empty command name, job notices, scripts on ^C and stdin, errors at the prompt, signals, completion follow-ups, README, CI. | The decided language is implemented (no `.rc`, `?(`, "Today …" left); the manual agent-tui scenarios of `tests/e2e/README.md` pass on Python 3.12; the suite and `-m perf` pass on 3.12 and 3.14; the CI workflow's steps pass locally (no remote yet: the PO pushes). Met (M7 review); the MVP is complete. |
| M8 | Highlighting and Python inference | M7 review fixes (T8.0a–d); highlighting over the shared scan (A§12.1); jedi on shadow Python for calls, subscripts, literals and value-pipe stages (A§13.9), decided by a measurement first; smart case (A§13.6). | The REPL colors by mode and token kind within F8; Tab after `f(x).`, `d["k"].`, `"a".`, `x \|> f \|> .` completes through jedi within F4, with the P2 traps green and a marker on timeout; the M7 review fixes pass their rows; the suite and `-m perf` pass on 3.12 and 3.14; seeds 1–6; the manual scenarios pass. Met (M8 review), but for two F2 rows of `-m perf` on 3.12 after jedi's warm-up; fixes in T9.0a–c. |
| M9 | One-line nested blocks | M8 review fixes (T9.0a–c); Coconut-like one-line nested blocks (`with …: for …: print(…)`, `if a: if b: x()` then `else` binding; S§2, decisions 91–96, designed in T9.1; 93 and 94 for the PO, built as their interims): scanner errors, the nesting plan, the rewriting to indented Python, Python's messages at source lines, rows after header colons, the line's headers in jedi's shadow. | The T9.0 rows pass. S§2's one-line blocks run as specified: the SPEC §14 nesting lines in `xoxo -c` and at the prompt; the plan table and the collapse property pass (seeds 1–6); tracebacks and syntax errors (with Python's `line N`) point at the source; completion and highlighting rows after header colons pass; the suite, `-m perf` (F1, F4, F8 unchanged) and seeds 1–6 of the scanner properties pass on 3.12 and 3.14; the manual scenarios pass. Met (M9 review), but for `@ ` before a compound header (S§2: not a header) and a ^C before `main`'s guard; fixes in T10.0a–c. |
| M10 | M9 review fixes | T10.0a–c (`@ ` before a compound header, ^C before `main`, tidying). | The T10.0 rows pass; the suite, `-m perf` and seeds 1–6 pass on 3.12 and 3.14. Met (M10 review, which also fixed its own findings); what follows is the direction session's (M11, polish, A§20). |
| M11 | Everyday use | The PO's notes 2 and 4 of 2026-11-18 (`NOTES/2026-11-18_PO-notes.md`): Enter runs a whole input from anywhere on its last line, Alt+Right and Ctrl+Right take a word of the grey suggestion, Up with a prefix searches the history (decisions 97, 98); one completion candidate leaves no menu, smart case through carapace's file values (decision 86), xonsh's builtins out of `@ ⇥`; `from xoxo import CommandError, Result, Job` (decision 99); messages for a bare `$(…)` and `@if`; `source FILE` runs xoxo (decisions 56, 100); no `pty.fork` in the test process. | Enter in the middle of `echo abc` runs it; `ec` Alt+Right gives `echo `, `ec` Up the last `echo` entry; `cd my⇥⏎` runs at once; `cat readm⇥` finds `README.md` with carapace present; `try: x = $(false)` ⏎ `except CommandError:` catches after `from xoxo import CommandError`; `source f.xo` defines its names in the session and `source .venv/bin/activate` points to `source-bash`; the T11 rows pass; no DeprecationWarning from the tests' own code; the suite, `-m perf` and seeds 1–6 pass on 3.12 and 3.14; the manual scenarios pass (new: 24, 25). Met (T11.7, 2026-11-18: suite, `-m perf`, seeds 1–6 on 3.14; suite and `-m perf` on 3.12; scenarios 1–4, 7, 15, 21, 22, 24, 25 by hand with agent-tui on 3.12, carapace present). Met (M11 review), with two gaps. `cd my⇥⏎` with a directory whose name needs quoting still continues the open quote (the task's rows used a file). Under load a pipeline's last status can read 0, the flake of `test_statuses`. Fixes in T12.0a–b. |
| M12 | Clause lines in Python's columns | The M11 review's fixes (T12.0a–b), Python 3.14 only (T12.0c); then the PO's note 1 and their choice of 2026-11-19, designed by T12.1 (`NOTES/2026-11-19_clause-columns-design.md`): a line of nested headers reads as each header on its own line at its column, so a clause on the next line lines up with its header (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's; `@ if a: x()` ⏎ `  else:`), a clause on the same line takes the innermost header that can (`if a: if b: x() else: y()`), and a block after such a line is indented past its header's column (decisions 92, 93 answered, 95, 102–105; 103 interim). | The T12.0 rows pass; the review's stress of a 3-command pipeline gives no wrong status; `cd my⇥⏎` runs with a directory `my dir/`; the S§2 examples run in `xoxo -c` and at the prompt as their comments say; `@ if a: x()` ⏎ `else: y()` is the column error; `if a: $ make else: echo no` is decision 105's error; Enter after `with open(p) as fh: for line in fh:` indents 24 spaces; the plan table, the column-collapse property and the golden rows pass; the suite, `-m perf` and seeds 1–6 pass on 3.14; manual scenario 22 passes. Met (M12 review, 2026-11-19). The criteria's columns hold for `open(p)`; with `open("/etc/hostname")` the next line starts at column 38 (T12.5). One flaky test, not caused by M12: a jedi job outlives its test (T13.0a). |
| M13 | atuin, and docs the PO can read | T13.0a (a jedi job outlives its test); then the PO's priorities of 2026-11-19 in their order (`NOTES/2026-11-19_PO-notes.md`): command hooks and atuin (decision 106, A§12.2); the differences from xonsh as TOML, rendered as `XONSH.md` and a sortable `docs/xonsh.html` (decision 107); a small `docs/` whose sections are tagged for the PO's approval, a short README, a STATUS of ≤ 30 lines, and `tools/gen_docs.py --pending` for what waits on the PO (decision 108, A§16.1). | T13.0a's rows pass; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; with `config.atuin = True` (temp home), `echo one` and `false` appear in `atuin search` with statuses 0 and 1, ^R puts atuin's choice in the buffer, Up keeps xoxo's prefix walk; a hook that raises is one line and `$?` is unchanged by hooks; `tools/gen_docs.py --check` passes and `docs/xonsh.html` groups by domain and by reason; every section of `docs/*.md` carries a known tag or none, and every relative link resolves; README ≤ 100 lines, STATUS ≤ 30; the suite, `-m perf`, ruff and mypy pass; manual scenarios 1, 7, 24 and 26 pass. Met (T13.6, 2026-11-19: suite, `-m perf`, ruff, mypy; scenarios 1, 7, 24, 26 by hand with agent-tui in a temp home, the real atuin database untouched; the e2e row with the real atuin in `tests/e2e/test_pty.py`). Met (M13 review, 2026-11-19). One row failed once in T13.6's run (T14.0a); the jedi fixture skips a provider still being imported (T14.0b). |
| M14 | Bash habits get a hint | T14.0a–b (the M13 review's test fixes); then what a bash or zsh user types out of habit and xoxo rejects with Python's "invalid syntax", a misleading message or a silent wrong run: compound statements (`for …; do …; done`, `if [ … ]; then … fi`, `while`/`until`, `case … esac`, `function f`, `f() {`), `$((…))`, `${#NAME}`, backquotes, `<<EOF`, `[[`, `type NAME`, `local`/`declare`/`set`, a subscript typed alone (`d["a"]`). One message and one hint each, on error paths only (A§11 "Bash forms"). No SPEC change, no new decision. | The T14.0 rows pass; ten runs of `pytest -n auto` in a row with no failure and no warnings summary. Each row of A§11's "Bash forms" table gives its message and hint in `xoxo -c` and at the prompt (table `tests/compiler/test_bash_forms.py`; two rows through a pty); `if [ -f x ]; then echo y; fi` no longer says "Perhaps you forgot a comma?"; `echo $((1+2))` shows the hint `@(1+2)`; a valid line with the same words (`$ echo for do done`, `echo '$((1+2))'`, `for f in fs: $ echo do`) runs as before; no change to `syntax/` (scanner, parser, `status()`, highlighting: their tables unchanged); the suite, `-m perf`, ruff and mypy pass; manual scenario 27 passes. Met (T14.3, 2026-11-19: suite and `-m perf` pass; ten runs of `pytest -n auto` with no failure and no warnings summary; every row of the table by hand in `xoxo -c`; scenarios 1, 7 and 27 with agent-tui in a temp home). Met (M14 review, 2026-11-19). Bash's other layout (`do`/`then` on the next line, a multi-line `case`) and `$(( 1 + 2 ))` with blanks keep the old reports; `for ((…))` and `select` have no row (T15.0a–c). |
| M15 | Next: the direction session's | T15.0a–e (the M14 review's fixes: three for the hints, two for the tests); the rest planned by the direction session. | The T15.0 rows pass; `for f in *` ⏎ `do` ⏎ `echo $f` ⏎ `done` and `if [ -f x ]` ⏎ `then` … in `xoxo -c` get the bash-form message and hint; `echo $(( 1 + 2 ))` gets `@(1 + 2)`; a ResourceWarning shows in the warnings summary (pyproject) and none is left; ten runs of `pytest -n auto` in a row with no failure and no warnings summary; the rest set by the direction session. |


## M1 — Walking skeleton

- [x] T1.1 Project scaffold and tooling
- [x] T1.2 Source positions and diagnostics
- [x] T1.3 Token types and a minimal scanner
- [x] T1.4 xoxo AST nodes and a minimal parser
- [x] T1.5 Runtime value types and the Backend protocol
- [x] T1.6 Session, Ops.run and FakeBackend
- [x] T1.7 Minimal lowering and `compile_xoxo`
- [x] T1.8 XonshBackend
- [x] T1.9 Execution path and `xoxo -c` / `xoxo FILE`
- [x] T1.10 Bare REPL

## M2 — Scanner, input status, completion contexts

- [x] T2.1 Python string lexer (`pylex`)
- [x] T2.2 Frame stack and P text
- [x] T2.3 Statement-start classification
- [x] T2.4 U word parts
- [x] T2.5 U operators, redirections and captures
- [x] T2.6 Mode switches between U and P
- [x] T2.7 Rule-1 property and scanner benchmark
- [x] T2.8 `status()`
- [x] T2.9 Multiline REPL input
- [x] T2.10 Completion contexts for U positions
- [x] T2.11 Completion contexts for P positions and the full table

The parser of M1 keeps rejecting every new token kind as "not implemented yet" (except
continuation tokens, which it skips); M3 and M5 teach it the new forms. `W_TEXT` is the
one kind it already accepts and lowers as a constant: once T2.4 lets glob characters
(`*`, `?`, `[`) and a leading `~` into `W_TEXT`, the parser must reject such unquoted
words ("globs: not implemented yet", "tilde expansion: not implemented yet") until M3
expands them, or `ls *.py` would silently pass a literal `*.py` (A§1 principle 5).

### M2 review (outcome)

Accepted with fixes. 1529 tests, ruff, mypy and `-m perf` (at the 3 ms CI threshold)
pass. Deviations, all accepted and now in ARCHITECTURE.md: the scanner's split into
`scan_*` modules and `starts` (restructured in T3.1–T3.2: mixins and one all-kinds
`Frame` record hid a missing concept, per-kind frame state), `Tok.CAPTURE`,
`ScanResult.next_default`, prefix semantics of `scan(stop=n)`, non-frozen `Token`,
post-hoc ERROR tokens (the parser must then raise the earliest, T3.0),
`status()` INVALID for an unclosed one-quote Python string, `continuation_indent`,
`CmdArg.index` as a property, `Module.members`, `completion/command.py` and
`python.py` (renamed in T3.0), parser merging adjacent text and rejecting unquoted
globs/`~` until T3.6, E501 ignored in tests, `STATE_VARS`. Perf miss (2.7 ms p99 on 2 kB
against 1 ms): budget restated per keystroke and met with line-start checkpoints
(decision 44, A§13.8), T4.1–T4.2. Defects: T3.0.


## M3 — Unix words, redirections, stdin values

- [x] T3.0 M2 review fixes
- [x] T3.1 Frame classes per kind
- [x] T3.2 Scanner handlers as modules
- [x] T3.3 Conversions (`runtime.convert`)
- [x] T3.4 Word expansion (`runtime.expand`)
- [x] T3.5 Parser: words and env assignments
- [x] T3.6 Lowering of words and env assignments
- [x] T3.7 XonshBackend redirections
- [x] T3.8 Temp files and `Ops.run` streams
- [x] T3.9 Redirection syntax
- [x] T3.10 `|&` and `! p`
- [x] T3.11 Pure-U SPEC lines end to end

Lessons from M2 that apply here: glob and tilde errors live in the parser until T3.6;
`W_TEXT` is bare source text (glob and tilde active); `ENV_ASSIGN`, `REDIR` and
`CAPTURE` tokens exist without AST nodes so far; tokens are in emission order, not
strictly in source order (A§7.6). `$(…)`, `@(…)` and captures stay "not implemented
yet" in the parser (M5, M6).

### M3 review (outcome)

Accepted with fixes. 1948 tests (28 s, of which e2e ≈ 24 s), `-m perf` 5/5, ruff and
mypy strict pass. T3.1–T3.2 did what they promised: one frame class per state shape,
handler modules with a DAG of imports, no duplicated helpers; the scanner reads more
simply than after M2. Deviations accepted and in ARCHITECTURE.md: `glob=False` on
`expand_word`/`Ops.word` for `NAME=value` (decision 45), "exactly one string" in
`Ops.cmd`, the lazy `TempDir` with `TempFiles` and `Session.close` at exit, `|&`
skipping the stderr capture of its command (now part of a general rule, T4.0 fix 4),
`RedirectError` without xonsh's prefix, `in_header` on the two frame classes that have
it, `touch` ignoring non-P frames, compact `sexpr` forms, the `$(x)` examples in three
tests (they must change again in T5.8). Rejected: here-string files made while words
are expanded and adopted by `run` through their directory (T4.0 fix 3). Findings
ruled: `<<<` is not globbed (decision 47); xonsh's refusal of stdout redirected
mid-pipeline and of one fd redirected twice becomes a compile error (decision 46);
`1>&2` ignoring a later `2> f` is documented with decision 28. No workaround before the
own runtime. Defects: T4.0 (a redirection alone crashes the parser; found by fuzzing
`compile_xoxo`, now a property).

Lessons: a "not implemented yet" example must be a construct outside the MVP (`?>`,
`{a,b}`), or the next milestone rewrites the test; a hypothesis property "compiles or
raises `XoxoSyntaxError`" over the fragment grammar finds crashes that tables miss;
e2e tests dominate the suite's time (A§15): one `xoxo -c` per behaviour that needs a
real process, several statements per run.


## M4 — Completion engine

- [x] T4.0 M3 review fixes
- [x] T4.1 Resumable scans (`syntax.scan_cache`)
- [x] T4.2 Cached analysis (`Analyzer`)
- [x] T4.3 Sources and result types
- [x] T4.4 Ranking
- [x] T4.5 Insertion and quoting
- [x] T4.6 Providers: commands, env, users
- [x] T4.7 Provider: paths
- [x] T4.8 Provider: Python static
- [x] T4.9 Provider: carapace
- [x] T4.10 Routes
- [x] T4.11 Engine
- [x] T4.12 `xoxo --complete`
- [x] T4.13 REPL completion
- [x] T4.14 Budgets F2, F3, F5–F7

Lessons from M2 that apply here: spans are buffer-relative; `EnvVar` and `User` spans
cover the name only; `CmdArg.prefix` is the whole word (a provider that completes
`--format=%` splits it); a word with a substitution has `value=None` and a raw prefix
(A§13.1, A§13.6); Python providers must handle `Names`, `Attr`, `Typed(str | Result)`,
`Module(dotted, members)`; contexts never depend on runtime state, candidates do.

### M4 review (outcome)

Accepted with fixes. 2445 tests (40 s), `-m perf` 21/21, ruff and mypy strict pass.
The design held: one scanner feeds analysis, one provider per context, contexts never
read the runtime, and the round trip through the compiler pins insertion for hostile
names in every quote context. `--complete` on about 150 tricky inputs gave the expected
kind every time. Deviations accepted and in ARCHITECTURE.md: `ProviderResult.ordered`
and `.prefix`; aliases routed as typed (A§13.3); `completion` importing `config`; dict
reads instead of `inspect.getattr_static` (A§13.5); carapace's measured behaviour
(A§13.4); `Engine.context()`; a failing provider is a marker (now any failure in
`complete`, T5.0 fix 5); the scanner fix for `a\ #b`; the T4.0 extras. Changed:
the stored `raw` flag on `Redir`/`EnvAssignVal` becomes a `word: Word` on every word
context, from which `raw` and `tilde` are derived (fix 1); `Engine.warm_up()` returns
no thread and runs in the shell's warm-up thread (fix 5); routes give at most one
provider (fix 2). Findings ruled: xonsh's `CommandsCache` is not thread-safe (a Tab
during the warm-up can see the old, empty index; no corruption under the GIL); xoxo
serializes its calls with a lock rather than giving up the warm-up thread (A§10.6,
A§13.7). F2 is exceeded only by command names with an empty or one-letter prefix (5.3k
names: 33–38 ms p95 here); a quoting fast path brings it to 24 ms, streaming is the
next step if needed (A§13.8). Defects: T5.0 (a `\~/` word lists and inserts the home
directory; a metaclass hook runs during Python completion; carapace sees neither the
session's environment nor `/dev/null` as stdin; `$HOME/…` words of carapace commands
and command names with `/` complete nothing).

Lessons: a flag computed from decoded text loses what the source said (an escaped `~`
decodes like a real one): keep the source word (`Word.raw`) next to the value and derive
flags from it; a round-trip test is only as good as its typed-prefix table (it had no
`\~/`); a trap test must put the trap on every object the code inspects, the
descriptor's class included; perf thresholds at 3× hide a budget already missed: read
the measured p95, not only the verdict; anything a subprocess sees (env, stdin, cwd)
must come from the session, not from `os`.


## M5 — Python side

- [x] T5.0 M4 review fixes
- [x] T5.1 Positions: `PosMap` and byte columns
- [x] T5.2 Parser: Python statements, `$NAME` and `$?` in P
- [x] T5.3 Rewriting P regions (`compiler.prewrite`)
- [x] T5.4 Lowering P regions: parse, remap, substitute
- [x] T5.5 `$ L` and `?(L)`
- [x] T5.6 `@(X)`
- [x] T5.7 Destination and subshell
- [x] T5.8 `$(L)` and `Ops.capture`
- [x] T5.9 Effect rule and display
- [x] T5.10 Errors at xoxo positions
- [x] T5.11 M5 end to end

Lessons from M1–M3 that apply here: the scanner already handles every P form (M2): if a
task seems to need a scanner change, stop and report; the parser trusts the frames
(where `$ ` is legal, where a header ends) and does not re-derive them; tables over
token kinds (`_REDIRECTS`, `_JOINS` in the parser) keep the grammar readable; every
compile path keeps the property of T4.0 ("compiles or raises `XoxoSyntaxError`"), and
each task adds its fragments to it; a "not implemented yet" example in a test must be a
construct outside the MVP (`?>`, `{a,b}`); e2e only where a real process or terminal is
needed (A§15). Out of M5 and still "not implemented yet": value pipes, `&&`/`||`,
groups, `&`, captures (M6). Failure rules are M6: every U statement stays unchecked, as at the
interactive top level, except that `$(…)` raises (decision 18) from T5.8. Completion
already handles `$(…)`, `@(…)`, `$?` (contexts, the paths marker, carapace not asked
about such a word): M5 changes no completion rule; `$X = …` and `$EDITOR = "vim"`
statements are P, which the "second word" quoting already covers (A§13.6).

### M5 review (outcome)

Accepted with fixes. 2825 tests (50 s), `-m perf` 21/21, ruff and mypy strict pass. The
whole suite also passes on Python 3.12.16 and 3.13.18 (the position and caret tests are
not gated by version; only the t-string rows of `test_pylex.py` are), and the error
reports of the E5 scenario, a failed `$(…)` in a function and an unset variable are the
same on 3.12, 3.13 and 3.14: 3.12 support stands (decision 6). The design held: one
reader of P pieces serves the module and `@(…)`; positions move to the source before
the holes are substituted, so each hole carries its own span and Python draws its own
carets on the xoxo line (E5 reproduced); the effect and display rules match decisions
18 and 21; `$(…)` restores cwd, environment, dirstack and umask and turns `exit` into a
status. Deviations accepted and in ARCHITECTURE.md: `Text` pieces with spans (A§6.2),
`rewrite` without `src`, `compiler/lower_u.py` with a callback for `@(X)` (A§5.3), one
`_region` reader and "empty statement" (A§8), the two scanner fixes (A§7.3), the T5.0
extras (keyword-named commands quoted, A§13.6), `report(exc, *, interactive)` and the
shared `location_lines` (A§11). Defects (T6.0): a comment inside `?(…)`, or on its own
line between the lists of `$(…)`, is a syntax error; `f"{$HOME=}"` prints the
placeholder (`__xh0__='/h'`); the subshell deep-copies the whole environment (9.3 ms per
`$(…)` on xonsh's 277 variables, and `PROMPT_FIELDS` cannot be copied); `echo @()` runs
`echo` with no argument (the wrapping parentheses make an empty tuple); the caret finder
skips a frame whose instruction has no position instead of using its line; three small
duplications. Ruled: the one-line `CommandError` rule at the prompt reads `co_name ==
"<module>"`, so a failure inside a nested `$(…)` (a lambda) at the prompt gets carets:
accepted (A§11). A user name `__xh0__` would be taken for a placeholder: reserved by the
docs; a diagnostic can wait (M7).

Lessons: a rewriting that adds text (the parentheses of an `expr` region) can make legal
what the user did not write: test the empty form of every bracket; anything Python
copies from the source text into a value (`f"{x=}"`) shows the rewritten text; a
snapshot measured on FakeBackend's five variables says nothing about xonsh's 277:
measure state copies on the real backend; a version claim needs a run on that version
(Conventions now say how).


## M6 — Chains and semantics

- [x] T6.0 M5 review fixes
- [x] T6.1 Lists: `&&`, `||` and `@ X`
- [x] T6.2 Failure rules: `O.check` and statement wrapping
- [x] T6.3 Destination with redirections and `Ops.subshell`
- [x] T6.4 Groups
- [x] T6.5 Value pipes: parsing and rewriting
- [x] T6.6 Value pipes: lowering `|>`
- [x] T6.7 `<|` and `|$`
- [x] T6.8 Capture forms: syntax (`![…]`, `!(…)`, flags)
- [x] T6.9 Capture forms: lowering and runtime (`O.result`, `$(` flags)
- [x] T6.10 Background: `p &`, `!(p)`, `Job`
- [x] T6.11 M6 end to end

Lessons from M5 that apply here: the scanner already emits every M6 token (check with
`xoxo --dump tokens -c '…'`): if a task seems to need a scanner change, stop and report,
and after any scanner change run the rule-1, statement-start and scan-cache properties
with extra seeds (`--hypothesis-seed=1` to `6`). In the parser, `_ulist` (to become
`_list`) is where operands, `@ X` tails and groups attach, and `_PIPELINE_ENDS` /
`_NOT_IMPLEMENTED` say what is still refused: each task removes its own rows and no
other. In the compiler, `_Substitution.visit_Expr` (`lower.py`) and `ULowering.ulist`
are where display, the effect rule, `O.check` and the interactive/script split are
decided; nothing else may test `interactive`. `Ops.capture` already turns `SystemExit`
into a status and passes a non-`Result` value through; decision 57 removes that (T6.9).
FakeBackend writes a command's scripted stdout to the live fd 1 when it has no `out`
target, so captures and group redirections can be tested without processes. Lowering
stays one code path per form (no fast paths: execution speed is not a goal); every new
compile path joins the "compiles or raises `XoxoSyntaxError`" property. Still "not
implemented yet" after M6: `{a,b}`, `! ( … )`, `&` on lists and groups (decision 8).

Specified on 2026-11-17, not implemented, for the M6 review to put in its fix task:
decisions 41 (call at statement start is P), 51 (`CommandError` base class), 52
(reserved xonsh forms), 53 (mode after `;`), 54 (`.returncode`, `.pipestatus`; about 15
uses in `src/`), 55 (`$LAST_RETURN_CODE`), 58 (decorator aliases), 59 (`~` after `=`),
60 (prompt), 61 (named redirections). Do not implement them in M6 tasks. Decision 57
(capture forms) **is** M6: T6.5 adds its "ends in U" check, T6.8–T6.10 implement the rest
(rewritten on 2026-11-17; they replace the former "target-less captures" and
"`?(p &)`" tasks).

### M6 review (outcome)

Accepted with fixes. 3391 tests pass (1 skipped, 6 xfailed, 56 s); `-m perf` 21/21,
four runs on 3.14 and one on 3.12, none flaky (the T6.2 failure did not come back);
hypothesis seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 2747
tests each; ruff and mypy strict clean. On Python 3.12: 3383 passed, 9 skipped, 6
xfailed. The exit criteria are met: every SPEC §14 line in the MVP is lowered and runs
(`test_every_spec_line_is_lowered`), and the failure-rule and display tables pass. The
design held: one `_list` reader serves statements, `$(…)`, `![…]`, `!(…)` and groups;
value pipes are pieces of the region and are folded after Python has parsed it
(Appendix A), so their precedence is Python's; each capture form has one mechanism
(decision 57) and no threadable guessing is left; `Job.wait` is the one place where a
background pipeline sets `$?`.

Deviations accepted and recorded in ARCHITECTURE.md: T6.10a (decision 62);
`PRegion.ends_in_u` (A§6.2, A§9.2); the `(` of a call is never a guard (A§8); an `@ X`
tail in `$(…)`, `![…]`, `!(…)` is an error (decision 57: the list ends in U); `![` and
`!(` in an f-string field get Python's own error (A§7.4); the `![`/`!(` half of rule 6
is tried before rule 4 (A§7.3); a trailing redirection with no target is `INVALID`
(A§12); `Result` is a hand-written class (A§6.4); FakeBackend writes a command's stderr
to the live fd 2; `XONSH_INTERACTIVE=False` until `setup_interactive` (A§10.6); the
`&` messages (A§8); the 6.9 ms subshell snapshot (A§10.3); a last operand `! p` is
never checked (A§9.5). Turned into a fix: the unchecked P statement whose chain ends in
U, left open by T6.7 (decision 63, T7.0a).

Defects (T7.0a): a group's lists are checked in every operand; a group as a chain
stage (`(…) |> f`, `(…) <| x`, `x |$ (…)`) raises, ignores its stdin or is "not
implemented yet"; `JOB_OPEN` is missing from the guard openers; a P statement that is a
chain ending in U is never checked; token kind names in "not implemented yet" messages
(found by fuzzing); `&& a` names `&`. Tidying (T7.0b): the single-pipeline match and the
delimited-form reader are written three times each in the parser, steps (1)–(2) of
`run` twice in `Ops`; `Rewritten.pipes` is dead; module docstrings are stale; a test
run leaves about 50 empty `/tmp/xoxo-*` directories. Found by trying the shell:
`$ @thread echo hi` runs and `$ @error_raise false` prints a xonsh traceback (decision
64); a command not found prints three lines from xonsh, one localized (decision 70);
`echo hi | xoxo` warns "Input is not a terminal" and draws prompts (decision 69).

Lessons: a set of token kinds spelled in two places drifts (`_OPENERS` missed
`JOB_OPEN` when `!(` came): derive such sets from `syntax.tokens`; a lowering path that
ignores keyword arguments it is given (`_run` dropped `capture` and `stdin` for groups)
passes every test that does not combine them: when a node kind is allowed in a new
position, add one row per keyword of that position; fuzzing finds messages nobody would
write a row for, so the fuzz property should also check the messages; trying the
language at the prompt as a user found a third of the defects: each milestone's last
task should include a few minutes of that.


## M7 — Shell complete

- [x] T7.0a M6 review fixes: defects
- [x] T7.0b M6 review fixes: tidying and test hygiene
- [x] T7.0c `Result` names, `CommandError`, `$LAST_RETURN_CODE` (decisions 54, 51, 55)
- [x] T7.0d Statement starts: calls, `;`, decorator aliases (decisions 41, 53, 58, 64)
- [x] T7.0e Unix words: xonsh forms, `~` after `=`, named redirections (decisions 52, 59, 61)
- [x] T7.1 rc file and configuration
- [x] T7.2 Prompt
- [x] T7.3 History and auto-suggest
- [x] T7.4 Tab on an empty command name
- [x] T7.5 Background jobs at the prompt
- [x] T7.6 Scripts: ^C and standard input
- [x] T7.7 Errors at the prompt: `$?` and command not found
- [x] T7.8 Signals and the temp directory
- [x] T7.9 Completion follow-ups
- [x] T7.10 Reserved placeholder names
- [x] T7.11 README and manual scenarios
- [x] T7.12 CI
- [x] T7.13 M7 end to end

The T7.0 tasks come first and in order: T7.0c–e implement the PO's decisions of
2026-11-17 that M6 left out (41, 51–55, 58, 59, 61; 56 and 60 are T7.1 and T7.2), so
that the shell the rest of M7 polishes speaks the final language. After T7.0e no
`.rc`, `.rcs`, `<rc=`, `?(` or "Today …" remark is left in `src/`, `tests/`, `XONSH.md`
or ARCHITECTURE.md (except the `?(` error row of `test_parser.py`). Each task that
changes a behaviour named in `XONSH.md` updates that row in the same commit.

Decisions 67 and 68 wait for the PO; T7.7 and T7.6 implement their interim choice
behind one function each, so that the other options are a one-function change. Decisions
62–66, 69 and 70 are light and implemented as written in A§17.

From M6 for M7 implementers: `ULowering` (`lower_u.py`) and `_Substitution`
(`lower.py`) are the only places that decide checks and display; `Ops` builds every
`Result`; `XonshBackend` is the only module that imports xonsh, so anything about
xonsh's job table, aliases or messages goes there, behind `Backend` methods that take
and return plain data (A§10.5). The REPL is tested with ptk pipe input (`tests/e2e/
test_repl.py`); things a pipe cannot show (terminal ownership, ^Z, the y/n question,
notices between prompts) also get a manual agent-tui scenario in `tests/e2e/README.md`
(T7.11). After any scanner change run the rule-1, statement-start and scan-cache
properties with `--hypothesis-seed=1` to `6`.

### M7 review (outcome)

Accepted with fixes; **the MVP is complete**. Runs of the review (2026-11-18): Python
3.14, 3707 passed, 1 skipped, 6 xfailed (97 s); Python 3.12, 3699 passed, 9 skipped, 6
xfailed; `-m perf` 22/22 three times (3.14 twice, 3.12 once), none flaky; hypothesis
seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 2916 passed each;
ruff, ruff format and mypy strict clean; a full run leaves the count of `/tmp/xoxo-*`
unchanged. The exit criteria hold: no `.rc`, `<rc=`, `?(` (but the parser's error row)
or "Today" remark is left; the suites and budgets pass on 3.12 and 3.14; T7.12 ran the
CI steps in a clean clone; the manual scenarios pass on 3.12 except scenario 11 (the
bottom toolbar), which agent-tui cannot draw and the PO checks in a terminal
(decision 79). Every item of A§18 "In" is built.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): scripts through `-c` and
stdin; the REPL through agent-tui on 3.14 and 3.12 (prompt, Tab question then `n`, ^C,
`y`; path menus; job notices; `!(…)` jobs; a block; ^Z, `jobs`, ^D twice, `fg`, ^C;
errors and `$?`; `cd -`; `history`; `x |> len`; hang-up with a running `sleep` leaves
no process and no temp dir). The design held: `XonshBackend` is still the only module
that touches xonsh, and every M7 behaviour that needed xonsh's internals sits behind a
`Backend` method or an alias change there, pinned by compat rows; the `last_result`
setter keeps `$?` and `$LAST_RETURN_CODE` one; `shell.execute` holds every script
entry point and the one function per interim decision (67, 68) that T7.6–T7.7 asked
for; markers left the menu without touching the engine (`on_markers`).

Deviations accepted and recorded in ARCHITECTURE.md: T7.5 wraps xonsh's
`print_one_job` and has its own ^D check (decision 80, A§10.6, A§12); T7.6's ^C logic
lives in `shell.execute` (`guarded`, `_interrupted`; `cli` cannot import the runtime);
T7.7 uses `locate_executable` (decision 82) and pins `$SUGGEST_COMMANDS` and
`$XONSH_SHOW_TRACEBACK`; T7.8's handlers replace xonsh's (decision 83); T7.9 shows
markers in the bottom toolbar (decision 79), does not stream F2 (12.5–13 ms median,
14–17 ms p95 for an empty or one-letter prefix) and asks carapace about a `${X:-`
default for a command it knows (A§13.3); T7.10's `RESERVED_NAME` lives in
`syntax.keywords` (the parser cannot import the compiler; A§5.3); T7.11's README uses
`which` because S§14's `$ type ls` fails (decision 87, for the PO); T7.0c's
`$LAST_RETURN_CODE` is exported to children, as xonsh does (decision 77); T7.0d leaves
`?(ls)` at a statement start to Python's "invalid syntax" (`?(` was never xonsh's;
A§20); T7.1 resets `$?` after the rc (decision 81); ^C at the Tab question counts as
"any other key" (A§12); `job_mark` of a job xonsh already cleared is `+` (A§12). The
tilde after `a=` listed as open by T7.0e is escaped since T7.9 (`a=\~x`; the round-trip
alphabet has `=~`). The README's "atuin works alongside" was wrong (atuin needs shell
hooks): corrected by this review.

Turned into fixes (T8.0): a failed `$(…)` drops what it captured
(`CommandError.output` is `None`, decision 78); `jobs` and `fg` print xonsh's job
dicts, and `fg` then ^C leaves `$?` at 0 (decision 74); after ^R, Enter only ends the
search and the next Enter inserts a newline (decision 76); a history file whose
directory disappears makes ptk raise at the next save; `history` prints xonsh's "backend
is not ready" text (decision 72); a command not found ignores `2>/dev/null`, and `x`,
`export`, `alias` get no hint (decision 73); `cd -` prints nothing (decision 75); test
isolation of HOME and XDG only for tests that boot xonsh (the T7.3 incident); the
prompt's "reported once" flag is a class attribute; `analyze._OPENERS` spells the
opener texts a second time.

Lessons: the manual scenarios said "`jobs` lists it", and a list that was a Python
`repr` passed: a scenario names the exact text to see. A wrapper around one
third-party function, pinned by a compat row (T7.5), costs less than toggling global
state and keeps xonsh's other duties. Isolation that only some tests request leaks
through the first script that runs outside them: make it autouse. A library's "safe
mode" is a claim to test with the trap namespace before designing on it: jedi's runs
user code (A§13.9).


## M8 — Highlighting and Python inference

- [x] T8.0a M7 review fixes: errors and commands
- [x] T8.0b M7 review fixes: job lines
- [x] T8.0c M7 review fixes: line editing, history file, `cd -`
- [x] T8.0d M7 review fixes: test isolation and tidying
- [x] T8.1 Highlighting classes (`syntax.highlight`)
- [x] T8.2 Highlighting in the REPL (`shell.lexer`, shared scan, F8)
- [x] T8.3 jedi: measurement and design check
- [x] T8.4 Shadow Python (`completion.shadow`)
- [x] T8.5 jedi provider
- [x] T8.6 jedi through value-pipe stages
- [x] T8.7 Smart case
- [x] T8.8 M8 end to end

The first post-MVP milestone, in the PO's order (highlighting, completion, then
nested blocks). The T8.0 tasks come first and in order. T8.1–T8.2 (highlighting) and
T8.3–T8.6 (jedi) are independent of each other but are done in this order; T8.3
writes no product code: it measures and settles decision 85 before T8.4–T8.5 build on
it, and if it changes the design it updates A§13.9 and the Done lists of T8.4–T8.6 in
the same commit (stop and report instead if the change is large). T8.7 is last and
small: decision 86 waits for the PO's confirmation like every "light" decision,
so it is built as the interim.

From M7 for M8 implementers: `XonshBackend` stays the only importer of xonsh, and
user-facing text comes from xoxo's layers (T8.0a moves the last piece out of the
backend); jedi is imported only by `completion/providers/jedi.py`, never before the
first prompt (F5), and no object of the session reaches it (P2, decision 85). Every
manual scenario names the exact text to see. Never run anything against the real HOME:
tests have an autouse isolation after T8.0d, and every manual run uses temp
`HOME`/`XDG_*`/`TMPDIR` (`tests/e2e/README.md`, Setup). After a scanner change, run the
rule-1, statement-start and scan-cache properties with seeds 1–6 (M8 does not plan
one).

### M8 review (outcome)

Accepted with fixes (T9.0a–c). Runs of the review (2026-11-18): Python 3.14, 4176
passed, 1 skipped, 4 xfailed (124 s); Python 3.12, 4168 passed, 9 skipped, 4 xfailed
(123 s); `-m perf` 53/53 on 3.14 (51 s), 51/53 on 3.12 (55 s: F2's `cmd-` and empty
rows, 118–140 ms p95 against 90, fail when they run after the jedi rows and pass alone,
24 ms; jedi's heap in the cycle collector, fixed by T9.0c); hypothesis seeds 1–6 on
`tests/syntax`, `tests/completion` and `tests/compiler`, 3282 passed each; ruff, ruff
format and mypy strict clean; a full run leaves the count of `/tmp/xoxo-*` unchanged.
The exit criteria hold but `-m perf` on 3.12; the gaps below are turned into fixes.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): the REPL through agent-tui
(ANSI codes of `ls -la | grep py && x = 1`, `if True: y = $(ls -1 | wc -l) |> int  # n`,
`echo "a $HOME" @(x) e> f`; `pathlib.Path("x").re⇥` lists `read_bytes`, `read_text`, …;
`os.getcwd().spl⇥`, `os.path.join("a", "b").spl⇥`, `os.environ.get("HOME").spl⇥` list
nothing); the REPL in a pty (the first prompt in 240 ms with jedi on or off: F5 holds;
^D 0–2.5 s after it, during the warm-up on an empty jedi cache, about 150 runs); the
provider in-process (traps, imports, GC pauses, memory); the highlighting window
property with 20 000 extra examples; a 10 kB bracketed literal at the prompt.

The design held: jedi is imported by its provider only and after the first prompt;
`syntax.highlight` is a pure function of the scan; the lexer and the analyzer share one
`ScanCache` safely (a snapshot replaced whole); the shadow is a function of the text
(P1, P8 green); smart case is one function (`rank.tier`) that every in-process provider
calls.

Deviations accepted and recorded in ARCHITECTURE.md: T8.2's `spans(text, result,
start, end)` window per statement instead of one reading and a bisect per line (A§12.1,
decision 90; correct: every checkpoint resets the reading, and no scanner error crosses
a line; T9.0b fixes its cost on one long statement); T8.5 declares a module only when
jedi reads it from a file (decision 89; T9.0a adds frozen modules); T8.6 types a Unix
pipeline and a `|$` stage as `str`, which S§3.2 and S§6.2 say (the task said `Result`);
T8.0b leaves ended jobs out of `jobs` (decision 74); jedi's worker is a thread of its
own rather than A§13.9's `ThreadPoolExecutor` (the interpreter joins an executor's
threads at exit); T8.1's class `p.variable` and the group's parentheses as
`u.operator`; T8.7 leaves carapace's values on exact matching; the default colours
(decision 84, for the PO: weak spots measured in A§12.1).

Answers to the points the orchestrator raised: `-m perf` at 50 s is fine for CI but not
for every task: the conventions now ask for it on budgeted paths and at a milestone's
end, and T9.0c removes the repeated warm-ups (target ≤ 25 s). F4's 450 ms threshold is
the project's 3× rule and stays; typing during the warm-up keeps every key (p95 21–29 ms
on a first session), and its worst stalls are full GC collections holding the GIL
(83–93 ms on 3.12, under 26 ms on 3.14), which no thread priority, step size or yield
reaches; after the warm-up, every full collection walks jedi's 400 k objects (F2's 5k
names: 24 → 108–140 ms p95 on 3.12). The cheap fix is `gc.freeze()` after jedi's import
and after each warm-up shape: measured, F2 back to 20–23 ms and the worst warm-up pause
77 → 29 ms on 3.12 (30 → 10 ms on 3.14); T9.0c does it, and decision 88 (a helper
process instead) is for the PO. The hidden imports are wider
than recorded (package `__init__`s run) and the `_is_read` filter misses frozen modules:
T9.0a. The flaky ^C test was the test's own race: it read `/proc/<pid>/cmdline` of
children that can end in between (xonsh's `uname -p` at startup, the `echo` of
`$(echo a)`), and in the `[code]` variant matched "sleep" in a not-yet-exec'd child's
copy of the shell's command line; fixed by the review (one `wait_for_child` helper for
the three tests that polled `/proc`, by argv[0], skipping vanished children).

Turned into fixes (T9.0): `os.…().⇥` and every frozen stdlib module give a marker
instead of candidates; `cls in (list, …)` runs a user metaclass's `__eq__` and
`env_is_sequence` a user `__class__` (P2); jedi's `__import__` of a compiled module runs
its packages' `__init__.py` and swaps `sys.path` (P2, decision 85); a long bracketed
statement re-read for every visible line (171 ms per keystroke at 10 kB); `-m perf` 50 s;
^C in the first half second of a script prints a traceback (decision 68); ^D during the
warm-up left the process alive in 2 runs of about 150 (cause not found: SIGABRT with
the fault handler printed nothing, so the end of finalization); `cd -` before any `cd`
prints `$PWD` (decision 75); jedi's heap slows every later in-process completion on
3.12 (`-m perf` fails two F2 rows there); a stale docstring and a substring test.

Lessons: a trap list covers every protocol a check can reach, not only attribute access:
`==` through a metaclass and `isinstance` through `__class__` were both missed and one
new trap found both. A rule about loaders measured on the modules the tests use
(`pathlib`, `subprocess`) missed the most common one (`os` is frozen): a row per kind of
loader. "No import" needs the import system's rule that a submodule imports its
packages first. A cost bounded "per statement" is tested with the worst statement (one
long literal), not only with typical text. A budget is measured in the process as the
user has it: F2 passed alone and failed with jedi warmed up beside it. A flaky test may be the test: three copies of
one polling loop had the same race; one helper now.


## M9 — One-line nested blocks

- [x] T9.0a M8 review fixes: what jedi is told and what it may import
- [x] T9.0b M8 review fixes: highlighting per statement
- [x] T9.0c M8 review fixes: `-m perf` time, jedi's heap and GC, ^C at startup, ^D during the warm-up, small fixes
- [x] T9.1 Design: one-line nested blocks (an Opus session, no code)
- [x] T9.2 Scanner: what may follow a header colon or a `;`
- [x] T9.3 Python's messages and warnings at source lines
- [x] T9.4 The nesting plan (`syntax.nesting`)
- [x] T9.4c Tests in parallel (`pytest-xdist`)
- [x] T9.5 Nested lines lowered
- [x] T9.6 Completion and highlighting after header colons
- [x] T9.7 jedi: the line's headers in the shadow (optional)
- [ ] T9.4b U after a header colon at top level (only if decision 94 is answered U; after M10's T10.0a when it comes)
- [x] T9.8 M9 end to end

The PO's third post-MVP wish: Coconut's statement nesting
(`with open(p) as fh: for line in fh: print(line.rstrip())`, `if a: if b: x()` then
`else:` binding to the innermost header). S§2 ("One-line blocks") stated it in three
sentences before T9.1; decision 38 kept it out of the MVP. It changes the language, so
it starts with a design task.

Order: the T9.0 tasks were independent of T9.1; a Sonnet implementer did them (a, b,
c) while T9.1, which wrote no code, ran in its own Opus session. T9.1's design is in
`NOTES/2026-11-18_nested-blocks-design.md` (questions, options, probes of Coconut 3.2.0
and xonsh) and folded into SPEC §2, §10, §14, §15 and A§7.3, §8.1, §9.2, §13.9, §17
(decisions 91–96). The PO was not there to answer: T9.2 and later build the
interims, and the two decisions that are the PO's are built so that the answer is
cheap. **93** (ambiguous `else`) is built as an error with its final wording, which
refuses exactly the disputed texts, so either alternative later changes no working
program. **94** (mode after a header colon) needs nothing: its interim is today's
behaviour; if the PO answers U, T9.4b is added after T9.6.

Then: T9.3 is independent and may come first; T9.2 → T9.4 → T9.5 → T9.6 → T9.7 →
T9.8. T9.7 is optional (decision 96, light): drop it if time is short, and T9.6's rows
for header-bound names stay markers.

From M8 for M9 implementers: jedi is imported by `completion/providers/jedi.py` only,
never before the first prompt (F5), and after T9.0a it imports nothing itself;
highlighting reads statements between checkpoints (decision 90), so a change to where
checkpoints fall shows in F8; every manual run uses temp `HOME`/`XDG_*`/`TMPDIR`
(`tests/e2e/README.md`, Setup). After T9.0c, `-m perf` takes about 30 s (29 s on 3.14,
32 s on 3.12): run it on budgeted paths and at the milestone's end, as the conventions
say. The ^D "hang" of the M8 review was the harness's race, not xoxo's: a pty reaches
EOF before the child is reapable, so a test that reads a pty to EOF polls `waitpid`
(up to 10 s) rather than calling it once (`tests/e2e/test_pty.py`).

From T9.1 for M9 implementers: Python parses every block; xoxo decides only the depth
of each line (`syntax.nesting`, A§8.1), and a text with no nest point must lower
exactly as before (golden table unchanged). The scanner gains no state that crosses a
line: checkpoints and the highlighting window (decision 90) stay as they are. Run the
rule-1, statement-start and scan-cache properties with seeds 1–6 after T9.2, and
`-m perf` after T9.2 and T9.7. The golden table, the "no nest point, no change"
property and the collapse property land with the rewriting (T9.5), not after it.

### T9.4b U after a header colon at top level (only if decision 94 is answered U)

Outline, to detail then: `scan_p._header_colon` keeps the line's default (U for a top-level
line of a U file) instead of P; P2's target errors then apply after a colon; rows in
`test_statement_start.py`, `contexts.py` (`CmdName` after `for f in fs: ¦` at top
level), `test_highlight.py`, the golden table (`for f in fs: rm @(f)` runs `rm`); SPEC
§2 (a sentence on the mode after a colon, which T9.1 left out) and §14, decision 94's
row, XONSH.md §2. After T9.6.

### M9 review (outcome)

Accepted with fixes (T10.0a–c). Runs of the review (2026-11-18, `-n auto`, 8 cores):
Python 3.14, 4712 passed, 1 skipped, 4 xfailed, 1 failed (73 s); Python 3.12, 4702
passed, 9 skipped, 4 xfailed, 3 failed (75 s). The failures were flakes under load:
`test_carapace.py`'s two real-carapace rows (the 2 s keystroke timeout on carapace's
first `--list` in a fresh temp HOME, 0.4 s unloaded; also seeds 3 and 6) and
`test_ctrl_c_at_startup_is_a_silent_sigint_death[0.05]` (a real defect: T10.0b). The
review gave the carapace rows a 30 s timeout; after it, four parallel runs on 3.14
(4713 passed, 1 skipped, 4 xfailed each, 71–74 s) and one on 3.12 (4705 passed, 71 s)
were clean, and seeds 3 and 6 too. `-m perf` 40/40 on 3.14 (31 s) and on 3.12 (34 s);
hypothesis seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 3797
passed each on 3.14 (but the carapace row, fixed) and 3789 passed each on 3.12; ruff,
ruff format and mypy strict clean; the runs left the count of `/tmp/xoxo-*` unchanged
(2544 empty ones from before 2026-11-18 01:21, older runs').

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): `xoxo -c` with the SPEC §14
lines and twenty more nested lines (`for i in range(3): if i % 2: print("odd", i);
print("x")` runs both calls in the inner block; `def f(x): if x: return $(echo yes)`;
`class A: def f(self): return 1`; `async def f(): async for x in g(): print(x)`;
`while True: if True: break` ⏎ `else: …` (the `if`'s); f-string, slice, lambda, dict
and walrus colons in headers; a backslash after a colon); scripts (the traceback of
`1 / x` on line 3 under a nested header, `line 1, in f` inside a nested `def`, the
`SyntaxWarning` at its source line, a `TabError`); `--complete` after nested colons
(`CmdName` after `$ `, `line.st` through jedi with the `with` and `for` headers);
`--dump python`; the REPL through agent-tui (scenarios 22 and 23 again; `for f in
["a", "b"]: echo @(f)` gives the effect error with the `$ ` hint; a `;` after `$ echo`
in a nested body stays in the inner block); ^C at startup with 8 busy loops beside it.

The design held: Python reads every block and reports every indentation error; xoxo
decides only depths (`syntax.nesting` is pure, 240 lines); a text with no nest point
lowers exactly as before (a copy of the old `rewrite` in the test); the collapse
property compares with Python's own AST; the scanner gained two fields that a line
start resets, no checkpoint and no frame, so F1 and F8 did not move; the shadow's
headers are a function of the text (P1) and source only (P2).

Deviations accepted and recorded: T9.0a's P2 trap rows live in `test_jedi.py` and
`test_python_provider.py` (`test_properties.py` has no P2 property; its "P2" is rule
4's target); T9.0b's `window()` returns the end of the last token past the end; T9.0c's
`-m perf` at 29–34 s against a 25 s target (the cold first Tab's subprocess, about 4 s;
A§13.8); T9.2's `a;\⏎` is now `a;` and a continuation, as in bash; T9.3's `]` row cannot
reach Python (the scanner's "unexpected `]`" comes first; tested with `if`/`else`);
T9.6's `;` after a header colon is `p.operator` (a separator takes the line's mode, P
there); T9.7's `case` opener is tested by rendering (a `case` follows a `match` of an
earlier line) and its A§5.3 row; T9.8 did not rerun scenarios 3–12 and 14–21 by hand
(M9 changed nothing in `shell/` or `runtime/`). Not accepted: T9.5's "`@ if b:` after a
colon is no nest point" (S§2 says `@ ` is valid everywhere: T10.0a) and T9.4c's
"a ^C during the import of `xoxo.cli` is not covered" (T10.0b).

Turned into fixes (T10.0): `@ ` before a compound header gives no header (`@ if True:
$ echo hi` is "`$ ` is not allowed here", `@ if True:` is `COMPLETE` for `status()`,
`if a: @ if b: x()` is Python's "invalid syntax"); a ^C in `cli.py`'s imports prints a
traceback, and once was lost (status 0); a header's comprehension target or lambda
parameter counts as a name it binds (T9.7); decision 93's hint speaks of "the loop"
and "the `if`" for a `try` inside a `for`; the plan's error is raised before the
parser reads the module, so it hides an earlier error; two spellings of the clause
keywords, two computations of "the source line of rewritten line N", and a dead
assertion in the collapse property.

Not a fix, for the direction session (A§20): xonsh's builtins (`aliases`, `evalx`,
`execx`, `compilex`, `events`, `printx`, `print_color`, `XonshError`, …) are names of
every session and `@ ⇥` offers them.

Lessons: a sigil that "is valid everywhere" is a row at every new statement start (the
review found `@ ` before a header by trying it after a colon; it had been broken at
line start since the MVP). A guard against an early signal covers the imports before it
too: the first line that runs decides, and Python's own start is the only window left.
A test that calls a real tool with the keystroke timeout tests the machine's load, not
the code: real-tool rows get a long timeout, and the budget rows measure speed. Run
the uv commands of a manual check with the real HOME (only xoxo gets the temp one):
`uv run` under a temp HOME drops the user's `exclude-newer` and rewrites `uv.lock`.


## M10 — M9 review fixes, then the direction session's scope

- [x] T10.0a M9 review fixes: `@ ` before a compound header
- [x] T10.0b M9 review fixes: ^C before `main`'s guard
- [x] T10.0c M9 review fixes: tidying (names a header binds, decision 93's hint, the order of errors, duplicates)

The M9 review's fixes. M10 ends with them (its review, below); the next milestone is
the direction session's to plan (the PO's post-MVP order ends with polish: A§18,
A§20, `NOTES/STATUS.md`). T9.4b (M9, only if decision 94 is answered U) is done first
when the answer comes: it changes what a statement after a header colon is.

Order: T10.0a → T10.0b → T10.0c (independent but for the files of T10.0c item 4, which
T10.0a also touches: `scan_p.py`). Run seeds 1–6 after T10.0a (scanner) and `-m perf`
after T10.0a and T10.0c (scanner, completion); the 3.12 suite in the last of them.

### M10 review (outcome)

Accepted; the review fixed its own findings (all small), so no fix task follows and the
next milestone is the direction session's. Runs of the review (2026-11-18, `-n auto`, 8
cores), before its fixes: Python 3.14, 4766 passed, 1 skipped, 4 xfailed (82 s); Python
3.12, 4758 passed, 9 skipped, 4 xfailed (85 s); `-m perf` 40/40 on 3.14 (30 s); seeds
1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`, 3839 passed each (28–29
s). After them: 3.14, 4794 passed, 1 skipped, 4 xfailed (87 s, again 66 s); 3.12, 4786
passed, 9 skipped, 4 xfailed (66 s); `-m perf` 40/40 on 3.14 (29 s) and on 3.12 (31 s);
seeds 1–6, 3866 passed each (26–28 s); no flake (one run counted 6 warnings, the next
only `test_pty.py`'s `forkpty` DeprecationWarning, as before); ruff, ruff format and
mypy strict clean; the runs left the count of `/tmp/xoxo-*` unchanged (2544 empty
ones, older runs').

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir): `xoxo -c` with `@ ` before
each kind of header (`while`, `def`, `class`, `try`, `match`, `async def`, `with`;
several spaces or a tab after the `@`), `@ else:` as a clause line, `if True: @ for x in
[1]: print(x)` ⏎ `else: …` (decision 93's error with T10.0c's hint), a block on the
next lines after `@ if x:`, `for i in range(2): @ if i: print(i)` ⏎ `@ else: …` (the
inner `if`'s), the order of the scanner's, the parser's and the plan's errors in
scripts; `--complete` and `--dump tokens`/`python` after `@ ` headers; the REPL through
agent-tui (`@ if True: $ echo hi`; `@ for i in range(2):` ⏎ and its block; `if a: @
else: b()` underlined red while typing, then its error; `@ for p in ps: p.na` Tab →
`name`; ^C at the prompt and during `sleep 30`, then `<returncode=130>`; `if True: @ if
False: print(1)` Alt+Enter `@ else: print(2)` → `2`; ^D, no temp dir left). ^C at
startup: a harness of the e2e row, 720 runs at 0.05–0.5 s with 8 or 16 starts at once
on 8 cores (A§12 "Scripts").

The work held: T10.0a is a few lines in `starts.py` and a span shift in `scan_p.py`
(the parser and `syntax.nesting` needed nothing, as its pitfall said) plus the shadow's
`OPEN_P` skip, which the task had not foreseen (jedi was given `@ for …`); T10.0b
closes the window the M9 review saw (no failure in xoxo's code in the review's 720
runs); T10.0c is as specified.

Deviations accepted and recorded: T10.0a's nesting skeleton keeps the `@ ` (the test
helper prints source text; `REWRITTEN` shows that the parser drops it); T10.0a's change
to `completion/shadow.py`, outside its files but needed by its item 6; T10.0b's `#
type: ignore[import-not-found]` on `_signal` (no stub) and its entry-module row found
with `find_spec` (an import would set `SIG_DFL` in the test process); T10.0c's
ordering rows in `test_parser.py` (where the parser's errors are tested;
`test_diagnostics.py` holds rendering) and its `HEADER_NAMES` table in
`test_shadow.py`.

Found and fixed by the review (with rows):

- Highlighting: after `@ ` a soft keyword was a name (`@ match x:`, `match x:` ⏎ `@ case
  1: f()`, `@ type X = int` gave `p.name`): `highlight.spans` keeps the statement start
  across an `OPEN_P` (A§12.1; `test_highlight.py`). T10.0a asked only for `@ if a: $
  ls`, a hard keyword.
- `match: int = 1`, `x = 1; match: int = 2` and `if a: case: int = 1` are valid Python
  that M9 refused ("the cases of `match` go on the next lines", "a compound statement
  cannot follow `;`", "`case` starts its own line"): a `match` or `case` followed by `:`
  gives no header (`starts._header`, for rules 1 and 5; A§7.3, decision 91; rows in
  `test_statement_start.py`, `test_highlight.py`, `e2e/test_scripts.py`).
- `test_main_restores_pythons_sigint_handler` passed whatever `main` did (the test
  process already has `default_int_handler`): it starts from `SIG_IGN` now and restores
  the previous handler.
- Weak rows: `@ async for …` checked only that a header colon exists, `@ x: int = 1`
  and `@ ifx = 1` only the markers, which hold with or without a header: a `HEADERS`
  table asks `classify_statement` for the header (16 rows); `INDENTS` gains `@ if a:`
  and `if a: @ for b in c:` (T10.0a item 3's "four spaces").
- `shadow._collect` had a dead branch (a `:=` target outside a comprehension is also
  its `Name` child, already collected): removed.
- A flaky row: `test_ctrl_c_at_startup_is_a_silent_sigint_death` at 0.05 s dies in
  Python's own start on a loaded machine (29 of 96 runs with 16 starts at once on 8
  cores, in `site`, `os`, `runpy` or `abc`; none with 8 at once). That start is out of
  xoxo's reach (T10.0b), so the row tries again, up to five times, after a death whose
  traceback names no file of the package; a status 0 (a lost ^C) still fails it.

Not fixes, for the direction session (A§20 polish candidates): `@if a:` (no space) is
read as a xonsh decorator alias with the value-pipe hint; Enter on the still-empty
first line of a block indents eight spaces; SIGINT at its default action until the
session is created, not until `main` (the imports of `_run` are the last window where
CPython can drop a ^C; not seen since T10.0b). Accepted as is: the scanner's errors
come before an earlier parser error (`> f` ⏎ `echo "abc` reports the quote of line 2;
as since M2, A§8.1).

Lessons: a sigil that is valid everywhere is a row in every reader of a statement's
first word, not only in the scanner: the shadow (found by T10.0a's implementer) and the
highlighter (found here) had their own. A soft keyword is a keyword only with what
follows it: a header rule for `match` or `case` needs its subject. A row that asserts
the state the test process already has tests nothing: start it from another state. A
timing row promises only what the code controls, and excuses the rest by evidence
(the files of the traceback), not by a longer delay.


## M11 — Everyday use

- [x] T11.1 Enter: a whole input runs from anywhere on its last line
- [x] T11.2 Suggestions and history: Alt+Right, Ctrl+Right, Up with a prefix
- [x] T11.3 Completion: one candidate, smart case through carapace, xonsh's builtins
- [x] T11.4 Runtime names and two messages: `from xoxo import CommandError`, a bare `$(…)`, `@if`
- [x] T11.5 `source FILE` runs a xoxo file
- [x] T11.6 Tests: no `pty.fork` in a threaded process
- [x] T11.7 M11 end to end

Planned by the direction session after M10 (2026-11-18), from the PO's notes of
that day (`NOTES/2026-11-18_PO-notes.md`: notes 2 and 4 here, note 1 in M12, note
3 confirms decision 84), the polish candidates of A§20 and a session at the prompt
(agent-tui, temp HOME) that found T11.3's first two items. It changes no SPEC rule:
what it decides is recorded as decisions 97–100 (and 86 updated), "yes (light)". M10's
review left no fix, so there is no T11.0.

Order: T11.1 → T11.2 → T11.3 share `shell/keys.py` and go in this order; T11.4,
T11.5 and T11.6 are independent of them and of each other; T11.7 is last. Seeds 1–6
after T11.1 (`syntax/status.py`) and T11.4 (scanner); `-m perf` after T11.3
(completion) and T11.4 (scanner), and in T11.7; the 3.12 suite in T11.7.

From M10 for M11 implementers: prompt_toolkit is imported only by `shell` and
`completion/ptk.py`, xonsh only by `runtime/xonsh_backend.py`, and `runtime` imports
neither `shell` nor `compiler` (A§5.2; `tests/test_layers.py`); user-facing text comes
from xoxo's layers, not from the backend. Every manual run uses temp
`HOME`/`XDG_*`/`TMPDIR` (`tests/e2e/README.md`, Setup), given to xoxo only, never to
`uv` (NOTES/STATUS.md "Resuming"). Key bindings are checked with pipe input
(`tests/e2e/test_repl.py`, `send_later`) and with agent-tui, which can send
`Alt+ArrowRight` but not Ctrl+Right.

### M11 review (outcome)

Accepted with fixes (T12.0a–b). Runs of the review (2026-11-18, `-n auto`, 8 cores),
before its fixes:

- Python 3.14: 4870 passed, 1 skipped, 4 xfailed (90 s).
- Python 3.12: 4862 passed, 9 skipped, 4 xfailed (76 s).
- `-m perf`: 40/40 on 3.14 (28 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 3888 passed each
  (25–27 s).
- Neither suite printed a warnings summary.

After them:

- 3.14: 4872 passed, 1 skipped, 4 xfailed (90 s). The run before it hit the flake below:
  1 failed, 4871 passed.
- 3.12: 4864 passed, 9 skipped, 4 xfailed (93 s).
- `-m perf`: 40/40 on 3.14 (29 s).
- Seeds 1–6: 3890 passed each (25–27 s).
- ruff, ruff format and mypy strict are clean, and the runs left no `xoxo-*` in
  `/tmp` but the 3.12 venv.

The flake that T11.2 and T11.6 dismissed is a real defect. The review's own second run
on 3.14 hit it too (`test_statuses[commands2-statuses2]` got `(2, 0, 0)`, 1 failed, 4871
passed): in a pipeline, xonsh reaps the last process twice (T12.0a, with the
measurement). T11.7 reported "no flaky tests".

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir, Python 3.14, carapace-bin
1.8.2):

- REPL through agent-tui:
  - `cd my⇥⏎` with `my dir/`: a new line inside the open quote, nothing runs (T12.0b).
  - `echo abc`, Left twice, ⏎ runs it.
  - `ec` Up gives `echo abc`, Up again `echo other`.
  - `ech` Alt+Right twice gives `echo abc`, and ⏎ prints `abc`.
  - `cat readm⇥` offers `readme.txt` then `README.md`.
  - `for i in range(2):` ⏎ ⏎ keeps four spaces. The block runs; recalled with Up, one ⏎
    runs it again.
  - `source f.xo` then `@ Y`.
  - `source .venv/bin/activate` gives the error and the hint; `source-bash` on it, then
    `which python` names the venv's.
- `xoxo -c`:
  - `@if`, `@True`, `@import os` at a line start and `for x in [1]: @if x: …` (the
    review's fix).
  - A bare `$(false)` in a block, and `@ $(echo hi)` in a script.
  - `from xoxo import CommandError` catching a failed `$(false)`.
  - `source` of a file with a syntax error, of a failing file under
    `if $ source f1.xo:`, in `$(source f.xo)` and with ARGS.
- `--complete`: `@ eva` and `@ print` (no xonsh names), `@ alia` (`aliases` stays);
  `cd 'my dir/'⇥` and `cd my\ dir/⇥` (both `'my dir/sub/`).
- The pipeline stress of T12.0a, with a log of every `os.waitpid` of the last pid.

The work held. Enter (T11.1) decides on the whole text and the cursor's line, in a few
lines of `keys.py`. The history keys (T11.2) are ptk's own `enable_history_search` and
two bindings. Smart case through carapace (T11.3) is one variable in the child's
environment and one flag on `Candidate`. xonsh's builtins are data across the
`Backend` seam. `from xoxo import …` is lazy, and `test_layers` now checks the package
module. `source` (T11.5) is a runner passed across the seam, so `runtime` imports no
`shell`. The pty row (T11.6) forks nothing in the test process.

Deviations accepted and recorded:

- T11.1's `continuation_indent` rule (no step when the last line is already indented
  past the header's line, A§12) instead of "the colon on the last line", which broke
  the `if x:\n` row. Its incomplete-input e2e row sends `\x03` before ^D (a non-empty
  buffer ignores ^D).
- T11.2's `echo /etc/host` row for the task's `cat /etc/hostname`. Alt+Right without a
  suggestion is Alt+F's `forward-word`, as the task asked; ptk's own Alt+Right went to
  the next word's start.
- T11.3: no Tab-time hook to close a menu of one (ptk has no public one). Its compat
  row runs in a fresh process. Its e2e rows use a file and `subdir/`: accepted as rows,
  but not as the criterion's case, which is T12.0b.
- T11.4's `@ $(ls)` rows outside `EFFECTS` (refused in a script, shown at the prompt).
- T11.6's `posix_spawn(setsid=True)`, which exists only from Python 3.13. T11.7 found
  that with the 3.12 suite and spawns `/usr/bin/setsid --ctty` there (util-linux).
- T11.7 did not run scenario 13 by hand; the review did.

Not accepted:

- "`cd my⇥⏎` runs" (A§12, T11.3, T11.7). It does for a file and for a directory with
  no quoting. For the criterion's own case, a quoted directory, Enter continues the
  quote: T12.0b, decision 101.
- "A pipestatus race under load, not caused by these changes" (T11.2, T11.6). A failed
  last command reads as success: T12.0a.

Found and fixed by the review (with rows):

- `@if` after a header colon or a `;` (`for x in y: @if x: f(x)`, `x(); @import os`)
  said "a decorator starts its own line". `scan_module._misplaced` now leaves a
  `@keyword` to T11.4's message (A§7.3; two `AT_KEYWORDS` rows).
- The compat row of xonsh's builtins asked for the session fixture it does not use.
- Docs: A§12 said `cd my⇥⏎` ran; decision 98 still said "planned"; A§5.2 gains the
  package module's rule.

Not fixes, recorded in A§20:

- A script that catches a failed `$(…)` and ends with a Python statement exits with
  that command's status (a script's status is `$?`).
- A failing sourced file is reported twice.
- The bash-file hint names `source-xonsh FILE` for the same file (T11.5's wording).

Lessons:

- A flaky row is a measurement to make, not a verdict to give. Two implementers saw
  `(2, 0, 0)`, re-ran, and moved on, and it was a lost exit status. Run the case alone
  in a loop under load before you call it noise.
- An exit criterion's own example is the row. A task that swaps it for a case that
  passes (a file for the directory) hides the gap; say that the criterion is not met.
- Two readers of one process (xonsh's thread and its main thread) need one lock, and
  CPython's `Popen` has one: a status lost to ECHILD reads 0, not an error.


## M12 — Clause lines in Python's columns

- [x] T12.0a M11 review fixes: a pipeline's last status lost under load (xonsh reaps it twice)
- [x] T12.0b M11 review fixes: Tab closes a quote it opened after a directory (`cd my⇥⏎`)
- [x] T12.0c Python 3.14 only (the PO's decision of 2026-11-18)
- [x] T12.1 Design: a clause on the next line lines up with its header (an Opus session, no code)
- [x] T12.2 Scanner: a clause after a statement, clause words in a nested command
- [x] T12.3 The nesting plan by columns, the rewriting with spaces
- [ ] T12.3b (only if the PO answers decision 103 (a)): blocks shallower than their header's column
- [x] T12.4 REPL, highlighting and completion around clause lines
- [x] T12.5 M12 end to end

The PO's note 1 of 2026-11-18 (`NOTES/2026-11-18_PO-notes.md`, in French):
"although one-line nested Python blocks are allowed, when P text goes over a newline it
should be indented by Python's norms". Its examples: `if True: if False: ... else:
...` on one line ("else goes with innermost if"); `@ if ...: ...` ⏎ `else: ...` a
syntax error; `@ if ...: ...` ⏎ `  else: ...` valid "unless it adds lots of complexity
to the impl". Today (decision 92, built in M9) a clause on the next line binds to the
innermost header of the line that can take it, whatever its column; decision 93's
error covers the disputed `else`; `@ if a: x()` ⏎ `else: y()` runs `y()`, `  else:`
there is Python's "unexpected indent", and `if a: if b: x() else: y()` on one line is
"invalid syntax". It is a SPEC change (S§2 "One-line blocks") that the PO asked
for, so it starts with a design task, as M9 did. The M11 review's fixes come first
(T12.0a–b, below).

Order: T12.0a and T12.0b are independent (no shared file but `ARCHITECTURE.md`), in
this order; then T12.1. `-m perf` after T12.0b (completion insertion, F2); the 3.12
suite in T12.0b, the last of them (M10's rule). No scanner change: no seeds. Every
manual run uses temp `HOME`/`XDG_*`/`TMPDIR`, given to xoxo only, never to `uv`
(NOTES/STATUS.md "Resuming").

From T12.1 (2026-11-19, `NOTES/2026-11-19_clause-columns-design.md`), for T12.2 and
later. The PO also chose (2026-11-19, `NOTES/2026-11-19_PO-notes.md`) that a
clause on the same line takes the innermost header that can take it (`if …: for …: …
else: …` is the loop's), which answers decision 93. One sentence carries the design: a
line of nested headers reads as if each header after a colon started a line of its own
at its column, and Python's indentation rules do the rest; xoxo decides only where a
same-line clause goes and the columns that `@ ` hides. Order: T12.2 → T12.3 → T12.4 →
T12.5. T12.3b only if the PO answers decision 103 (a), after T12.3. Decision 103's
interim (b) refuses exactly what (a) would accept, so building it now changes no working
program later. The scanner gains no state that crosses a line (`line_colon` resets at a
line start): checkpoints and the highlighting window stay as they are. Seeds 1–6 of the
rule-1, statement-start and scan-cache properties after T12.2; `-m perf` after T12.2 and
T12.4 (F1, F8: highlighting; continuation indent is not budgeted). Python 3.14 only.
Meaning changes for M9's rows are expected and listed in T12.3: change the row and say
so in the commit body, never skip it.

### T12.3b (only if the PO answers decision 103 (a)): blocks shallower than their header's column

- **Concern**: decision 103 (a): the block after a line that ends with a header colon
  may be indented by any amount past the line (M9's rule), so `with open(p) as fh: for
  line in fh:` ⏎ `    n += 1` runs again.
- **Files**: `src/xoxo/syntax/nesting.py`, `src/xoxo/syntax/nodes.py` (a prefix piece),
  `src/xoxo/compiler/prewrite.py`, `src/xoxo/syntax/status.py`, the tests of T12.3 and
  T12.4, SPEC §2 and §10, A§8.1, §9.2, §12, decision 103.
- **Start**: T12.3 (and T12.4 if done).
- **Done**: E3 removed; every line of such a block (from its first line to the first
  line narrower than it) gets a prefix of (column + 1) tabs, plus the prefixes of the
  shallow blocks around it, so Python's widths and its consistency check both see it
  past its header (A§9.2 "Until T12.3"); `continuation_indent` back to the line's
  indentation plus four; the rows of E3 become runs; the collapse property and the
  golden rows pass; SPEC's `with … for line in fh:` example back to four spaces, with a
  sentence that a loop's `else` by column needs its block past the loop's column.

### M12 review (outcome)

Accepted (2026-11-19). One fix, in the tests (T13.0a). Runs of the review (`-n auto`, 8
cores, Python 3.14):

- Suite: 1 failed, 4995 passed, 1 skipped, 4 xfailed (80 s), and a warnings summary
  (two `HypothesisWarning`s: "The recursion limit will not be reset, since it was
  changed during test execution (from 2048 to 3000)", in
  `test_highlight.py::test_the_spans_of_a_line_are_those_of_the_whole_text_that_touch_it`).
  The failure: `tests/runtime/test_destination.py::test_no_descriptor_leaks`, `16 ==
  15`. Neither file was touched by M12; both have one cause (below, T13.0a).
- `-m perf`: 40/40 (30 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 3992 passed
  each (27–28 s).
- ruff, ruff format and mypy strict are clean.

The flake, measured: in one process, a jedi job on `import xonsh.procs.specs as s` ⏎
`s.` running in the `xoxo-jedi` thread, sampled from the main thread about 370 times
until it ends: the open descriptors go from 4 to 5 and back, and
`sys.getrecursionlimit()` from 1000 to 3000 and back (jedi's
`higher_recursion_limit` sets it process-wide). 3 runs out of 3. A test whose jedi
answer times out (the default `completion_timeout`, a cold jedi under the suite's load)
returns while its job goes on, and the next test in the same xdist worker sees it. Which
test left the job in the failing run is not known (T13.0a's fixture will name it).

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir):

- `xoxo -c`: every row of the design note's §1 table and S§2's examples (same-line
  `if`/loop/`try`/`while` clauses, `try … except … else … finally` on one line both
  ways, an `elif` chain on one line, a conditional expression before a clause, clause
  lines by column inside a `def`, `match`/`case` at the column after a nested `for`);
  the errors E1 (`@ if` ⏎ `else:`, `if` ⏎ `@ else:`), E2 (`with` takes no `else`, an
  `if` with its `else`), E3 (`with open("/etc/hostname") as fh: for line in fh:` ⏎ a
  4-space block: "past its column 34", hint 38), E4 (a third same-line `else`); decision
  105 with `except*`, quoted `"else:"` passes, `![echo hi] else: …` runs both ways;
  a traceback in a same-line clause's body points at its columns. `--dump python` of
  `if a: if b: x() else: y()`, `@ if` with `  else:` and a statement at a nested
  header's column.
- `--complete`: `if a: x() else: pri`, `… else: $ gi`, `try: x() except OSE`, `for p
  in ["a"]: g(p) else: p.upp` and with an outer `if` (the shadow keeps `if a:` and puts
  the `else` at the loop's level).
- REPL through agent-tui (`echo $HOME` first: the temp home): scenario 22 as written,
  `for i in range(2): if i: print("odd", i) else:` ⏎ (indent at column 23, the inner
  `if`'s plus four) then the block, Tab after `if ps: for p in ps: pass else: p.na`
  (`name`), the decision-105 word underlined while typing. Session killed, no
  `xoxo-*` left in its TMPDIR.

The work held. The plan by columns is one stack like Python's, 370 lines with its
messages, and Python binds everything it can see: `Reindent` appears only for `@ `
headers, and the "no plan" property checks it. `continuation_indent` reuses the plan
(`open_header_column`), and the shadow reuses its accept table (`accepts`). The
scanner's change is two look-aheads that stay on their line, so checkpoints and the
highlighting window are unchanged (seeds 1–6, F1 and F8 within budget).

Deviations accepted and recorded:

- T12.4's and T12.5's numbers: the task text gave 24 columns for `with
  open("/etc/hostname") as fh: for line in fh:` and 6 spaces for the loop's `else`
  after `if True: `; the real columns are 38 and 9 (24 holds for `open(p)`, the exit
  criterion's own text). The rows and scenario 22 use the real ones.
- T12.2's decision-105 rows in `test_statement_start.py` (next to the misplaced-clause
  table) instead of `test_diagnostics.py`, which tests only rendering.
- T12.3 was finished and committed by the orchestrator (its session ran out of time
  before the checks), with the Opus trailer.
- The shadow's own copy of the same-line clause rule (`shadow._starts_clause`): the
  analysis drops the zero-width statement markers it would need. Equivalent on every
  row tried; recorded in A§20.

Not accepted:

- T12.4's and T12.5's "no flaky test" (full runs at T12.4's commit only). The review's
  run hit `test_no_descriptor_leaks` and a warnings summary that M11's runs did not
  have: T13.0a.

Found and fixed by the review:

- Scenario 22 said ⏎ ⏎ after a clause line; one ⏎ runs it (the second shows an empty
  prompt). A note says why.
- A§12 "Continuation" still said that the next line after `if a: for b in c:` gets
  four spaces more than the line (M9); it now points at T12.4's rule.

Lessons:

- A thread that a test starts and does not wait for is state shared with the next
  test. A timeout in a test is such a thread: the answer is late, not cancelled.
- A task's example numbers are checked against the program before they become rows:
  two of M12's were for a shorter line than the one written.


## M13 — atuin, and docs the PO can read

- [x] T13.0a M12 review fixes: a jedi job outlives its test
- [x] T13.1 Command hooks: `config.before_command`, `config.after_command`
- [x] T13.2 atuin: `config.atuin` records each input; ^R is atuin's search
- [x] T13.3 The differences from xonsh as data: `docs/xonsh.toml`, `XONSH.md`, `docs/xonsh.html`
- [x] T13.4 `docs/`: five small pages, each section tagged
- [x] T13.5 A short README, a short STATUS, `--pending`
- [x] T13.6 M13 end to end

Planned by the direction session after M12 (2026-11-19) from the PO's priorities of
that day, in their order (`NOTES/2026-11-19_PO-notes.md`): atuin hooks; XONSH.md
sortable by domain and by reason; a small `docs/` whose aspects are tagged for the
PO's approval; a trimmed README; a much simpler STATUS. A session at the prompt
(agent-tui, temp HOME: globs, pipes, `$(…)`, `cd`, `export`, `alias`) found nothing
new to fix: every stumble already has its hint. No SPEC change. What M13 decides is
recorded as decisions 106–108, "yes (light)"; the designs are A§12.2 (hooks, atuin) and
A§16.1 (docs, tags, generator, STATUS).

Order: T13.1 → T13.2 (T13.2 builds on the hooks). T13.3 → T13.4 → T13.5 (T13.4 uses
T13.3's generator and tags; T13.5 moves README text into T13.4's pages and adds
`--pending` over them). The two chains are independent. T13.6 is last. No scanner
change: no seeds. `-m perf` in T13.2 (it adds a binding in `shell/keys.py`'s chain) and
in T13.6.

For M13 implementers: prompt_toolkit is imported only by `shell` and
`completion/ptk.py`, xonsh only by `runtime/xonsh_backend.py` (A§5.2;
`tests/test_layers.py`). Tests never run the real `atuin` against the real home: the
rows use a fake `atuin` script on a temp `$PATH`; the one row with the real binary
(T13.6) runs under `isolated_home` and is skipped when atuin is absent. Every manual
run uses temp `HOME`/`XDG_*`/`TMPDIR` inside the agent-tui command (`tests/e2e/README.md`,
Setup), so atuin writes to `$T/d/atuin`, never to the PO's database. The docs
tasks write for a reader, the PO first: short sentences, one example rather than
three, no history of how a rule came to be (that stays in §17 and TASKS.md).

### M13 review (outcome)

Accepted (2026-11-19). Two fixes, both in the tests (T14.0a–b). Runs of the review
(`-n auto`, 8 cores, Python 3.14):

- Suite: four runs, each 5071 passed, 1 skipped, 4 xfailed (96–150 s), no failure and
  no warnings summary (one ran beside an agent-tui session, one beside the review's
  loop of the ^C rows).
- `-m perf`: 40/40 (32 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 3995 passed
  each (27–29 s).
- ruff, ruff format and mypy strict are clean; `tools/gen_docs.py --check` passes.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir, `PATH` with the real atuin
18.24.6):

- `xoxo -c` and a script: README's "A short session" line by line (all run as their
  comments say), T13.0a's `@ if a:  ` ⏎ ` \` (the column error, no `IndexError`).
- REPL through agent-tui, the variables inside the command, `echo $HOME` first (the
  temp home), an rc file with `config.atuin = True` and a `before_command` hook that
  raises: the hook's one line (`xoxo: before_command: ValueError: bad echo $HOME`) and
  atuin's hook still ran; `echo one`, `false`; ^R, `one`, Enter: atuin's search, then
  `echo one` runs; `fa` Up: xoxo's prefix walk gives `false`; `exit 3`. In the temp
  database `atuin search --format '{exit}\t{command}'` lists `0 echo $HOME`, `0 echo
  one`, `1 false`, `3 exit 3`. Session killed.
- `tools/gen_docs.py --check` and `--pending` (67: 10 `[open]`, 57 `[agent]`); README
  58 lines, STATUS 30.

The work held. The hooks are one small class over `config`'s lists, called only from
`Repl._execute`, so scripts, `source` and the rc file call none (rows for each).
`shell.atuin` stays in `shell`, is imported only when `config.atuin` is on, never waits
for `history end`, and leaves Up alone. The xonsh differences are one TOML with two
generated views and a test that keeps them current; the docs pages are short and their
tags are checked.

Deviations accepted and recorded:

- T13.0a's three fixes beyond its files (each needed for its ten-run criterion): the
  waitpid compat row runs `sleep 0.3` instead of `true`; `nesting.check_block`'s token
  index clamped (a real M12 `IndexError` on `@ if a:  ` ⏎ ` \`, Hypothesis's saved
  example; a row in `test_nesting.py`); `died_in_pythons_start` excuses a ^C in
  `xoxo/__init__.py`, which imports only `typing`.
- T13.2: `search_binding()` a method of `AtuinHooks`; `install` marks its hooks so a
  second call replaces them; `Backend.env_strings()`; inline and full-screen atuin not
  compared (default config only; the review saw the inline one).
- T13.2's conftest change (`getattr(module, "drain", None)`): accepted as the right
  guard against a half-imported module, but it leaves the job of that warm-up unwaited
  (T14.0b).
- T13.3: rows gained `topic`, domains `parent`; notes follow the `xoxo` cell; E501
  ignored under `tools/`; four "unlearn" rows merged into their domain rows. The four
  rows tagged `[open]` with no decision are the old XONSH.md's `[open, notes]` rows,
  kept as written (A§20).
- T13.4: no `[PO-via-agent]` section; `[PO]` only where every decision is
  PO-marked. The PO re-tags as they read.
- T13.5: `--pending` finds decision numbers only in a section's own "decision N"
  text (A§20); the reserved compiler names left the README and are in no page.
- T13.6: the e2e row with the real atuin is in `test_pty.py` (it needs a pty), not
  `test_repl.py`.

Not accepted:

- T13.6's flake "within one re-run" (`test_ctrl_c_at_startup_is_a_silent_sigint_death
  [0.2-module]`, once in its first full run). M11's lesson says measure, not re-run.
  The review did not reproduce it (its 8 rows 6 times beside the review's own suite
  runs, and the suite runs above): T14.0a.
- T13.6's evidence that the PO's atuin database was untouched (its mtime). The
  review measured that the agent's own Bash shell (the PO's zsh, with atuin's hook)
  writes that database at each command, so its mtime moves either way. The evidence
  that holds is `echo $HOME` and the rows in the temp database; scenario 26 now says so.

Found and fixed by the review:

- Decision 106 in A§17 still said "(planned, T13.1–T13.2)": now "built".
- A§18 had no M13 entry; added.

Lessons:

- A check that a file was not touched must first be shown to fail when something
  else touches it: the agent's own shell writes the same atuin database.
- A guard added to a test fixture for one race (a half-imported module) can reopen the
  race the fixture was for; rerun the fixture's own criterion after changing it.


## M14 — Bash habits get a hint

- [x] T14.0a M13 review fixes: the ^C-at-startup row that failed once under load
- [x] T14.0b M13 review fixes: the jedi fixture waits for the warm-up thread
- [x] T14.1 Bash forms in a statement: one message and one hint after a syntax error
- [x] T14.2 Bash names and `$((…))`: hints on the not-found line
- [x] T14.3 M14 end to end

T14.0a and T14.0b came from the M13 review (tests only). The rest was planned by the
direction session after it (2026-11-19). The PO's post-MVP priorities are done
(highlighting, jedi, one-line blocks in M8–M12, then M13's atuin and docs); what waits
on the PO (decisions 87, 94, 103, the `--pending` list) is not taken. A session at
the prompt (agent-tui, temp HOME) and in `xoxo -c` tried what a bash or zsh user types
out of habit. `export`, `alias`, `unset`, `a=1`, `$1`, `e> f` and a Python name typed
alone already get a hint. The rest does not:

- `if [ -f x ]; then echo y; fi`: "invalid syntax. Perhaps you forgot a comma?";
  `for f in *; do echo $f; done` and `while true; do …; done`: "invalid syntax";
  `until …; do`, `select`, `function g() { … }`: "`(` inside a word" or a command
  `until` not found; `case $x in a) ;; esac`: "unmatched `)`"; `g() { echo hi; }`:
  "Perhaps you forgot a comma?".
- `echo $((1+2))`: runs a command named `1+2` (`$(` + a subshell group), so "1+2:
  command not found" with no word of why; `echo ${#HOME}`: "malformed `${…}`" with a
  hint for `${NAME:-default}`; ``echo `date` ``: "backquotes: not implemented yet" (the
  SPEC reserves them; `$(…)` is the form); `cat <<EOF`: "`<` needs a target" (SPEC
  §5.4: no heredocs, `<<<` with a triple-quoted string).
- `[[ -f x ]]`, `local a=1`, `declare`, `set -e`: "command not found" with no hint;
  `type ls`: "invalid syntax" (`type` is Python's soft keyword at a statement start,
  so decision 73's hint toward `which` never shows at the prompt); `d["a"]` at the
  prompt: "d[a]: command not found" (the hint for a Python name needs the bare name).

So M14 gives each a message and a hint (A§11 "Bash forms"). Every one is already an
error, or (`$((…))`) a command that fails; M14 changes only what is printed, never
what runs, so there is no SPEC change and no new decision. The hints are code and a
test table, not documentation (the PO's note of 2026-11-19: what the user meets at
the point of use needs no page). Not taken, with the reason: marking a command that
does not exist in the highlighting (decision 84 is the PO's: "lexical only"); a
default prompt with the directory (taste: the PO's rc example uses starship);
`type` as a command (decision 87, the PO's).

Order: T14.1 and T14.2 are independent (T14.1 in `compiler/`, T14.2 in
`runtime/notfound.py`); T14.3 is last. Nothing in `syntax/` changes: the rewriting of
diagnostics runs after the parser failed, so no seeds; `-m perf` in T14.3 only (no
per-keystroke path is touched).

For M14 implementers: the recognisers run only on an error path (a `XoxoSyntaxError`
already raised, a command already not found), so they cost nothing on valid input and
never on the completion or highlighting path. Each must leave a line alone when it does
not look like the bash form: a wrong hint is worse than none. Hints give the xoxo form
in one line, with the user's own words where cheap (`$((1+2))` → `@(1+2)`), never a
paragraph. `tests/test_layers.py` keeps `compiler` and `runtime` free of
prompt_toolkit and xonsh.

### M14 review (outcome)

Accepted (2026-11-19). Five fixes: three where a bash habit still gets the old report
(T15.0a–c), two in the tests (T15.0d–e). Runs of the review (`-n auto`, 8 cores,
Python 3.14):

- Suite: 5147 passed, 1 skipped, 4 xfailed (106 s), no failure and no warnings
  summary; again with `-W default::ResourceWarning`: the same, and 6 ResourceWarnings
  (below, T15.0e).
- `-m perf`: 40/40 (31 s).
- Seeds 1–6 on `tests/syntax`, `tests/completion` and `tests/compiler`: 4034 passed
  each (28–30 s).
- ruff, ruff format and mypy strict are clean; `tools/gen_docs.py --check` passes.

Tried by hand (HOME, XDG_* and TMPDIR in a scratch dir):

- `xoxo -c`: every row of A§11's table (message and hint as the table says), T14.1's
  near misses (unchanged), and 30 more lines a bash user types: `cat << EOF`, `cat
  <<'EOF'`, `f(){ echo hi; }`, `type -a ls`, `while read line; do …; done < f`, `if
  test -f x; then …; else …; fi`, `echo hi; if true; then …` (all get their row);
  `docker-compose`, `2to3`, `x-y` (no hint); the misses below.
- REPL through agent-tui, the variables inside the command, `echo $HOME` first (the
  temp home): scenario 27's lines, `echo for do done`, `echo '$((1+2))'`, `for f in *;
  do` and `while true; do` alone (each its message and hint, the next prompt comes).
  Session killed; the PO's history file unchanged (mtime of 2026-11-18).

The work held. `explain` is one pure module on the error path of `compile_xoxo`,
standard library and `xoxo.syntax` only; it reads the source line, never Python's
message, and its near-miss table keeps valid lines valid. The not-found additions cost
nothing for a name with no operator character. T14.0a found and closed a real lost-^C
window in a script's start (measured before and after), and T14.0b's join made the
fixture's race measurable (59 tests of 5072 left a warm-up running).

Deviations accepted and recorded (A§11):

- T14.1: `function g { … }` compiles, so its hint is the not-found line's (as the
  table says). Spans: the error's own, but the bash word for heredocs, `${#NAME}` and
  `type`. The hints' wording, one line each.
- T14.1: a multi-line `case` keeps the scanner's "unmatched `)`" (only the error line
  is read). Accepted as reported, and taken with bash's other two-line forms by
  T15.0a.
- T14.2: the arithmetic shape exactly as the table says (`7z`, `2to3`, `my-cmd2` none).
- T14.0a: SIGINT stays `SIG_DFL` until `start_session` has returned, for scripts; the
  REPL restores Python's handler before `start_session` (its rc file may create the
  temp dir), so a ^C during the REPL's own xonsh load can still be lost; the REPL then
  starts, which is harmless (A§20).
- T14.0b's commit body says the waits were "under 0.01 s"; its report corrects it (58
  of 59 over 0.01 s). Commits are not amended; recorded here.

Found by the review (fixes in M15):

- Bash's other layout is as common in scripts as `; do`: `for f in *` ⏎ `do` ⏎ `echo
  $f` ⏎ `done` gives "invalid syntax", `if [ -f x ]` ⏎ `then` "Perhaps you forgot a
  comma?" (the message M14 meant to retire), `while read l` ⏎ `do` "expected ':'",
  `case $x in` ⏎ `  fast) ls;;` "unmatched `)`" (T15.0a).
- `echo $(( 1 + 2 ))` (blanks: bash's usual style) gives `1: command not found` and no
  hint; `$(( i + 1 ))` with `i` bound gives "`i` is a Python name", which points away
  from the arithmetic (T15.0b). `$((x * 2))` cannot be helped from the words (`*` is a
  glob): A§20.
- `for (( i=0; i<3; i++ )); do` gives Python's "Maybe you meant '=='"; `select x in a
  b; do` a bare not-found line (the M14 plan named `select`; the table did not) (T15.0c).
- `tests/e2e/test_pty.py`: T14.3's `_typed` copies `_drive`'s loop, and the pty rows
  copy the same temp-home setup three times (T15.0d).
- T14.3 saw 6 ResourceWarnings under `-W default` and left them. The review traced
  them: all from tests (an open `in.xo` in the ^C row, an fd wrapper in the signal
  row, a `Popen(["true"])` never waited in the waitpid compat row) or from xonsh's
  own refusal path (`/dev/null` left open when it refuses two stdin redirections),
  none from `src/` (T15.0e).

Lessons:

- A table of forms planned from one-line examples tests one layout; try each form the
  way scripts write it too (one keyword per line), and with the spacing people use
  (`$(( 1 + 2 ))`).
- A warning seen once under another flag is a finding, not a footnote: trace it in
  the same session.


## M15 — Next (the direction session's)

- [ ] T15.0a M14 review fixes: bash forms over two lines, and a multi-line `case`
- [x] T15.0b M14 review fixes: `$(( 1 + 2 ))` with blanks gets the arithmetic hint (dropped: T15.4, decision 111, makes `$((` a scanner error)
- [ ] T15.0c M14 review fixes: `for ((…))` and `select`
- [ ] T15.0d M14 review fixes: one pty driver in `tests/e2e/test_pty.py`
- [ ] T15.0e M14 review fixes: ResourceWarnings show, and the six are gone
- [x] T15.1 Brace expansion (decision 109)
- [x] T15.2 A "did you mean" hint for a brace-expanded glob with no match
- [x] T15.3 A brace-expanded glob with no match is literal when another matches
- [x] T15.4 What the comparison with OSH decided (decisions 110–114)
- [x] T15.5 The builtins in one place (decision 115)

The direction session after this review plans the rest of M15. T15.0a and T15.0c touch
`compiler/bash_forms.py` (do them in this order, one session); T15.0b and T15.0c touch
`runtime/notfound.py` (T15.0c after T15.0b); T15.0d and T15.0e are tests only and
independent. No task touches `syntax/` or a budgeted path: no seeds, `-m perf` in the
last task of the session only. A§11 "Bash forms" holds the rules; its "Left by M14"
paragraph lists these gaps, and each task turns its sentence into "built".

### T15.0a M14 review fixes: bash forms over two lines, and a multi-line `case`

- **Concern**: `compiler.bash_forms.explain` reads only the line that holds the error,
  so bash's other layout keeps Python's message: `for f in *` ⏎ `do` ⏎ `echo $f` ⏎
  `done` ("invalid syntax", at the end of line 1), `if [ -f x ]` ⏎ `then` ⏎ `echo y` ⏎
  `fi` ("invalid syntax. Perhaps you forgot a comma?"), `while read l` ⏎ `do` …
  ("expected ':'"); and `case $x in` ⏎ `  fast) ls;;` ⏎ `esac` keeps the scanner's
  "unmatched `)`" on line 2. At the prompt, `if [ -f x ]` ⏎ alone gets the "comma"
  message too.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `tests/compiler/test_bash_forms.py`,
  `ARCHITECTURE.md` (§11 "Bash forms": the "Left by M14" sentence on two lines and
  `case` becomes built; the table's `for`/`while`/`if`/`case` rows name the layout).
- **Start**: M14 review.
- **Done**:
  1. Next line. When the error's line is a `for NAME in …`, `while …`, `if …` or `elif
     …` header with no top-level header colon (`_header_colon`) and no `; do`/`; then`,
     and the next non-blank line of `error.src` (stripped) is `do`/`then`, or starts
     with `do `/`then ` or `do;`/`then;`: the same message as the one-line row. Hint as
     the one-line row: `for` takes its first command from the rest of the `do` line, or
     `…` when that rest is empty; `while`/`if`/`elif` take the condition of the header
     line (`_condition`). The error's span is kept. Only the one next non-blank line is
     read; a `for`/`while` with `do` farther down is left alone.
  2. `if`/`elif`/`while` alone: a header line whose condition is `[ … ]` or `[[ … ]]`
     (the shape `_condition` already reads: the bracket, a blank, …, a blank, the
     bracket; nothing after it but blanks) with no top-level colon: the `if`/`while`
     row's message and hint, with no `then`/`do` needed (the prompt's case). `if [a,
     b]:`, `if [x]` and `while [ x ] :` stay Python's (a colon, or no blanks inside).
  3. `case` above. When the error's line, stripped, starts with a pattern
     (`_case`'s pattern regex: an optional `(`, a word, `)`), and a line above it in
     `error.src` starts (stripped) with `case WORD in` with no line between them that is
     `esac` (stripped): the `case` row's message, at the error's span, with that line's
     word and this line's pattern as the hint's label. At most 50 lines up.
  4. Rows in `test_bash_forms.py`, two inputs each (a script's top level, and inside a
     block or after another statement): `for f in *` ⏎ `do` ⏎ `  echo $f` ⏎ `done`
     (hint `for f in …: $ …`), `for f in *` ⏎ `do echo $f; done` (hint `for f in …: $
     echo @(f)`), `while read l` ⏎ `do`, `if [ -f x ]` ⏎ `then`, `if grep -q a f` ⏎
     `then`, `if [ -f x ]` alone, `while [[ -n $x ]]` alone, the multi-line `case`.
     Near misses (keep their report): `for f in fs` ⏎ `x = 1` (Python's "expected
     ':'"), `if [a, b]` alone (Python's), `if x` ⏎ `thence()` (Python's: `thence` is
     not `then`), a `print(1))` line under a `case … esac` that is closed above it (the scanner's
     message). The existing rows unchanged.
  5. Every new row once by hand in `xoxo -c` (temp home). Ruff, mypy, the suite.
- **Refs**: A§11 "Bash forms"; T14.1; the M14 review.
- **Pitfalls**: read only `error.src`, never the scanner or Python's message. Do not
  touch `syntax/`. A valid line never reaches `explain`; a wrong hint is worse than
  none, so a look-ahead or look-back that finds anything else returns `error`.

### T15.0b M14 review fixes: `$(( 1 + 2 ))` with blanks gets the arithmetic hint

- **Concern**: `echo $(( 1 + 2 ))` runs a command `1` with arguments `+ 2`, so the
  not-found line says `1: command not found` with no hint; `$(( i + 1 ))` with `i`
  bound says "`i` is a Python name: `@ i` for its value". `runtime.notfound` sees only
  the command's name (`Ops._report_not_found` passes `argv[0]`).
- **Files**: `src/xoxo/runtime/notfound.py`, `src/xoxo/runtime/ops.py`
  (`_report_not_found`), `tests/runtime/test_notfound.py`, `tests/e2e/test_scripts.py`
  (one row), `ARCHITECTURE.md` (§11's `$((…))` row and its "Left by M14" sentence;
  decision 73's row in §17, one clause).
- **Start**: M14 review; before T15.0c.
- **Done**:
  1. `not_found_message(name, namespace, args: Sequence[str] = ())`; `Ops` passes the
     not-found command's `argv[1:]`.
  2. Before every other rule of `_hint`: when one of `args` is exactly `+`, `-` or `%`
     (an operator standing alone, as bash's spacing writes it) and `_is_arithmetic` of
     `" ".join([name, *args])` holds: "arithmetic is Python's: `@(1 + 2)`" with that
     joined text. Nothing else changes (`1+2` keeps its row; `/` stays out).
  3. Rows: `1` `+` `2` → `@(1 + 2)`; `i` `+` `1` with `i` in the namespace → the
     arithmetic hint; `2` `%` `x` with no `x` bound → `@(2 % x)`. Near misses: `foo -1` (no lone operator: none), `nosuch - x` (no number: none),
     `grep -v x` (`-v` is not alone: none), `x` with no args bound (the bare-name hint
     unchanged). One `xoxo -c 'echo $(( 1 + 2 ))'` row: the hint before `exit status
     127`.
  4. Ruff, mypy, the suite.
- **Refs**: A§11 "Bash forms", decision 73, T14.2.
- **Pitfalls**: no change to what runs. No work for a name whose args hold no lone
  operator (the not-found line is on every failed lookup). `$((x * 2))` is out of
  reach (`*` is a glob): do not try.

### T15.0c M14 review fixes: `for ((…))` and `select`

- **Concern**: `for (( i=0; i<3; i++ )); do echo $i; done` gets Python's "invalid
  syntax. Maybe you meant '==' or ':=' instead of '='?"; `select x in a b; do …; done`
  gets `select: command not found` with no hint. The M14 plan named `select`; A§11's
  table has neither.
- **Files**: `src/xoxo/compiler/bash_forms.py`, `src/xoxo/runtime/notfound.py`, their
  two test files, `ARCHITECTURE.md` (§11's table: two rows).
- **Start**: after T15.0a and T15.0b.
- **Done**:
  1. `bash_forms`: a statement starting `for ((` (blanks allowed) whose line has a
     top-level `; do` after the closing `))`, or whose next non-blank line is `do`
     (T15.0a's rule): the `for` row's message, hint `for NAME in range(…): …` with the
     name from `(( NAME=` (else `i`).
  2. `notfound._HINTS["select"]`: "no `select`: print the choices, then `input()`".
  3. Rows (two inputs for the `for ((`; one not-found row), and near misses: `for (x)
     in y: pass` (Python's), a command named `select` bound in the namespace (the
     bare-name rule wins, as for `export`).
  4. Ruff, mypy, the suite; by hand in `xoxo -c` once.
- **Refs**: A§11 "Bash forms".
- **Pitfalls**: as T15.0a.

### T15.0d M14 review fixes: one pty driver in `tests/e2e/test_pty.py`

- **Concern**: T14.3's `_typed` re-implements `_drive`'s loop (wait for a prompt, quiet
  for 0.5 s, answer the cursor request, send the next step) with a quiet-after-^D end,
  and the pty rows build the same temp home (`state`, `temp`, `STATE_VARS`, `HOME`,
  `TMPDIR`, `TERM`) three times.
- **Files**: `tests/e2e/test_pty.py`.
- **Start**: M14 review; independent.
- **Done**:
  1. One `_pty_env(tmp_path) -> tuple[Path, dict[str, str]]` (the home and the env)
     used by every row that builds that env.
  2. `_drive(fd, steps, *, drain_after: float = 0.0) -> str` returns everything shown,
     ANSI removed; with `drain_after` it then reads until the terminal has been quiet
     that long (the `_typed` end). `_typed` becomes `_pty_env`, spawn, `_drive(…,
     drain_after=1.0)` and the cleanup; the atuin row keeps its own wait for `atuin`.
  3. The pty rows pass ten times in a row (a shell loop of `uv run pytest -n 4
     tests/e2e/test_pty.py`), and the suite.
  4. Ruff, mypy.
- **Refs**: the M14 review; Conventions ("When a change does not fit the current
  structure, restructure").
- **Pitfalls**: no change to what a row asserts; no new sleep.

### T15.0e M14 review fixes: ResourceWarnings show, and the six are gone

- **Concern**: Python hides `ResourceWarning` by default, so "no warnings summary"
  says nothing about leaks. Under `-W default::ResourceWarning` the suite shows six:
  `tests/e2e/test_scripts.py` `test_ctrl_c_kills_the_script_with_sigint_and_leaves_no_temp_dir[stdin]`
  (`in.xo` opened and never closed), `test_a_script_killed_by_a_signal_leaves_no_temp_dir[TERM-15]`
  and `[HUP-1]` (`shell.stderr`, a `PIPE`, read and never closed), `tests/backend/test_xonsh_compat.py`
  `test_proc_untraced_waitpid_signature_and_lock` (`subprocess.Popen(["true"])` never
  waited), and two rows of `test_xonsh_refuses_what_the_parser_refuses` (xonsh opens
  `/dev/null` and then refuses the command: xonsh's leak).
- **Files**: `pyproject.toml` (`filterwarnings`), the two test files.
- **Start**: M14 review; independent.
- **Done**:
  1. `filterwarnings` gains `"default::ResourceWarning"`, so a leak shows in the
     warnings summary that every ten-run criterion already forbids. (Not `error`: a
     leak found by the garbage collector is reported away from its test.)
  2. Close the file and `shell.stderr` in the two `test_scripts.py` rows (`with`, or
     in the `finally`), and wait for the `Popen` in the compat row. The two xonsh
     rows: `@pytest.mark.filterwarnings("ignore::ResourceWarning")` with a comment
     naming xonsh's refusal path (it is xonsh's file, not xoxo's; the row is there to
     see xonsh refuse).
  3. The suite: no warnings summary. A ResourceWarning that then shows from `src/`
     (`PYTHONTRACEMALLOC=20` names the opener): stop and report.
  4. Ruff, mypy.
- **Refs**: the M14 review.
- **Pitfalls**: do not filter `ResourceWarning` globally beyond the two xonsh rows.

### T15.2 A "did you mean" hint for a brace-expanded glob with no match

- **Concern**: `ls *.{py,md}` with `.py` files and no `.md` file is an error (SPEC
  §5.3, kept by the PO, 2026-11-20); it should say which alternatives matched.
- **Files**: `runtime/types.py` (`ExpansionError.hint`), `runtime/expand.py`,
  `shell/errors.py`, tests (`test_expand.py`, `test_errors.py`, `e2e/test_scripts.py`),
  SPEC §5.3, ARCHITECTURE §17 row 109, `docs/language.md`.
- **Start**: T15.1.
- **Done**:
  1. `ExpansionError(message, hint=None)`; `str(error)` stays the message. `report()`
     prints `hint: …` under the `xoxo: …` line (the format of the syntax errors).
  2. In a word with braces, a "no match" error gets the hint ``did you mean `W W`?``:
     the other words that hold a glob and match, as typed, in order. Globbing the
     others happens on the error path only. No match, no brace, or a matching word
     with a part that has no typed form (`$X`, `$(…)`, a `'` in quoted text): no
     hint. Quoted text is shown in single quotes unless plain.
  3. Rows in the three test files; docs; the follow-up removed.
- **Refs**: T15.1; A§17 decision 109 (d).
- **Pitfalls**: the success path is untouched; no decision number in code or tests.

### T15.3 A brace-expanded glob with no match is literal when another matches

- **Concern**: the PO changed their mind (2026-11-20): `ls *.{md,py}` with `a.py`
  and no `.md` file runs `ls '*.md' a.py`, as bash and xonsh do; so does `*.{zz,yy}`
  with no match at all (later rule change, same day). Supersedes the hint of T15.2.
- **Files**: `runtime/expand.py`, `runtime/types.py`, `shell/errors.py`, tests,
  SPEC §5.3, ARCHITECTURE §17 row 109, `docs/language.md`,
  `docs/differences_from_bash.md`.
- **Start**: T15.2.
- **Done**:
  1. In a word with braces, a glob alternative with no match is passed as typed, even
     when none matches. Words with no braces: unchanged (no match is an error).
  2. The T15.2 hint is gone (`_did_you_mean`, `_typed`, `ExpansionError.hint` and its
     line in `report()`; nothing else used them) with its tests.
  3. Unit and e2e rows: partial match, all unmatched, nested and multiple braces,
     order of the alternatives; docs.
- **Refs**: T15.2; A§17 decision 109 (d).
- **Pitfalls**: the words without braces stay on the strict path; no decision number
  in code or tests.

### T15.4 What the comparison with OSH decided

- **Concern**: `NOTES/2026-11-20_osh-differences-study.md`; the PO took its candidates
  1, 2, 3, 5, 6 and 8 (2026-11-20) and refused 4 and 7.
- **Done** (decisions 110–114): an unknown `~user` is an error; `$((` is a scanner error
  (T15.0b dropped); a source that is not UTF-8 is one line and status 2; the NameError of
  an extended glob has a hint; `command` (`-v`, `-V`, and a name with no alias in the
  way), with `Proc.not_found_name`; `tests/e2e/test_osh_rows.py` pins the rows of the
  study; the `xoxo` e2e fixture moved to `tests/e2e/conftest.py`.
- **Not done**: the empty-string command name still shows xonsh's line (candidate 4,
  refused); `pipefail`'s default stays open (candidate 7, refused).

### T15.5 The builtins in one place

- **Concern**: xoxo's own commands (`cd` wrapped, `jobs`, `fg`, `bg`, `source`, `command`)
  were in `xonsh_backend.py` (about 290 of its 542 lines), `runtime/jobs.py` and
  `shell/execute.py`, and the backend started processes and defined commands.
- **Done** (decision 115, no behaviour change): `runtime/xonsh_builtins.py` (`Builtins`:
  installs them, lists them in its docstring), `runtime/xonsh_jobtable.py` (the job table
  helpers, shared with the backend), `runtime/command_builtin.py` (the rules of `command`,
  stdlib only, with its own unit tests); `xonsh_backend.py` is 253 lines. `tests/test_layers.py`
  closes the seam on the two new xonsh importers (`RESTRICTED` takes several owners).
- **Not done**: `source`'s runner stays `shell.execute.source_file` (it needs the
  session: injected through `define_source`); no registry for xonsh's own aliases.

### T15.6 `failglob`: a glob with no match is an error, or passed as typed

- **Concern**: the PO (2026-11-20, default settled 2026-11-21): an option between the
  error and bash's default, the error by default; in a word with braces a glob with no
  match is dropped and the word fails only when none matches.
- **Done** (decision 116): `config.failglob` (default `True`), read live through
  `Session.options`; `expand_word` collects each alternative's matches and decides
  once per word. Unit rows for both modes, e2e rows (`test_scripts.py`,
  `test_osh_rows.py`) switch the option off in the script; SPEC §5.3, `docs/`,
  `examples/rc.xo`.
- **Not done**: `nullglob` and `pipefail` stay later; no `shopt`/`set -o` builtin
  (`shopt`: T15.7).

### T15.7 `shopt`: the boolean settings as a command

- **Concern**: the PO (2026-11-21): bash's `shopt` as a shortcut for `config` at the
  prompt; `highlight` live, `atuin` refused after `rc.xo`.
- **Done** (decision 117): `shell.shopt.Shopt` (`-s`, `-u`, `-q`, `-p`, bash's words and
  statuses) over the `bool` fields of `Config`, defined by `start_session` through the
  new `Backend.define_builtin` (`Builtins.define_builtin`: `command shopt` runs it);
  `XoxoLexer` reads `config.highlight` at each render and in `invalidation_hash`, and
  the REPL always installs it. Unit rows (`tests/shell/test_shopt.py`, the lexer), a
  backend row, e2e rows in `test_scripts.py`; SPEC §13, `docs/`, `examples/rc.xo`.
- **Not done**: no `set -o` (decision 117); `atuin` is not live; `nullglob`, `pipefail`
  stay later and will be `shopt` names. Not checked in a real terminal.

### Follow-ups left by done tasks

- Brace completion (T15.1, done): completion and highlighting ignore braces; the
  completion table's row 52 reads "later: brace completion". Not planned yet.

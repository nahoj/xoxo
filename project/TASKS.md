# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T36 open. The last closed unit, T35 (mise, `$PATH = "$PATH"`, no "feature ownership" in the docs): `git show 6b1b2f3:project/TASKS.md`.

## Conventions for implementers

- **Commands** (from the repo root; `uv run tools/test.py` takes the same arguments as `uv run pytest` and runs it in the sandbox: prefer it, AGENTS.md):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about 80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last task of a milestone (M8 review: it is not run for every task).
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's checkbox in this file in the same commit.
- **When the plan is wrong.** If a task shows that the code, ARCHITECTURE.md, a decision or the task itself is wrong, ambiguous or incomplete, stop and report (what, where, options you see). Do not improvise a design. AGENTS.md says where each kind of fact lives.
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (ARCHITECTURE.md, Principles, 5).
- **Clean code.** One concern per module, said in its docstring; respect the import rules in `tests/test_layers.py` (it states and enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## `@name` in words, lone `$x`/`@x` at the prompt, two-way hints, and more (T36)

The PO's wishes of 2026-12-08. Independent tasks, except that T36.8 comes after T36.5. Decisions 33, 115, 137, 176 and 197 already state the design of T36.5–T36.10: until a task is done, the code and its docs differ from them.

### [x] T36.1 `@name` and `@name(args)` in a word

- **Concern**: going from U to P in a list takes `@(…)`; `@x` is shorter.
- **Do**: in a bare U word, `@name` is `@(name)` and `@name(args)` is `@(name(args))`: same value and expansion (a list gives several words, combined with the rest of the word). `args` is P, scanned as in `@(…)`.
  - Where: at the start of a word or right after a closing quote; then the word ends or a quote opens (`@d"/out.txt"`, `"pre"@d`, `"$p"@latest`).
  - Unchanged, literal: `@` not followed by a letter or `_` (`@`, `@{u}`, `@~2`, `@-`, `@8.8.8.8`, `@.env`); `@` after other text (`user@host`, `--o=@x`, `-F f=@x`); inside `"…"`; the first word of a statement (decorators, decision 58).
  - Errors, nothing runs: bare text right after (`@types/node`, `@data.json`), hint `@(types)/node` or `'@types/node'`; `.attr`, `[…]` or a second call after (not supported yet), hint `@(…)`; one of `f r b u p g` then a quote (`@f"…"`), hint `@(f)"…"` or `@(f"…")`.
  - A `NameError` from such a word gets the hint `'@name'` (a literal word).
  - Highlighting as P; completion after `@` at a word start offers what it offers in `@(`; the LSP shadow file treats it as `@(…)`.
- **Docs**: language reference (words, expansion), language tour, `differences_from_xonsh.toml` (the `@` row, then `tools/gen_docs.py`).
- **Tests**: one row per case above, as tables.

### [x] T36.2 Lone `$NAME` or `@name` at the prompt shows its value

- **Concern**: at the prompt, `$x` alone runs the value as a command and `@x` alone starts a decorator; one wants to see the value.
- **Do**: at the interactive top level, an input that is only `$NAME` or `@name` (blanks and a comment allowed) is read as `@ $NAME` / `@ name` and displayed. When the value is a `str` that is a command name (`Backend.command_names`), the next prompt's buffer is prefilled with `$ $NAME` / `$ @name`: Enter runs it. Scripts, blocks and longer inputs are unchanged; `$ $x` always runs. A top-level decorator at the prompt then needs Shift+Enter after `@name`; dotted ones (`@functools.cache`) are unchanged.
- **Docs**: `interactive.md`, `differences_from_xonsh.toml` if a row covers it.
- **Tests**: prompt rows (agent-tui or the REPL harness): a value, an unset name, a command name and its prefill, `@name` then Shift+Enter and a `def`.

### [x] T36.3 Hints that give both readings

- **Concern**: a hint on an ambiguous form should give both readings, as `@(f)"…"` or `@(f"…")` (PO rule, `project/skills/xoxo-syntax-compiler`). Not every hint is ambiguous.
- **Do**: go over the hints (`compiler/bash_forms.py`, `runtime/notfound.py`, scanner and parser errors); where the text has two plausible meanings, give both. Leave the others.
- **Tests**: the changed hints' rows.

### [ ] T36.4 Prune the decisions

- **Concern**: `decisions.md` has about 195 entries (120 kB), many of them 15 lines long; reading it costs more than it gives (PO, 2026-12-08).
- **Do**: keep an entry only when AGENTS.md's rule wants it (something not done, or a reason and options that do not fit in a comment or a test); delete the rest, entries "Superseded by" included. Cut each kept entry to a few lines, as entries 1–30. The aim is a few dozen entries. Numbers are not reused.
- **Citations**: for a deleted entry, rewrite or drop each "decision N" in code, tests, docs and skills (`rg 'decisions? [0-9]+'`, about 210 today); `project/notes/` is left as it is.
- **Check**: no citation of a deleted number is left; the PO reads the result as one commit.

### [x] T36.5 Commands inside a function-alias stage get the stage's streams

- **Concern**: with `mise.xo` loaded, `mise doctor | head` prints the whole output, and `$(mise doctor | head)` captures it all (the PO saw 10 lines; under `xoxo -c` it is the whole output too). The `mise` alias runs `![@(_MISE) …]` with `_MISE` an absolute path. In a function alias that runs in xonsh's thread, a command follows the stage's stdout only when xonsh's threadable predictor captures it (xonsh pipes its output to the thread's `sys.stdout`); the predictor says no for a path (`/usr/bin/seq`, `$(which mise)`), for `less` and the like, and the command then writes to the process's fd 1. Its stdin is never the stage's: `echo hi | c | tr a-z A-Z`, where `c` runs `$ cat`, prints nothing. Programs the predictor accepts get a pty, so `test -t 1` is true inside `f | cat`. Decision 137 now says what to build; the docs already claim "the commands it runs write to the stage's streams".
- **Do** (one session; a prototype passed the whole suite, so nothing else should move):
  - `runtime/aliases.py`: `THREADED` holds a frozen dataclass `Threaded(name: str, fds: Mapping[int, int])` instead of the name: the descriptors that stand for 0, 1 and 2 in this thread; an fd absent is the process's own. Its comment cites decisions 137 and 176. `runtime/streams.destination` reads `.name` for its error (unchanged until T36.8).
  - `runtime/xonsh_aliases._Guarded.__call__`: build `fds` from its `stdin`, `stdout`, `stderr` parameters: for each stream that is not None, `n = stream.fileno()` (skip the stream on `OSError`, `ValueError`, `AttributeError`, `io.UnsupportedOperation`), kept when `n` differs from the fd number. For fd 1 and 2, when `n` is a regular file (`stat.S_ISREG(os.fstat(n).st_mode)`), add `O_APPEND` to its flags (`fcntl`), with a comment: the commands open it again in append mode, and without the flag the function's own writes would overwrite theirs (`f 2> log | cat`, where `f` prints, runs a command that writes to stderr, prints again: `log` must hold the three lines in order).
  - `runtime/pipeline.py`: a function `_inherit(cmds, joins, fds)`, called in `Plan.__init__` after `_wire` when `THREADED.get()` is set. For each command, a `Redirect` is put before its own for each fd of `fds`: `Redirect(0, "r", "/dev/fd/N")` for the first command, `Redirect(1, "a", "/dev/fd/N")` for the last, `Redirect(2, "a", "/dev/fd/N")` for each command whose stderr does not go into the pipe (`|&`); never for an fd that the command (after `_wire`) already redirects (xonsh refuses two redirections of one fd). Paths, not ints: ARCHITECTURE.md, Experiments, E2. Its docstring says why (the descriptors 0–2 are the process's; the stage's are elsewhere).
  - `XonshBackend` does not change. `data/mise.xo` does not change.
- **Docs**: language reference, Function aliases: "The commands it runs read and write the stage's streams." `differences_from_xonsh.toml`, row "function aliases": "its commands read and write the stage's streams"; `tools/gen_docs.py`. ARCHITECTURE.md, Invariants across modules, the destination paragraph: one sentence on the thread case (`Threaded`, `/dev/fd/N`, `_inherit`).
- **Tests**: rows in `tests/cases/aliases.xo`, a section "the commands of a function alias in a pipeline", each with its own `def` (use `import shutil` and `@(shutil.which("seq"))` for a command named by its path):
  - a path: `f | head -2` → `1`, `2`; the same in `x = $(f | head -2)` → `'1\n2'`
  - stdin: `echo hi | c | tr a-z A-Z` → `HI`; a middle stage: `printf '1\n2\n' | c | tr 1 X` → `X`, `2`
  - no terminal: `t | cat`, `t` running `sh -c 'test -t 1 && echo tty || echo pipe'` → `pipe`
  - order in a file: `o 2> log | cat; cat log` → `a`, `b`, `c` (above)
  - `2>&1` inside: `e 2>/dev/null | tr a-z A-Z`, `e` running `sh -c 'echo e >&2' 2>&1` → `E`
  - the command's own redirection wins: `w | cat; cat o`, `w` running `echo x > o` → `x` once
  - `!(f 3)`: `print(repr(!(f 3).wait().out))` → `'1\n2\n3\n'`
- **Done**: the rows pass, and the path, stdin and terminal rows fail before the change; by hand (a temp `HOME`, xoxo-hands-on), `xoxo -c` with `source src/xoxo/data/mise.xo` then `mise --help | head -2` prints two lines and `x = $(mise --help | head -2)` holds two.

### [x] T36.6 `and`, `as`, `in`, `is`, `or` do not start a Python statement

- **Concern**: language reference, How a statement starts: the keyword list holds `and` `as` `in` `is` `or`, which cannot start a Python statement: the scanner does not take them (`syntax/keywords.STATEMENT_KEYWORDS`), so `or x` runs the command `or`. `not` is right: `not true` is a P statement. (The PO's note named `not` too: checked, it is P.)
- **Do** (one session): in the **Keywords.** paragraph, list `STATEMENT_KEYWORDS` exactly (drop the five), then: "`and`, `as`, `in`, `is` and `or` cannot start a Python statement: at the start of a statement they are command names." The comment of `STATEMENT_KEYWORDS` points to that paragraph instead of "the spec's list".
- **Tests**: `tests/syntax/test_statement_start.py`: a row `("in x", "STMT_U")` beside `and x`. `tests/test_docs.py`: the list of the **Keywords.** paragraph (its backquoted words, `False` to `yield`) is `STATEMENT_KEYWORDS`.

### [x] T36.7 The builtins written over the interpreter in one package

- **Concern**: the builtins that `interpreter.startup` registers live in six modules beside the interpreter's own (`aliases.py`, `help.py`, `set_builtin.py`, `shopt.py`, `source_language.py`, and `execute.py` for `source`); the PO wants them in one package. A pure refactor: no behaviour changes.
- **Design** (decision 115, rewritten): the package `src/xoxo/interpreter/builtins/` (the glossary's word):
  - `__init__.py`: the docstring (what lives here and what does not, below) and `define_builtins(session: Session, backend: Backend) -> None`, the `define_source`/`define_builtin` calls moved from `startup.start_session`, which calls it.
  - `alias.py`: `alias`, `unalias` (`alias_builtin`, `unalias_builtin`, their usages, `_valid_name`, `_definition`). `AliasHooks` stays in `interpreter/aliases.py`: compiling a string alias is not a builtin.
  - `help.py`: `interpreter/help.py`, moved.
  - `options.py`: `shopt` and `set` (`shopt.py` and `set_builtin.py` merged: `set -o NAME` is `shopt -s NAME`).
  - `source.py`: `source` and `source-xoxo` (`source_file`, `source_xoxo`, `_run_xoxo_files` from `execute.py`) and the language rule (`source_language.py` merged). It imports `interpreter.execute`; `execute` keeps `run_source`, `run_file`, `open_script`, `run_stdin`, `guarded`, `interrupted`, and no longer exports `source_*`.
  - Stays outside: `runtime/xonsh_builtins.py` (`cd`, `jobs`, `fg`, `bg`, `command`: written over xonsh's tables; only `runtime.xonsh_*` may import xonsh, and `runtime` may not import `interpreter`); its pure rules `runtime/jobs.py`, `runtime/command_builtin.py`; `runtime/ancestor_path.py` (also read by `completion`, which may not import `interpreter`).
- **Do**: move with `git mv` where a file moves whole, so that history follows. Import rules in `tests/test_layers.py`: an `INTERNAL` entry `"xoxo.interpreter.builtins"` before `"xoxo.interpreter"`, allowed `xoxo.interpreter`, `xoxo.compiler`, `xoxo.syntax`, `xoxo.runtime`, `xoxo.config`; in `RESTRICTED`, `"xoxo.interpreter.builtins": ("xoxo.interpreter.startup",)`, matched for the package and its modules, a module of the package being allowed too (today `RESTRICTED.get(name)` matches exact names: use `_within`). The module docstring of `test_layers.py` says the rule. `BAD_MODULES` rows: `xoxo.repl.loop` importing `xoxo.interpreter.builtins.help` → "reserved to"; `xoxo.interpreter.execute` importing `xoxo.interpreter.builtins.source` → "reserved to"; `xoxo.interpreter.builtins.source` importing `xoxo.interpreter.execute` → none. Tests keep their files; only their imports change.
- **Docs**: ARCHITECTURE.md, The Backend seam, the bullet on builtins (it lists `source`, `shopt`, `alias`, `unalias` in `runtime.xonsh_builtins`, which is already wrong): both places, by decision 115. The docstring of `runtime/xonsh_builtins.py` ("To add one", "A builtin that needs the shell's state") points to `interpreter.builtins`. `rg 'interpreter\.(help|shopt|set_builtin|source_language)|interpreter/(help|shopt|set_builtin|source_language)'` outside `project/notes/` finds nothing left.
- **Done**: the suite passes with no test changed but imports; `git diff -M --stat` shows `help.py` as a rename.

### [x] T36.8 Captures and redirected groups inside a function-alias stage

- **Concern**: inside a function alias that runs in xonsh's thread, `$(…)`, `${ … }`, `![… |-o]`, `$[…]` and a redirected group are an error today (the old decision 176): `x = $(git rev-parse HEAD)` in an alias breaks it as a stage of a pipeline. Decision 176 now says: a destination per thread. After T36.5.
- **Do**:
  - `runtime/aliases.Threaded` gets `point: Callable[[int, int], Callable[[], None]]`: make this thread's `sys.stdout` (fd 1) or `sys.stderr` (fd 2) write to descriptor N; it returns the undo. `_Guarded` gives it, in `runtime/xonsh_aliases.py` (the seam): register with xonsh's `STDOUT_DISPATCHER`/`STDERR_DISPATCHER` (`xonsh.procs.proxies`) an `io.TextIOWrapper(open(N, "wb", closefd=False), encoding=…, errors=…)` from `$XONSH_ENCODING`/`$XONSH_ENCODING_ERRORS`; the undo flushes and closes the wrapper and puts back the thread's previous handle (`registry[threading.get_ident()]`).
  - `runtime/streams.destination`: when `THREADED.get()` is set, no `dup2` and no error. After `flush_std()`, a copy of `fds` is changed in the written order: `r`, `w`, `a` open the file with `os.open` (`w`: `O_WRONLY | O_CREAT | O_TRUNC | O_APPEND`; `a`: `O_WRONLY | O_CREAT | O_APPEND`; `r`: `O_RDONLY`; an `OSError` is the `RedirectError` that `_apply` raises) and the fd maps to it; `dup` maps the fd to what its target maps to, or to the target itself when the target is absent (the process's descriptor: `$[…]`'s `own_streams` copies, `2>&1` with fd 1 the process's); `here` stays a `ValueError`. Then `THREADED` is set to a `Threaded` with the new `fds` and `point` is called for fd 1 and 2 when theirs changed. On the way out, also after an exception: `flush_std()`, the undos in reverse order, `THREADED` reset, the opened descriptors closed. The `AliasError` and its message go; the docstring says the two cases.
  - Commands started inside get the new `fds` through T36.5's `_inherit`: nothing to add there.
  - `xonsh_aliases._caller` (a nested function alias run alone in the thread, as a group): `stdin`, when redirected, is `open(fds[0], closefd=False)` when `THREADED` maps fd 0, else `sys.stdin` as today.
  - Python's `sys.stdin` in the thread stays the process's (xonsh has no stdin dispatcher); a subshell's state (cwd, env) stays process-wide, as today.
- **Docs**: language reference, Function aliases: the sentence "A capture or a redirected group inside it is an error…" becomes "Captures and redirected groups inside it apply to it only; its Python code reads the process's `sys.stdin`." `differences_from_xonsh.toml`, row "function aliases": drop "a capture or a redirected group inside it is an error (…)"; `tools/gen_docs.py`. ARCHITECTURE.md: Invariants across modules (the destination paragraph: per thread in a function alias's thread) and Risks, 1 if it still reads right.
- **Tests**:
  - `tests/cases/aliases.xo`: the section "a capture or a redirected group in a threaded function alias is an error (decision 176)" becomes "… applies to the stage only": `h 2>&1 | tr a-z A-Z` → `KEPT` (the group's `seen` went to `/dev/null`); `g | tr a-z A-Z` → `GOT 'HI'`; `f | wc -l`, `f` running `$[echo x]` → `x` then `0` (`x` reaches the shell's own stdout while `f` runs, `wc` gets nothing); two stages that capture, `g | g2 | cat`; a stage inside a capture, `x = $(g | tr a-z A-Z)`; `{ cat; } < i` inside a stage reads `i`.
  - `tests/runtime/test_destination.py`: the thread path with a `Threaded` whose `point` records its calls: the order of `2>&1 > f` (fd 2 keeps the old fd 1), `w` truncates and appends, descriptors closed and `THREADED` restored after an exception, `RedirectError` for a missing directory, the process's descriptors untouched (`os.fstat(1)` before and after).
- **Done**: the rows pass; no `runs in a thread` message is left in `src/`.

### [x] T36.9 `L1 & L2`

- **Concern**: `sleep 30 & echo started` is an error ("`&` must end the command"); `sleep 30 &; echo started` works. The language reference already says "`&` ends a statement like `;` does"; decision 33 refused text after `&` to catch the typo `make 2> &1`, which a redirection with no target catches already (`make 2>` is "`2>` needs a target"). Decision 33 is rewritten: sound, built.
- **Do** (one session):
  - Scanner: `syntax/scan_ops._ampersand`: text after a lone `&` is no longer an error: the statement ends there as at `;` (the frame pops). The module frame (`syntax/scan_module`) treats `&` as it treats `;` for what follows (`line_default`, `after_stmt`), so that the next statement starts in the mode the previous one started in (language reference, The default mode). In a delimited form (`$(`, `![`, `!(`, `{ }`, `( )`) `&` stays the error it is.
  - The typo: a redirection operator with no target followed by `&` (`make 2> &1`, `echo a >& f`, `echo a 2>& 1`) gives "`2>` needs a target" (the operator's own message) with the hint "`2>&1` is written without spaces"; `echo a &&& echo b` stays an error.
  - Parser: a statement followed by `&` then another statement (`_statement`, the top-level loop). Decision 8 is unchanged: `a && b & c` is the error it is.
  - Highlighting and completion: the word after `&` is a command name (the scanner's statement start should give both; check).
- **Docs**: language reference, Background: an example `sleep 30 & echo started`. language tour if it shows `&;`. `docs/builtin_unix_commands.md`: `sleep 30 &; disown 1` may stay.
- **Tests**: lowering rows (`#=`) in the case file that holds `&` today: `sleep 1 & echo b`, `$ true & echo b` in a block, `true & x = 1`; run rows: `true & echo b` → `b`; errors: `make 2> &1`, `echo a >& f`, `echo a & & echo b`, `echo a && sleep 1 & echo b`, `$(sleep 1 & echo b)`; `tests/syntax/test_statement_start.py` rows for the statement after `&`; a completion row (`sleep 1 & ec⇥` gives commands); a highlighting row. Seeds 1–6 (scanner change).

### [ ] T36.10 `<(L)`: process substitution as a temp file

- **Concern**: `diff <(sort a) <(sort b)` is "not implemented yet". Sound as a temp file (decision 197): `L` runs first, its stdout in a temp file, the word is the path. A stream (bash) would lose `L`'s status, which xoxo's failure rules need, and needs a FIFO and a thread over xonsh. PO question in STATUS.md: build this, or the stream later; the task applies either way, its runtime part changes if the PO wants the stream.
- **Do**:
  - Scanner: `<(` in a U word, at its start or inside it (`--file=<(ls)`, as bash), opens a delimited U list closed by `)`, with the rules of `$(` (nesting, `&` inside is an error, completion and highlighting inside as after `$(`, the LSP shadow as `$(`). `>(` stays "not implemented yet"; `<<(` is an error with the hint `< <(…)` (bash refuses it too). In P, `<(` is unchanged (`1 <(2)` is a comparison).
  - Parser, lowering: a word part lowered as `('value', __xoxo__.procsub(lambda: …))`, the thunks as `$(…)`'s; `procsub` in `compiler/abi.py` and `runtime/ops.Ops`.
  - Runtime, `semantics.procsub(session, thunks)`: what `capture(…, "out", subshell=True)` does, but the file is kept and the value is its path: a `str` subclass (`runtime.types`) that carries the paths it owns. `Ops.word` keeps them on each word it makes from such a value (`a<(…)` too), and `Ops.cmd`/`Ops.redir` on the `Command` (a field `temps`). `semantics.run` and `semantics.start` take the `temps` of their commands, before aliases are expanded, into the files of the pipeline, removed when it ends (a background job: at its wait; `run` of a function alias alone: when the call returns). A path never taken is removed with the session's temp dir. Owning by word, not by "the next pipeline": `diff <(ls) $(cat x)` and `diff <(ls) <(cat <(ls))` must keep the first file until `diff` ends.
- **Docs**: language reference: a `<(L)` row in Words, Parts; Restrictions: "`>(` and backquotes are reserved in U". `differences_from_bash.md`: out of "Not built yet", a row in the differences (a temp file: `L` ends before the command starts; `<(tail -f f)` waits until ^C). `differences_from_xonsh.toml`: a row (xonsh: none); `tools/gen_docs.py`. Decision 150 already points to 197.
- **Tests** (a section in `tests/cases/capturing.xo`): `cat <(echo a)` → `a`; `cat < <(echo a)` → `a`; `diff <(echo a) <(echo a) && echo same`; `diff <(echo a) <(cat <(echo a)) && echo same`; `cat <(echo a) $(echo /dev/null)` → `a`; `x = $(echo --f=<(true))` then `x.startswith("--f=/")`; the file is gone after: `p = $(echo <(echo a))`, `os.path.exists(p)` → `False`; `cat <(false)` → status 1, nothing from `cat`; a function alias alone, `f <(echo a)`, reads it; `!(cat <(echo a)).wait().out`; errors: `tee >(gzip)`, `cat <<(ls)`; a lowering row; a completion row inside `<(`; seeds 1–6.

### [ ] T36.11 A completer per command: the PO's choice first

- **Concern**: the PO wants to define a completer for a command, as in xonsh. The study is `project/notes/2026-12-08_custom-completers.md`: three ways ((a) `config.completers`, xoxo's own; (b) xonsh's protocol; (c) carapace specs, documented only), each user-visible, recommended (a) with (c) documented.
- **Applies after the PO's answer**: the task is written then, from the note's option.

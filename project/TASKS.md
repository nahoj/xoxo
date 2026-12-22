# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `../../ws-xoxo/backlog/nahoj.md` (the PO's), `../../ws-xoxo/backlog/agent-proposed.md` and `../../ws-xoxo/xonsh_backlog/` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State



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
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's Xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## Variables, exports and subshells (T50–T63)

Builds the PO's design, [notes/2026-12-21](notes/2026-12-21_variables-exports-subshells-design.md) ("§N" below is a section of it). Read it before any of these tasks: a task says how and where, the design says what. Where a task departs from it, the task says "Departs".

**Order and prerequisites.** §8 lists defaults that the PO confirms or changes *before the tasks that depend on them* (the design's header). Those tasks say **Waits for §8.N**: do not start one until STATUS.md or this file records the answer. The others can start now.

- Start now: T50 → nothing; T51 → nothing; T52 → T50, T51; T53 → nothing; T54 → T53; T55 → nothing (before or after T61, not at the same time).
- Wait for the PO: T56 → T50, T51 (§8.2, §8.3); T57 → T54, T56 (§8.1); T58 → T52, T56; T59 → T58 (§8.4, §8.5); T60 → T54, T57, T58 (§8.6, §8.7); T61 → T60 (§8.6); T62 → T56, T57, T59; T63 → all.
- §8.8 (`source` unchanged) is no work: a file run by `source` runs in the session's namespace, as today.

**Facts that hold for all of them** (checked on 2026-12-21, Python 3.13 and 3.14, `xonsh==0.25.0`):

- xoxo code has one namespace, `Session.namespace` (prompt, script, `source`, aliases). There is no `.xo` import, so §3's "another module's global" cannot occur yet: write no code for it. A Python library keeps its own globals (its `HOME = …` is private) because xoxo never compiles it.
- The design's examples are expressions: at a statement start, `HOME` and `$x` alone are commands. Rows use `@ print(HOME)`, `echo $x`.
- After `;` a statement keeps the mode of the one before it (`LANG = "C"; locale` is a Python error at the top level). Inside a group it does not (T53).
- Each task updates the paragraph of `docs/language/reference.md` that it changes; the other pages are T63's.

### [x] T50 Scope analysis of the lowered tree

- **Concern**: every later step asks "is `x` a local here, an enclosing function's, or a global?". Python's `symtable` reads source text only, and the lowered tree has no source.
- **Do**: a new module `compiler/scopes.py`, standard library only, no change to what is generated.
  - `analyse(tree: ast.Module) -> Scopes`. `Scopes.kind(scope, name)` is `"local"`, `"free"` (an enclosing function's) or `"global"`; `Scopes.scope_of(node)` is the scope a node is evaluated in. A scope is a module, function, lambda, comprehension or class, with its parent.
  - Python's rules, all of them: every binding form (assignment, augmented and annotated, `for`, `with`, `except … as`, `import` and its dotted form, `def`, `class`, `:=` in a comprehension, `match` captures, `del`, parameters), `global`/`nonlocal`, class scopes skipped by the functions inside them, a comprehension's first iterable, a decorator, a default and an annotation evaluated in the outer scope, type parameters.
  - Names of xoxo's own (`__xoxo…`) are ignored.
- **Tests**: `tests/compiler/test_scopes.py`: a table, one row per rule above; and a property against the truth: for each file of a fixed sample of the standard library (`ast`, `argparse`, `contextlib`, `dataclasses`, `typing`, `asyncio/tasks`, …), `analyse(ast.parse(text))` agrees with `symtable.symtable(text, …)` for every scope and name.
- **Done**: the table and the comparison pass on 3.13 and 3.14. One session.

### [x] T51 xoxo's variables under Xonsh's environment

- **Concern**: exported locals, a subshell's variables and bound globals must be seen by Xonsh's own code and by children, on the right thread, and Xonsh's own writes (`cd` sets `$PWD`, `source-bash`) must land in the right place. Decision 207 says how. Nothing pushes a layer yet, so no behaviour changes.
- **Do**:
  - `runtime/variables.py` (no Xonsh import):
    - `Layer`: `cells: dict[str, CellType]` and `subshell: bool` (a subshell's own layer, where a write that finds nothing creates the name). A deleted name holds the marker `DELETED`.
    - `STACK: ContextVar[tuple[Layer, ...]]`, outermost first, default `()`. `pushed(layer)` is the context manager that adds one and removes it, also on an exception.
    - `find(name) -> CellType | None`: the innermost cell. `write(name, value) -> bool`: assigns that cell, else creates one in the innermost `subshell` layer, else returns False (the caller writes the store). `remove(name) -> bool`: the same for `del` (in a subshell it leaves `DELETED`, so that the outer value does not show through).
    - `snapshot() -> Layer`: a new `subshell` layer holding a copy of every visible cell (new cells; a mutable container is deep-copied, `subshell._copy` moves here).
  - `runtime/xonsh_env.py`, beside the patches that are there:
    - `InternalEnvironDict.maps` is `[thread-local, LIVE, global]`. `LIVE` is a read-only `Mapping` over `STACK` (`DELETED` reads as Xonsh's `DELETE_VAR`). `__setitem__`, `__delitem__` and `pop` go to the thread-local layer when it holds the key, else to `variables.write`/`remove`, else to the global one. The order matters: `NAME=v cmd` is a thread-local swap and must win over an export.
    - `Env.detype`: the cached copy holds the *global* layer only; the result is that copy plus the detyped `LIVE`, thread-local and overlay values, minus the deleted ones. Only the main thread stores the copy (T17.0f, the docstring of `_detyped`). `xonsh_backend._detyped` then becomes a plain call.
    - `Env.swap` leaves its keys in the thread-local layer when it exits (0.25.0: `$FOO` stays pinned to the thread after `FOO=x cmd`, and would hide later exports). Wrap it: a key that was not thread-local before is removed after.
  - `XonshBackend.env_str` reads and detypes one name instead of the whole environment.
  - `Session.last_result`'s setter writes `$LAST_RETURN_CODE` straight to the global layer (a `Backend` method; `FakeBackend` sets its dict): it must outlive a subshell.
- **Tests**: `tests/runtime/test_variables.py` over plain layers (find, write, remove, snapshot, nesting, an exception). `tests/backend/test_xonsh_env.py`: an export is read by `XSH.env[…]`, `in`, iteration and a child; `NAME=v cmd` wins over it and nothing stays pinned after; `cd` under a `subshell` layer sets that layer's `$PWD` and not the global one; another thread does not see it, `copy_context().run` does. `test_xonsh_compat.py`: rows that fail when the patched methods change in Xonsh. A `-m perf` row: `detype()` with one export active and the cache warm costs at most 1 ms (14 ms today).
- **Done**: these pass and the suite is unchanged. One session.

### [x] T52 A session global named like an environment variable is that variable

- **Concern**: §4 bind-on-write, and §3 at the top level. Today `EDITOR = "vim"` then `printenv EDITOR` prints the inherited value.
- **Do**:
  - `Variables` in `runtime/variables.py`, one per session (`Session.variables`), over the namespace and the backend's global layer: `flagged: set[str]` and `exported() -> Mapping[str, object]`: the flagged globals, and each global whose name is set in the global layer. "Set" is presence in that layer, never a default Xonsh registers. `_` and dunder names are never in it. (T57 takes the shell and process names out of the namespace; until then they follow this rule.)
  - `LIVE` (T51) looks in `STACK`, then in `exported()`. Nothing is copied: the namespace stays the one home of the value, so every kind of binding counts (`for`, `import`, `def`, `:=`) with no hook. The candidates are `namespace.keys() & global.keys()`.
  - A write through the environment (`$X = v`, `@.env[X] = v`, or Xonsh's own) that finds no layer: when the namespace has `X`, it assigns that global and flags it; else the global layer, as today.
  - `del X` of a session global (T50's kind `"global"`, module code or `global X`) is followed by `__xoxo__.unset('X')`, added by a new pass `compiler/variables.py` over the lowered tree, run by `_compile` after `lower_module` (T56–T60 extend it), which removes the flag and the variable from the global layer. `del $X` removes both, too.
  - Text of a value, one function `text_of(name, value)` for children and (T56) for words: a name that Xonsh registers or matches by a pattern (`*PATH`, `*DIRS`) goes through Xonsh's converter and detyper; any other name takes `str`, `int`, `float`, `bool` and `os.PathLike` as `str()` does; `None` is not passed to children (as today); anything else is an `ExpansionError`: `$FOO: a list has no text form; a command cannot receive it`, hint `@(FOO)`. `XonshBackend.start` calls it before anything starts. This also changes `$FOO = [1, 2]`, which gives children `[1, 2]` today.
- **Docs**: reference.md, a section **Variables** (which T56–T59 extend): the top-level rules.
- **Tests**: a new `tests/cases/variables.xo`, with an inherited variable that the fixture sets:
  - `EDITOR = "vim"` then `printenv EDITOR` → `vim`; `x = 1` then `printenv x` → status 1; `x = 1`, `$x = 2`, `@ print(x)` and `printenv x` → `2`, `2`;
  - `for EDITOR in ["a", "b"]: $ printenv EDITOR` → `a`, `b`; `def EDITOR(): pass` then `true` → the error, which names `EDITOR`;
  - `EDITOR = "vim"`, `del EDITOR`, `printenv EDITOR` → status 1; `for _ in "ab": pass` leaves the child's `_` alone;
  - a Python module on `sys.path` with `EDITOR = "lib"`: importing it changes nothing for children.
- **Done**: the rows pass. One session.

### [x] T53 Python statements in groups and forms: scanner and parser

- **Concern**: `( x = 2; echo $x )`, `{ print(1); echo b }` and `$(for i in r: echo @(i))` are errors: a group holds U lists only. (From the backlog; the PO's "regularity" wish, 2026-12-12.) The scanner and the parser here, the meaning in T54.
- **Rule** (decision 208):
  - The body of `( … )`, `{ … }`, `$(…)`, `${ … }`, `<(…)`, `![…]` and `$[…]` is a sequence of statements separated by `;` or newlines. Each is classified as a statement at the start of a line is (reference.md, How a statement starts), with U as the default mode **for every one of them**, also after a `;` that follows Python and whatever the mode around the form: `( x = 2; echo a )` runs `echo`. Lists in a group start in U today; this keeps it.
  - `!(p)` still holds one pipeline, and a string alias U lists.
  - A command named like a keyword needs `$ ` there, as at the top level: `$($ type ls)`. It is the one change for texts that run today.
  - Lines: the column of the body's first statement on a line of its own is the body's base. A line at the base is a new statement (default U). A deeper line is in the block of a header above it (default P, as an indented line is). A line left of the base, other than the closer, is an error: "this line is left of the first line of the group".

        ( for f in g"*.py": echo @(f); echo done )   # both `echo` are in the loop, as at the top level
        {
            for f in g"*.py":
                print(f)
            echo done                                # at the base: a command
        } > log

- **Do**:
  - `syntax/tokens.py`: a frame kind `BODY` (a subclass of `Frame` with `base: int | None` and the opener), pushed by each opener above in place of the delimited `UListFrame`. It emits the same `STMT_U`, `STMT_P`, `SEMI`, `NEWLINE`, `INDENT` tokens as the module frame, and its closer ends it. `scan_module.py` serves both frames: move there what they share; do not copy it.
  - A P statement in a body ends at the closer when its own brackets are closed: `scan_p._close` pops to the frame below, as it does for a stage inside `$(…)`. `![…]` ends at `]`, `{ … }` and `${ … }` at `}`.
  - `|-e` flags, `((…))` as arithmetic, comments and an empty body keep their rules and messages.
  - `syntax/nesting.py`: `plan` runs on each body's tokens too, columns counted in the source. `ScanCache` checkpoints stay between top-level statements, so a body is always scanned whole.
  - `syntax/nodes.py`: `Body(span, lists, region)`. When every statement is a U list, `lists` is today's `tuple[UList, …]` and `region` is None; else `region` is a `PRegion` of kind `"module"`. `regions_in` sees it.
  - `compiler/lower_u.py`: a body with a `region` is "Python statements in a group: not implemented yet" until T54.
  - The other readers of `UListFrame.opener`: `status.py` (a REPL input goes on inside a body's block), `highlight.py`, `completion/analyze*.py` (a statement start inside a body completes as one at the top level), `sexpr.py`, `repl/keys.py` (auto-pairing and indentation).
- **Tests**: `tests/syntax/test_scanner_modes.py` and `test_parser.py`: each opener with an assignment, a call, a one-line `for`, a multi-line block, `;` after Python, a comment, a nested body, the wrong-column error. Existing lowering cases stay as they are, byte for byte. Rule-1, statement-start and scan-cache properties with seeds 1–6; `-m perf` (F1, F8).
- **Done**: these pass; `xoxo --dump ast -c '( x = 2; echo a )'` shows an assignment and a list. The largest task here: one long session. If the frame change does not fit, stop and report.

### [x] T54 Python statements in groups and forms: meaning

- **Concern**: §6, the body as a nested function, or inline. Follows T53; decision 208.
- **Rule**:
  - **Subshell forms** `( … )`, `$(…)`, `<(…)`, and any group that is a pipeline stage: the body is a nested function, so what it assigns is its own. `nonlocal` and `global` reach outside. `x = 1; ( x = x + 1 )` is an `UnboundLocalError`, as in a Python function.
  - **Current-scope forms** `{ … }`, `${ … }`, `![…]`, `$[…]`: names assigned belong to the scope around. A `{ … }` that is a whole statement (no `!`, `|`, `&&`, `|>`) is lowered inline, so `return`, `yield`, `break` work in it. Anywhere else the body is a nested function whose assigned names are declared `nonlocal` (in a function) or `global` (at the top level).
  - Value and status: a body that ends in a list has that list's value, as today. One that ends in Python has the value `<returncode=0>`, which is also `$?`: `$(for i in "ab": echo @(i))` is `"a\nb"`.
  - Checks: the lists at the body's own level follow today's rule. A command inside a compound statement of the body is always checked, as in a function: `(for i in "a": false) || echo x` raises. (bash runs `echo x`; without the check the failure would be silent.)
  - `return` in a nested body: "`return` cannot leave a group", hint `exit N` for a subshell form, none otherwise. `await` and `yield` stay errors there (decision 26); `:=` becomes legal.
- **Do**:
  - Lowering of a body with a `region`, or with `:=` in a list: `lower_u._thunks` returns one `ast.Lambda` whose attribute `xoxo_body` holds the statements and `xoxo_scope` is `"subshell"` or `"block"`. A body of lists only keeps its lambdas and today's golden cases.
  - A new pass `compiler/bodies.py`, called at the end of `lower_module` when any such lambda exists: the statements become `def __xoxo_b{n}__(…)` placed just before the statement that holds the form (inside its suite; an `elif` is an `if` in an `orelse`, so it needs nothing special), and the lambda becomes the function's name. Names bound by the comprehensions and lambdas *between* the statement and the form (`[$(…) for i in xs]`, `it`) are not visible from there: those that the body reads are its parameters, and the lambda stays, `lambda: __xoxo_b0__(i)`. Assigning one of them in a `"block"` body is an error.
  - A `nonlocal` name that the enclosing function never binds elsewhere needs a binding for Python: `if False: NAME = None` at the start of that function. A `"block"` body that assigns directly in a class body is an error "not implemented yet".
  - The function's last statement: a list is `return <list>`; after Python, `return __xoxo__.reset()`, where `Ops.reset` now returns the `Result` it sets.
  - The inline `{ … }` with redirections: `with __xoxo__.redirected([…]):` (new in `abi.py`, `Ops` and `semantics`: what `_group` does with redirections, as a context manager).
  - `interpreter/errors.py`: a frame of `__xoxo_b{n}__` is shown as a lambda of a group is today.
  - `compiler/file_shadow.py` and `completion/shadow.py`: a body's region is Python text at its place.
- **Docs**: reference.md: Grammar (`group`, the forms), Where things end, Subshells ("Python state is not isolated" becomes the rule above), Evaluation details. Rewrite decision 26 (`await` and `yield` only). `differences_from_xonsh.toml`, the "subshell group" row, then `tools/gen_docs.py`.
- **Tests**: a new `tests/cases/groups.xo`, with lowering and run rows: `( x = 2; echo @(x) )` then `@ print(x)` → `2` and the outer value; `{ x = 2; echo a }` keeps `x`; `{ x = 2; echo a } > f`; `{ x = 2; true } && echo @(x)` at the top level and in a function; `${ n = 3; echo a }`; `y = $(for i in [1, 2]: echo @(i))` → `1\n2`; `[$(n = i; echo @(n)) for i in range(2)]`; an `elif` and a `while` condition that hold a body; `(for i in "a": false) || echo x` raises; `return`, `yield` in both kinds; `( nonlocal x; x = 2; true )` in a function; `( x = 1; echo @(x) ) | cat`; `( cd /; x = 1 ); pwd`. Positions: an error on the second line of a body has its caret there.
- **Done**: the rows pass; the backlog's three examples run. One session.

### [x] T55 ^C stops the Python code of a stage

- **Concern**: §6, last point. On ^C, xoxo ends the *commands* that a stage's thread started (`xonsh_jobtable.ThreadProcs`); a stage in a Python loop goes on. Independent of the other tasks.
- **Do**: in `runtime/xonsh_jobtable.py`, `ThreadProcs` also records the thread of each stage or function alias that xoxo runs (`XoxoAliases._Guarded` registers `threading.get_ident()` on entry and removes it in its `finally`, under the lock). `interrupt(since)` also raises `KeyboardInterrupt` in the threads registered after `since`, with `ctypes.pythonapi.PyThreadState_SetAsyncExc(c_ulong(ident), py_object(KeyboardInterrupt))`, still under the lock so that a thread that has ended is not hit. `_Guarded` catches it: status 130, nothing printed.
  - Today `interrupt` runs only when the pipeline's last *process* died of SIGINT. When the last stage is itself a thread (`cat f | { while True: pass }`), Xonsh's `ProcProxyThread._signal_int` takes the signal: call `interrupt` from there too (a wrapper, with a compat row).
  - A background job (`f &`) is never interrupted: it is not in the foreground pipeline's `since`.
  - It takes effect at the next bytecode, not inside a blocking read or `time.sleep`: say so in the docstring and in reference.md, Subshells.
- **Tests**: `tests/e2e/test_pty.py`, beside `test_ctrl_c_ends_the_commands_a_thread_stage_started`: with `def spin(): …` looping in the rc and used as a function alias, `spin | cat` and `echo a | spin`: ^C gives the prompt back within 2 s and the thread has ended (the next command prints `threading.active_count()`); a `spin &` started before goes on. Until T54 a group cannot hold the loop: add the `{ … } | cat` row in the later of the two tasks.
- **Done**: the rows pass 20 times in a loop under load (Conventions, Flaky tests). One session.

### Review fixes (T50–T55)

- [x] R1 ^C works after a pipeline with a stage in a thread
  - What: after `f | cat` (`f` a function alias or a group), even one that ended normally, or `f &`, ^C no longer stops Python code on the main thread: `spin` alone then hangs the shell for good. xonsh's `ProcProxyThread.__init__` installs its SIGINT handler, and only `wait()`, called for the last stage alone, puts the old one back. (There before T55, but it is T55's concern.)
  - Where: `XonshBackend._start`: on the main thread, read the handler before `run_subproc` and put it back in the `finally`, for a background start too. Checked by hand on a copy: it works.
  - Also: when the last stage is a thread (`seq 2 | spin`), ^C leaves the next prompt on the line of the `^C`. Print the newline that `spin | cat` gets, at the prompt only.
  - Proof: a case row: `signal.getsignal(SIGINT)` is the same after `g | cat`, `seq 2 | g`, `g | g`, `g &`. Rows in `test_pty.py`: `echo a | g` then `spin`, ^C; `spin | cat`, ^C, then `spin`, ^C; `tick &` then `spin`, ^C: the prompt is back each time; `echo a | spin`, ^C: the prompt starts a line. The ^C rows 20 times under load.
- [x] R2 `sys.stdin` of a stage is the pipe
  - What: `seq 3 | { import sys; for l in sys.stdin: print(l) }` prints nothing in a script and reads the *terminal* at the prompt; `input()` too. A group has no `stdin` parameter, so its Python code cannot read the pipe at all. (`( … ) < file` alone works.)
  - Where: `runtime/xonsh_aliases.py`: a dispatcher for `sys.stdin` by thread, as xonsh has for stdout and stderr, registered by `_Guarded` for the stage's stdin when it has one, and by `_point` for fd 0 (`streams.py` calls it for 1 and 2 only), so that a group redirected inside a stage follows. The main thread and threads that are not a stage see the process's own stream: same `fileno()`, `isatty()`, `buffer`. A command started after a partial Python read gets what Python's buffer did not take, as with any program. `_caller`'s special case for fd 0 goes if the dispatcher covers it.
  - Docs: reference.md, Function aliases ("its Python code reads the process's `sys.stdin`") and Subshells; decision 176; the "function aliases" row of `differences_from_xonsh.toml` if it says so.
  - Proof: rows in `groups.xo`: the example above, `input()`, `( … )` as well as `{ … }`, two Python stages in a row, `seq 3 | { { for l in sys.stdin: … } < f; }`, a function alias that reads `sys.stdin`; `seq 3 | { x = 1; cat }` unchanged. At the prompt by hand: the example, then a command that reads the terminal.
- [x] R3 A variable without a text says so in a word, with a hint that helps
  - What: `$FOO = [1, 2]` then `echo $FOO` says "`$FOO` is not set", which is false. And `def EDITOR(): …` then `true` hints `@(EDITOR)`, which has nothing to do with `true`.
  - Where: `detyped_value` (`runtime/xonsh_env.py`) raises `text_of`'s error; `interpreter/sources.py` `env_str` makes it None for completion, and the other callers of `env_str` are checked. In a word the hint stays `@(FOO)`, or `@($FOO)` when the session has no global `FOO` (`@(FOO)` is a `NameError` there). From `check_texts` it is: `del $FOO`, or another name for the value.
  - Proof: rows in `variables.xo`: `echo $FOO`, `echo "${FOO:-d}"`, the hint in both cases and when a command starts, each hint tried; a completion row where such a variable is in the word.
- [ ] R4 The hints for bash forms work inside a body
  - What: `( type ls )`, `$(type -p ls)`, `( for f in a b; do echo $f; done )`, `( if true; then echo a; fi )`, `( while true; do …; done )` say only "invalid syntax" (before T53: "command not found", with a hint for `type`). At the top level each has its message and hint.
  - Where: `compiler/bash_forms.py`: `_starts` also gives the statement starts inside the bodies that are open at the error, and what a recogniser reads ends at the body's closer (the error of `( type ls )` is at the `)`). For `type`, no other change of words.
  - Proof: rows in `test_bash_forms.py`: each form above in `( … )`, `{ … }` and `$(…)`, on one line and on lines of its own; a Python error in a body that is no bash form keeps its message.

### [ ] T56 `$x` and `x` are looked up the same way

**Waits for §8.2** (builtins before the environment, skipped by `$x`) **and §8.3** (`$y` before `y = …` raises `UnboundLocalError`).

- **Concern**: §2. Today `x = 1; echo $x` is "`$x` is not set" and `print(HOME)` a `NameError`. The guard for exported locals is T58's.
- **Do**:
  - `compiler/variables.py` (the pass of T52). `lower_module` marks the nodes that stand for a `$NAME` (an attribute `xoxo_env` on the `Subscript`, and on the `("env", …)` tuple of a word); the pass changes those whose name is local or free, and leaves the rest as they are, so the golden cases do not change:
    - in P, `$x` is the name `x`, for a read and for `del`. Its assignment is T58's: until then `$x = v` with a local `x` keeps today's meaning;
    - in a word, `("env", "x")` becomes `("var", "x", x)`: the value, evaluated in place, so an unassigned local is Python's own error; `env_default` the same.
  - Runtime, for a name that is not local: `Session.variables` as a mapping: `STACK`, then the namespace, then `backend.env` (which gives Xonsh's defaults). `Ops.env`, `EnvView` (`@.env`) and `_ExpansionEnv.env_str` read through it. Builtins are never in it: an unset `$dir` is "not set".
  - A word takes `text_of` (T52). A value without a text is `ExpansionError`: `$x: a list has no text form here`, hint `@(x)`.
  - Bare names: `namespace["__builtins__"]` becomes a dict subclass, a copy of `vars(builtins)` without `_`, whose `__missing__` looks in the live `vars(builtins)`, then in the environment (what is *set*, not Xonsh's registered defaults), else raises `KeyError` (Python then raises its `NameError`). Functions keep it, so it works in lambdas, comprehensions and class bodies. A builtin *replaced* after start-up (`builtins.open = …`) is not seen by xoxo code; one *added* is. Say so in the class's docstring.
  - `runtime/notfound.py`, `completion` and `dir()` do not change: the environment is not in the namespace.
- **If the PO answers otherwise**: §8.2 (environment first), `__missing__` is not enough, since it is called only for what the dict lacks: each environment name that is also a builtin has to replace it in the dict, at start-up and at each write. §8.3, the `"var"` part takes a thunk and falls back to `Session.variables` on `UnboundLocalError`.
- **Tests**: `variables.xo`: `x = 1` then `echo $x`; `def f(n): $ echo $n`; a closure; `@ print(HOME)`, `@ print([HOME for _ in "a"])`, in a function, a lambda and a class body; `echo $dir` and `@ print($dir)` are errors; `@ print(nope)` a `NameError` with its caret; `x = [1]` then `echo $x` the error with its hint, `echo @(x)` works; `$PATH.append("/x")` still typed; `def f():` with `$ echo $y` before `y = 1` raises `UnboundLocalError`; `${x:-d}` with a local, a global, nothing.
- **Perf**: in `-m perf`, a loop that reads one global and one builtin, against the same loop under plain Python. Measured on 2026-12-21: 1.3× with the mapping alone (1.45× on 3.13). The budget is written in T58, with the guard.
- **Done**: the rows pass. One session.

### [ ] T57 Shell and process variables

**Waits for §8.1** (the two lists; only process variables are written back to `os.environ`).

- **Concern**: §5. `PATH = "/bin"` must change command lookup at once, and `LANG = "C"` the process.
- **Do**:
  - The lists in one module that both the compiler and the runtime may import (`syntax/shell_names.py`, as `keywords.py`): `SHELL = {PATH, PWD, OLDPWD, CDPATH, HOME}`, `PROCESS = {LANG, TZ}` and every `LC_…` name; `is_shell_name(name)`.
  - `compiler/variables.py`: such a name whose scope is `"global"`, or that is bound at the own level of a `"subshell"` body (T54) without `nonlocal`, is read, assigned, augmented and deleted as `__xoxo__.env['NAME']`; so a target inside a tuple works too. In a function where it is local it is a plain local.
  - Compile errors at the binding, "`PATH` cannot be bound by `for`", hint `PATH = …`: `for`, `import`, `def`, `class`, `with`, `except`, `:=`, `match`, when the name is not local to a function.
  - A `SyntaxWarning` (`warnings.warn_explicit`, as `lower._warn_again` does) for a local that a function *assigns* (not a parameter): "`LC_ALL` is a plain local here: commands do not see it", hint `local -x LC_ALL = …`. No warning when the function exports it (T58).
  - Runtime: these names never go to the namespace: `Variables` skips it for them. In the main shell (no layer holds the name) a write goes to the global layer, and for a process variable then, under one lock: `os.environ` is set or deleted, and `time.tzset()` for `TZ`, `locale.setlocale(LC_ALL, "")` for the others. `locale.Error` prints `xoxo: warning: LC_ALL: cannot change locale (xx)` and the value stays, as bash. Under a layer (an exported local, a subshell) only the layer changes. Xonsh's converter for `LC_*` calls `setlocale` itself: a value for a layer must not go through it.
- **Tests**: `variables.xo`: `PATH = "/nowhere"` then `ls` → 127, and `PATH = ["/bin", "/usr/bin"]` works; `PATH += ["/x"]`; `TZ = "Asia/Tokyo"` then `time.tzname`, `os.environ["TZ"]` and `date +%Z` agree; `LANG` in a function with `global LANG`; `HOME = "/x"` then `echo ~`; the error of each binding form; the warning, once, with its line; a parameter named `HOME` gives none. Restore the locale and `TZ` in the test process.
- **Done**: the rows pass. One session.

### [ ] T58 Exported locals and `$X = v` in a function

Waits through T56.

- **Concern**: §3 in a function, and level 2 of §2. The meaning, reached by `$X = v`; the keywords are T59.
- **Do**:
  - `compiler/variables.py`, in a function where `X` is local or free:
    - `$X = v` is `X = v` then `__xoxo__.export('X', lambda: X)`. `Ops.export` puts the lambda's closure cell in the innermost layer of this call. The layer holds the *cell*, so the function's later `X = w` reaches children, and a callee's `$X = w` reaches the function, with nothing to keep in step. An empty cell (`del X`) counts as absent.
    - a function that has such a statement runs its body in `with __xoxo__.exports():` (a new `Layer`, pushed and popped), after its docstring. The nested function of a `"block"` body (T54) uses the layer of the function around it.
    - in a generator or an `async` function, exporting a local is a compile error: "a generator cannot export a local: the value would leak at each `yield`", hint `@.env.swap(X=…)`.
  - `$X = v` where `X` is not local stays `__xoxo__.env['X'] = v`: `variables.write` assigns the caller's cell, else T52's rule applies.
  - `EnvView.swap` pushes a `Layer` for the block instead of writing and restoring.
  - The guard on bare reads: each `Load` of a name whose scope is `"global"` (builtins included, xoxo's own and dunder names not) is `(x if not __xoxo_n__ else __xoxo__.read('x'))`, in functions and in module code (a sourced file can run under a call). `__xoxo_n__` is a global of the namespace: how many layers with a cell are active in the process, changed under a lock by `pushed`. `Ops.read` looks in `STACK`, the namespace, the builtins, the environment, else raises Python's `NameError` with its `name`. Not a walrus in the expression: it is illegal in some comprehensions.
  - `--dump python` shows the tree before this pass, as it is what people read. Say so in `cli`'s help.
- **Tests**: `variables.xo`, §7's list: `f` calls `g`: `g` does not see `f`'s plain local, sees its exported one, and so does `g`'s child, until `f` returns, also by an exception; `$X =` in a callee changes the caller's local; a global that a callee reads is hidden by a caller's export; recursion; `$MODE = "fast"` in a function outlives it; `with @.env.swap(X=1): g()`; `NAME=v cmd` inside; the generator error; another thread sees nothing.
- **Perf**: a `-m perf` budget on T56's loop: at most 2.5× plain Python with no export active, 10× with one. Measured on 2026-12-21, guard and mapping together: 1.1–1.7× (1.2–2.2× on 3.13), then 2.5–5× with one active.
- **Done**: the rows and the budget pass. One session.

### [ ] T59 `export` and `local -x`

**Waits for §8.4** (`export NAME=word` accepted, `NAME=value` alone still an error) **and §8.5** (no `local` without `-x`).

- **Concern**: §3's statements. Today both are "command not found" with a hint.
- **Rule**: at a statement start, `export` or `local -x` followed by a blank and a name:
  - `export X = v`, `local -x X = v` (a blank before the `=`): Python after the `=`. `export X = v` is `$X = v`.
  - `export X=word`, `local -x X=word`: a U word, expanded without globbing as in `NAME=word cmd`; the value is a string.
  - `export X`, `local -x X`: no value. Several names or `X=word` may follow each other: `export A B=1`.
  - `export X` exports what `X` names: a local (as T58), a session global (flagged), at the top level also a name only in the environment (nothing to do); nothing of that name is `NameError`. `local -x X` declares it: a later `X = …` in the function is exported from then on. At the top level `local -x` is a compile error, hint `export`.
  - Errors with a hint: `local X = 1` ("an assignment already makes a local", `X = 1`), `export -n X` (`del $X`), other options and `export` alone ("not implemented yet").
  - `export = 1` and `export(x)` stay an assignment and a call: a soft keyword. `$ export` is the command.
- **Do**:
  - `syntax/starts.py`: the statement is P in its `X = v` form, else U. `tokens.py`: `Tok.EXPORT` (value `export` or `local`), one token for `local -x`. `keywords.py` and reference.md's **Keywords.** paragraph (a test compares them): list the two apart, as soft.
  - Nodes: with `= v`, a hole over `export X` in a Store position: an `EnvRef` with a field `how: Literal["env", "export", "local"]`, so the rest of the statement is Python's. Without, a hole `Exports(how, items)`, each item a name and a `Word | None`, lowered to statements.
  - `compiler/variables.py`: `local -x X` makes `X` a local of the function (T50's scopes must see it as a binding) and exports its cell at once, empty until assigned.
  - `highlight.py` and `lsp/tokens.py`: keyword, then variable. Completion: `export ⇥` offers session globals and environment names, `export X = ⇥` Python, `export X=⇥` a word; `export` and `local -x` at a statement start. Both shadows: `export X = v` is `X = v`, so jedi types it.
  - `runtime/notfound.py`: the hints of `export` and `local` say the new forms; `declare`, `typeset` and `unset` keep theirs.
- **Tests**: `test_statement_start.py`, `test_scanner_modes.py`, `test_highlight.py`, `test_contexts.py`, `test_shadow.py`: a row per form. `variables.xo`: §1's `export x` and `sorted_c`; each error; `export A=1 B=$(echo 2)`; `export PATH="$PATH:/x"` then `@ print($PATH[-1])` → `/x`; `f(x): export x`. Properties with seeds 1–6; `-m perf`.
- **Done**: the rows pass. One session.

### [ ] T60 Subshells on the calling thread: a layer instead of a snapshot

**Waits for §8.6** (standalone `( … )` and `$(…)` stay on the calling thread) **and §8.7** (`export X` in a subshell puts the value in the subshell and does not flag the outer global).

- **Concern**: §6. `subshell()` copies every variable and compares them all on the way out (most of the 8 ms that `$(…)` adds to `${ … }`).
- **Do**:
  - `runtime/subshell.py`: `with variables.pushed(variables.snapshot())`, to which the shell and process variables are added by value, instead of `env` and `_restore_env`. The cwd, the umask and `DIRSTACK` are restored as today, the cwd without a write to `$PWD` (the outer value was never touched).
  - **Departs** from §2's order: a subshell's own variables are read with the function exports (level 2), before the globals, for children too. With them at level 5, `x = 1; ( $x = 2; echo $x )` would print 1. So `$X = v` in a subshell always writes its layer, and T52's rule (assign the global, flag it) is the main shell's only.
  - `compiler/variables.py`, for the same reason: in a `"subshell"` body that has `$X = v` or `export X`, where `X` is not the body's own local, every read of `X` in the body and the functions defined in it is `__xoxo__.own('X', lambda: X)`: the layers, then the name. Else a closure would hide the subshell's value: `def f(): y = 1; ( $y = 2; echo $y )` must print 2.
  - `export X` in a body: `X` local to the body, its cell; else its current value, copied into the layer.
  - `exit`, `$?`, `$LAST_RETURN_CODE` and redirections do not change.
- **Docs**: architecture.md: "The subshell is fork-less" rewritten, and `XSH.env` in State owners.
- **Tests**: `groups.xo`: §1's last example (`locale` prints C, then nothing outlives it); the two cases above, with a child too; `export x; ( $x = 2 ); echo $x`; `( $NEW = "v" ); echo $NEW` an error; `( del $EDITOR; printenv EDITOR )` → status 1, set after; `( $PATH.append("/x") )` leaves `$PATH` alone; `( source-bash f.sh )` leaves no variable; `( LC_ALL = "C" )` does not change `locale.setlocale(LC_ALL)`; nested subshells; an exception inside. `tests/runtime/test_subshell.py` rewritten for layers. A `-m perf` row: `$(true)` costs at most 2 ms more than `${ true }`.
- **Done**: the rows pass; `_restore_env` is gone. One session.

### [ ] T61 Stages and `&` in their own shell

**Waits for §8.6** (only stages and `&` get a thread).

- **Concern**: §6. The cwd is the process's, so `(cd /usr; sleep 0.4; pwd) | { sleep 0.3; pwd; cat; }` prints `/usr` twice (decision 203). Variables too are shared by the stages.
- **Do**:
  - Where a stage or a function alias goes to Xonsh's thread (`_stage_function`, `XoxoAliases._Guarded`), take `contextvars.copy_context()` on the calling thread when the pipeline is built and run the body in it with `ctx.run`; inside, push `variables.snapshot()` as T60 does. A function alias as a stage or with `&` becomes a subshell too: its `cd` and its `$X = v` no longer reach the shell. `THREADED` and `RUNNING` are set inside `ctx.run`, as now.
  - First thing in the thread, on Linux: `os.unshare(os.CLONE_FS)`; the cwd and the umask are then the thread's, and nothing restores them. If it fails (`OSError`: a sandbox), treat it as another system.
  - Elsewhere: `cd`, `pushd` and `popd` in such a thread are an error, status 1: "cd: a pipeline stage cannot change directory on this system", hint `( cd DIR; … )` alone or `git -C DIR`. Move the backlog item "`cd` in a subshell thread outside Linux" (`../../ws-xoxo/backlog/agent-proposed.md`) to a comment there. `Backend.chdir` and `wrap_cd` ask one function, `own_cwd()`, which a test can patch.
  - `( L ) &`, `{ L } &` and `f &`: `parser._background` accepts one group; it runs as a stage does, `[N]` without a PID. Decision 8's reason was the shared cwd. `a && b &` and `!( ( L ) )` stay errors, with the hint `( a && b ) &`. `kill`, `fg` and ^Z on such a job: what `f &` does today; say it in reference.md.
  - `DIRSTACK` stays Xonsh's one list, saved and restored around a stage as today.
- **Docs**: reference.md, Subshells and Aliases; architecture.md, Processes and threads; decisions 8 and 203 rewritten.
- **Tests**: `groups.xo`: the example above prints the shell's directory, then `/usr`; two stages that `cd` at once; `( umask 077; … ) | cat` leaves the umask; a stage started in `sorted_c` sees `LC_ALL=C`; `$X = v` in a stage changes neither the caller's cell nor the other stage; a `ContextVar` set by the caller is read in the stage; `(sleep 0.1; echo a) &` then `echo b; sleep 0.5` prints `b`, `a`; `own_cwd` patched to False gives the error.
- **Done**: the rows pass, those with two threads 20 times under load. One session.

### [ ] T62 Tools: names that come from the environment, or from nowhere

Waits through T56, T57 and T59.

- **Concern**: §2 and §7, step 6: a forgotten name silently reads the environment. Tools mark it.
- **Do**:
  - `Scopes.unresolved()` (T50): the `Load` names whose scope is `"global"`, that no module-level code binds, and that are not builtins, shell or process names, nor what xoxo and Xonsh add (`aliases`, …: `lsp/sources.py` knows them). Empty when the file has `from … import *`, `source…`, `exec` or `globals()`: it may bind anything.
  - Server: such a name has the class `p.name.environment`: token type `property`, as `$NAME`. When it holds a lowercase letter, a warning diagnostic too: "`foo` is not defined here: it would be read from the environment". It comes with `analyse(warnings=True)`, never from a run.
  - REPL: a text being typed rarely parses, so `repl/lexer.py` marks names as `mark_unknown` marks commands: a `p.name` that is not in the namespace, the builtins or the names the buffer binds. "Binds" is read from the tokens and errs toward bound: a name before `=`, `:=` or `,`, or after `for`, `as`, `import`, `def`, `class`, `global`, or in the parameters of a `def` or `lambda`. Style in `config.style`: that of `$NAME`, when the variable is set; the plain name's plus an underline when it is not.
- **Tests**: `test_scopes.py`: a row per exclusion. `tests/lsp/`: the token type, the warning for `foo`, none for `FOO`. `tests/repl/test_lexer.py`: the two styles, no mark inside a `def` for its parameters. `-m perf` (F8, L1).
- **Done**: the rows pass. `rc.xo` and `tests/cases/*.xo` give no false warning, or the list of those left is in the report. One session.

### [ ] T63 Docs, the design's examples as tests, close

- **Do**:
  - `tests/cases/design_variables.xo`: every example of §1 as a script, and as typed at the prompt in `tests/e2e/test_repl.py`; each point of §7's "What tests must show" is a row somewhere: list in the report which row proves which.
  - `differences_from_bash_and_zsh.md`: `x=3`, `export X=1`, `local`, `declare`; new rows for a local read before its assignment, `x=1; (x=$x+1)`, an inherited name assigned in a subshell (`( EDITOR = "vim"; git commit )`: `$EDITOR = …` there), a plain local that commands do not see.
  - `differences_from_xonsh.toml`: Environment variables (`$x` reads Python names, bare names reach the environment, a global of an exported name is that variable, a value with no text is an error), then `tools/gen_docs.py`. `tour.md`: Variables, and "Groups and subshells". `config.md`: what `os.environ`, `subprocess` without `env=` and `expanduser` see (§4, last paragraph). `glossary.md`: Subshell, Exported local, Shell variable, Process variable. `rc.xo`: its examples in the new style where that is simpler.
  - reference.md: read the **Variables** section as a whole; Restrictions keeps `NAME=value`, with the hint `export NAME=value`.
  - architecture.md: threads, State owners and the rules of `XSH.env`, against the code as built.
- **Done**: the full suite on 3.14 and 3.13, `-m perf`, `tests/test_docs.py`; decisions 207 and 208 say what was built. One session.


## Wish list

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.





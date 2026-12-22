# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `../../ws-xoxo/backlog/nahoj.md` (the PO's), `../../ws-xoxo/backlog/agent-proposed.md` and `../../ws-xoxo/xonsh_backlog/` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T50–T55 closed (`git show e088d1f:project/TASKS.md`: their texts and the review's fixes R1–R4).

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

## Variables, exports and subshells (T56–T66)

Builds the PO's design, [notes/2026-12-21](notes/2026-12-21_variables-exports-subshells-design.md) ("§N" below is a section of it). Read it before any of these tasks: a task says how and where, the design says what. Where a task departs from it, the task says "Departs".

**Order**: T64, T65, T56, T57, T66, T58, T59, T60, T61, T62, T63, as they stand below. Each needs those before it. Nothing waits for the PO: they accepted §8 on 2026-12-22, with the change that T66 builds.

§8.8 (`source` unchanged) is no work: a file run by `source` runs in the session's namespace, as today. T69 changes this in a subshell.

**Facts that hold for all of them** (checked on 2026-12-21, Python 3.13 and 3.14, `xonsh==0.25.0`):

- xoxo code has one namespace, `Session.namespace` (prompt, script, `source`, aliases). There is no `.xo` import, so §3's "another module's global" cannot occur yet: write no code for it. A Python library keeps its own globals (its `HOME = …` is private) because xoxo never compiles it.
- At a statement start, `HOME` and `$x` alone are commands. Rows use `@ print(HOME)`, `echo $x`, and `$ ` before a command in a block.
- At the top level a statement after `;` keeps the mode of the one before it, whatever set it: `x = 1; ( echo a )` and, in a block, `y = 1; ( echo a )` are Python errors. Rows put the subshell on its own line, or write `$ ( … )`. In a body only `$ ` and `@ ` carry over (T64).
- "Subshell" is `( … )`, "group" is `{ … }`, "body" is what is inside either or a form (T65).
- Each task updates the paragraph of `docs/language/reference.md` that it changes; the other pages are T63's.

### [x] T64 The mode of a statement in a body

- **Concern**: §6, "How the statements of a body are read"; decision 208. T53 starts every statement of a body in U, also after `@ …;` and after a header's colon. `(echo hi; @ x = f(); a, b = x)` must be Python after the `@ `, and the block of a `for` is P.
- **Rule**, for a statement in a body:
  - at the start of a line at the base, or first in the body: U by default, as today;
  - after the colon of a header, and in the lines of its block: P by default, exactly as at the top level (after `;` too: `$ ` carries, else P);
  - after `;` or `&` elsewhere: the mode of the last `$ ` or `@ ` that started a statement on this line, else U. A statement that is Python without `@ ` (assignment, keyword, call, …) changes nothing for the next one.
  - The other rows of "How a statement starts" apply unchanged, with the same keywords: `$(type ls)` stays the error it is.

```xoxo
( x = 2; locale )                         # `locale` is a command
( echo a; @ x = "bc"; y, z = x; print(z) )      # Python from `@ ` on
( @ x = 1; $ echo a; echo b )             # `echo b` is a command
( for f in g"*.py": $ wc -l @(f); echo done )   # `$ ` carries: `echo done` runs in the loop
( for f in g"*.py": print(f); echo done ) # error: `echo done` is Python, hint `$ `
{ $ echo a; for f in fs: g(f); h(f) }     # the block is P, also after `$ `
```

- **Do**: `syntax/scan_module.py`:
  - `scan_body`: the default is `state.line_default` (`frame.at_base` no longer forces U after a colon).
  - `_statement`: `state.statement_mode`, what a `;` keeps, is set by a U statement and by `OPEN_P`. In a body, at the base and with no header colon before on the line (`state.line_colon`), any other P statement leaves it as it was. The module frame does not change.
  - `scan_p._header_colon` sets `statement_mode` to P with `line_default`, so that the `;` of a block never sees what was before the header.
  - Check `state.checkpoint`, `open_body`/`close_body` (they save these fields) and what `completion/analyze.py`, `syntax/status.py` and `syntax/nesting.py` assume of the default mode in a body.
- **Tests**: `test_scanner_modes.py` ("Python statements in groups and forms") and `test_parser.py`: the examples above and in each kind of form, `&` as `;`, nested bodies (`$ ( … )` in a `for`'s block starts in U), a newline at the base after `@ `. Rows that relied on U after a colon get `$ `: `groups.xo`, `test_file_shadow.py`, `completion/contexts.py`, etc. A row: `true && (echo hi; @ print(1); print(2))` prints `hi`, `1`, `2`. Properties with seeds 1–6; `-m perf`.
- **Docs**: reference.md: "Statements in groups and forms" (the rule, its examples), and the one-line `for` examples of "Python statements in a body". Use `$($ import shot.png)` (ImageMagick) for a command named like a keyword: xoxo has no `type` command.
- **Done**: the rows pass. One session.

### [x] T65 "Subshell" and "group" as bash says them

- **Concern**: the docs and the code call `( … )` a group; in bash, `( … )` is a subshell and `{ … }` a group. No behaviour changes.
- **Words**: `( L )` is a **subshell**, `{ L }` a **group**, "a subshell or a group" for both, **body** for the statements inside these or a form. `$(…)` still *runs in* a subshell.
- **Do**:
  - `glossary.md`: Group, Subshell, a new Body; Pipeline and Current destination use them.
  - reference.md (and its links), words.md, tour.md, `differences_from_bash_and_zsh.md`, `differences_from_xonsh.toml` then `tools/gen_docs.py`, architecture.md, decisions 203 and the others that say "group" for `( … )`, `project/skills/`. Headings: "Statements in groups and forms" becomes "Statements in a body" and "Python statements in a body" becomes "What Python binds in a body". In the grammar `group` becomes `compound`.
  - Messages and hints: "a group in a group needs a space" is about subshells, "left of the first line of the group" about the body, etc. Search `group` in `src/`.
  - Code: `nodes.Group` becomes `Compound` (it is both, with its `subshell` flag), `Tok.GROUP_OPEN` becomes `SUBSHELL_OPEN`, and the helpers, comments and docstrings follow. `runtime.aliases.Group` stays: it runs as `{ L }`. Process groups and regex groups are other things.
  - Test names and comments where they say the wrong word; `groups.xo` keeps its name. `project/notes/` is not touched.
- **Tests**: those of the messages; `tests/test_docs.py`.
- **Done**: `rg -iw 'groups?' src docs` has no line where the word means `( … )`; the suite and `-m perf` pass. One session.

### [x] T56 `$x` and `x` are looked up the same way

- **Concern**: §2. Today `x = 1; echo $x` is "`$x` is not set" and `print(HOME)` a `NameError`. The guard for exported locals is T58's.
- **Do**:
  - `compiler/variables.py` (the pass of T52). `lower_module` marks the nodes that stand for a `$NAME` (an attribute `xoxo_env` on the `Subscript`, and on the `("env", …)` tuple of a word); the pass changes those whose name is local or free, and leaves the rest as they are, so the golden cases do not change:
    - in P, `$x` is the name `x`, for a read and for `del`. Its assignment is T58's: until then `$x = v` with a local `x` keeps today's meaning;
    - in a word, `("env", "x")` becomes `("var", "x", x)`: the value, evaluated in place, so an unassigned local is Python's own error; `env_default` the same.
  - Runtime, for a name that is not local: `Session.variables` as a mapping: `STACK`, then the namespace, then `backend.env` (which gives Xonsh's defaults). `Ops.env`, `EnvView` (`@.env`) and `_ExpansionEnv.env_str` read through it. Builtins are never in it: an unset `$dir` is "not set".
  - A word takes `text_of` (T52). A value without a text is `ExpansionError`: `$x: a list has no text form here`, hint `@(x)` and nothing else (the PO: no `del $x` there).
  - Bare names: `namespace["__builtins__"]` becomes a dict subclass, a copy of `vars(builtins)` without `_`, whose `__missing__` looks in the live `vars(builtins)`, then in the environment (what is *set*, not Xonsh's registered defaults), else raises `KeyError` (Python then raises its `NameError`). Functions keep it, so it works in lambdas, comprehensions and class bodies. A builtin *replaced* after start-up (`builtins.open = …`) is not seen by xoxo code; one *added* is. Say so in the class's docstring.
  - `runtime/notfound.py`, `completion` and `dir()` do not change: the environment is not in the namespace.
- **Tests**: `variables.xo`: `x = 1` then `echo $x`; `def f(n): $ echo $n`; a closure; `@ print(HOME)`, `@ print([HOME for _ in "a"])`, in a function, a lambda and a class body; `echo $dir` and `@ print($dir)` are errors; `@ print(nope)` a `NameError` with its caret; `x = [1]` then `echo $x` the error with its hint, `echo @(x)` works; `$PATH.append("/x")` still typed; `def f():` with `$ echo $y` before `y = 1` raises `UnboundLocalError`; `${x:-d}` with a local, a global, nothing.
- **Perf**: in `-m perf`, a loop that reads one global and one builtin, against the same loop under plain Python. Measured on 2026-12-21: 1.3× with the mapping alone (1.45× on 3.13). The budget is written in T58, with the guard.
- **Done**: the rows pass. One session.

### [x] T57 Shell and process variables

- **Concern**: §5. `PATH = "/bin"` must change command lookup at once, and `LANG = "C"` the process.
- **Do**:
  - The lists in one module that both the compiler and the runtime may import (`syntax/shell_names.py`, as `keywords.py`): `SHELL = {PATH, PWD, OLDPWD, CDPATH, HOME}`, `PROCESS = {LANG, TZ}` and every `LC_…` name; `is_shell_name(name)`.
  - `compiler/variables.py`: such a name whose scope is `"global"`, or that is bound at the own level of a `"subshell"` body (T54) without `nonlocal`, is read, assigned, augmented and deleted as `__xoxo__.env['NAME']`; so a target inside a tuple works too. In a function where it is local it is a plain local.
  - Compile errors at the binding, "`PATH` cannot be bound by `for`", hint `PATH = …`: `for`, `import`, `def`, `class`, `with`, `except`, `:=`, `match`, when the name is not local to a function.
  - A `SyntaxWarning` (`warnings.warn_explicit`, as `lower._warn_again` does) for a local that a function *assigns* (not a parameter): "`LC_ALL` is a plain local here: commands do not see it", hint `local -x LC_ALL = …`. No warning when the function exports it (T58).
  - Runtime: these names never go to the namespace: `Variables` skips it for them. In the main shell (no layer holds the name) a write goes to the global layer, and for a process variable then, under one lock: `os.environ` is set or deleted, and `time.tzset()` for `TZ`, `locale.setlocale(LC_ALL, "")` for the others. `locale.Error` prints `xoxo: warning: LC_ALL: cannot change locale (xx)` and the value stays, as bash. Under a layer (an exported local, a subshell) only the layer changes. Xonsh's converter for `LC_*` calls `setlocale` itself: a value for a layer must not go through it.
- **Tests**: `variables.xo`: `PATH = "/nowhere"` then `ls` → 127, and `PATH = ["/bin", "/usr/bin"]` works; `PATH += ["/x"]`; `TZ = "Asia/Tokyo"` then `time.tzname`, `os.environ["TZ"]` and `date +%Z` agree; `LANG` in a function with `global LANG`; `HOME = "/x"` then `echo ~`; the error of each binding form; the warning, once, with its line; a parameter named `HOME` gives none. Restore the locale and `TZ` in the test process.
- **Done**: the rows pass. One session.

### [x] T66 `NAME=word` assigns a string

- **Concern**: §3, decision 209. `x=3` as a U statement is an error today.
- **Rule**: a command made only of `NAME=word` items assigns each, from left to right, as `NAME = v` would there. `v` is the word expanded as in `NAME=word cmd` (no globbing), always a `str`; `x=` is `""`.
  - Allowed as a whole U statement and as an operand of `&&` and `||`, where its value is true (`<returncode=0>`) even for `""`. `$?` is left as it is by a whole statement.
  - Errors: with `|`, `|&`, `|$`, `<|`, `|>`, `!`, `&`, a redirection or in `!(…)`: "`NAME=value` alone has no effect here"; in a string alias: today's "an alias is commands, not Python"; `x==3`: "`x==3` is no comparison here", hint `@ x == 3`.
  - Unchanged: `NAME=word cmd`; `$NAME=v cmd` (error); in P, `x=3` is Python's; a `(` in the first word makes it P (`x=int(3)`, `x=(1, 2)`); `x+=3` is a command name.
- **Do**:
  - `scan_ops.ends_command`: no error when the assignments are the whole operand; the errors above otherwise. The REPL no longer sees `x=3` as an error while a command may follow.
  - Parser: a node `Assigns(span, items)`, items as in `UCommand`'s prefix; it is an element that stands alone in its pipeline.
  - Lowering: a whole statement is one `NAME = <text>` per item (the lowering of a prefix's value). An operand is `__xoxo__.assigned(NAME := <text>, …)`, a new op that returns the success. `bodies.py` then treats a body that holds either as one with Python statements, and `scopes.py` sees both as bindings.
  - A shell or process name (T57) has no `:=`: there the item is `__xoxo__.assign('PATH', <text>)`, which writes `env['PATH']`.
  - Both shadows: `x=word` is `x = ""`, so jedi types a `str`. `highlight.py`: the name as a variable, `=` as an operator. Completion after `x=` is that of a prefix's value.
  - `UnboundLocalError` for a name that a subshell's body assigns, as in `( x=$x:b; … )`: the hint (`interpreter/errors.py`): "`x` is assigned in this subshell, so it has no value before; `$x = …` changes the inherited one".
- **Docs**: reference.md: Operators (Restrictions loses the item; its examples), Variables; `differences_from_xonsh.toml` ("`NAME=value` alone") then `tools/gen_docs.py`; the hints in `runtime/notfound.py` and `builtin_unix_commands.md` stay.
- **Tests**: `test_scanner_ops.py` (`ENV_ONLY`), `test_parser.py`, `test_lowering.py`, `test_highlight.py`, `test_shadow.py`, `contexts.py`: a row per form and error. `variables.xo`: `x=3` then `@ print(repr(x))` → `'3'` and `echo $x`; `@ x=3` gives an `int`; `A=1 B=$A`; `x=$(echo a b)`; `x="a b"`; `x=~/a`; `x=*` is `*`; `[[ -n $u ]] || u=d`; `x= && echo ok`; `EDITOR=vim` then `printenv EDITOR`; `PATH=/nowhere` then `ls` → 127; `( x=3; echo $x )` leaves the outer `x`; `{ x=3; }` sets it; `def f(): $ x=3` is a local. In `modes.xo` the row that expects an error changes. Properties with seeds 1–6; `-m perf`.
- **Done**: the rows pass; typed at the prompt too. One session.

### [x] T58 Exported locals and `$X = v` in a function

- **Concern**: §3 in a function, and level 2 of §2. The meaning, reached by `$X = v`; the keywords are T59.
- **Do**:
  - `compiler/variables.py`, in a function where `X` is local or free:
    - `$X = v` is `X = v` then `__xoxo__.export('X', lambda: X)`. `Ops.export` puts the lambda's closure cell in the innermost layer of this call. The layer holds the *cell*, so the function's later `X = w` reaches children, and a callee's `$X = w` reaches the function, with nothing to keep in step. An empty cell (after `del X`) means unset for callees and children until it is assigned again, as in bash and zsh (T52's `lookup` says nothing then: change it, `visible` too, with their tests).
    - a function that has such a statement runs its body in `with __xoxo__.exports():` (a new `Layer`, pushed and popped), after its docstring. The nested function of a `"block"` body (T54) uses the layer of the function around it.
    - in a generator or an `async` function, exporting a local is a compile error: "a generator cannot export a local: the value would leak at each `yield`", hint `@.env.swap(X=…)`.
  - `$X = v` where `X` is not local stays `__xoxo__.env['X'] = v`: `variables.write` assigns the caller's cell, else T52's rule applies.
  - `EnvView.swap` pushes a `Layer` for the block instead of writing and restoring.
  - The guard on bare reads: each `Load` of a name whose scope is `"global"` (builtins included, xoxo's own and dunder names not) is `(x if not __xoxo_n__ else __xoxo__.read('x'))`, in functions and in module code (a sourced file can run under a call). `__xoxo_n__` is a global of the namespace: how many layers with a cell are active in the process, changed under a lock by `pushed`. `Ops.read` looks in `STACK`, the namespace, the builtins, the environment, else raises Python's `NameError` with its `name`. Not a walrus in the expression: it is illegal in some comprehensions.
  - `--dump python` shows the tree before this pass, as it is what people read. Say so in `cli`'s help.
- **Tests**: `variables.xo`, §7's list: `f` calls `g`: `g` does not see `f`'s plain local, sees its exported one, and so does `g`'s child, until `f` returns, also by an exception; `$X =` in a callee changes the caller's local; a global that a callee reads is hidden by a caller's export; recursion; `$MODE = "fast"` in a function outlives it; `with @.env.swap(X=1): g()`; `NAME=v cmd` inside; the generator error; another thread sees nothing.
- **Perf**: a `-m perf` budget on T56's loop: at most 2.5× plain Python with no export active, 10× with one. Measured on 2026-12-21, guard and mapping together: 1.1–1.7× (1.2–2.2× on 3.13), then 2.5–5× with one active.
- **Done**: the rows and the budget pass. One session.

### [x] T59 `export` and `local -x`

- **Concern**: §3's statements. Today both are "command not found" with a hint.
- **Rule**: at a statement start, `export` or `local -x` followed by a blank and a name:
  - `export X = v`, `local -x X = v` (a blank before the `=`): Python after the `=`. `export X = v` is `$X = v`.
  - `export X=word`, `local -x X=word`: a U word, read and expanded as T66 does for `X=word`; the value is a string.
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

### [x] T60 Subshells on the calling thread: a layer instead of a snapshot

- **Concern**: §6. `subshell()` copies every variable and compares them all on the way out (most of the 8 ms that `$(…)` adds to `${ … }`).
- **Do**:
  - `runtime/subshell.py`: `with variables.pushed_subshell()`, instead of `env` and `_restore_env`. The cwd, the umask and `DIRSTACK` are restored as today, the cwd without a write to `$PWD` (the outer value was never touched).
  - `variables.snapshot` keeps the layers apart: the stack of a subshell is a copy of each layer it can see (new cells, `copied` values), then its own layer, which starts with the shell and process variables by value. `_reachable` then needs no stop. T58's count of layers includes a subshell's once it holds a name other than a shell or process one.
  - `del $X` (§3), which today leaves `DELETED` in every subshell: `remove` goes from the innermost layer out. In a function's layer (a copy of it, in a subshell) it drops the cell, and what is under it shows. At a subshell's layer that has the name, or when no layer has it, the innermost subshell's own layer gets `DELETED` (in the main shell, the store's variable is removed, as today). When `X` is a local of the function in which the subshell is written (the compiler knows: free in the body), it is `DELETED` at once.
  - **Inherited names** (§4): a body's own names that are, when it starts, variables of the shell around (in the store, exported globals, or in a layer) are variables of the subshell.
    - `compiler/variables.py`: a `"subshell"` body that binds names itself starts with `__xoxo__.inherit(X=lambda: X, …)`, all of them but `_`, dunder, shell and process names. The op puts the cells of the inherited ones in the subshell's own layer.
    - Such a cell, while it has never been assigned, says nothing: children and callees see the inherited value, a callee's `$X = v` skips it, and a nested subshell's copy leaves it out. After `del X` it means unset: `del X` in the body is followed by `__xoxo__.unset('X')`, which marks it.
    - An `$X = v` or `export X` of the body's own local puts its cell in the same layer, not in one of T58's.
  - **Departs** from §2's order: a subshell's own variables are read with the function exports (level 2), before the globals, for children too. With them at level 5, `( $x = 2; echo $x )` after `x = 1` would print 1. So `$X = v` in a subshell always writes its layer, and T52's rule (assign the global, flag it) is the main shell's only.
  - `compiler/variables.py`, for the same reason: in a `"subshell"` body that has `$X = v` or `export X`, where `X` is not the body's own local, every read of `X` in the body and the functions defined in it is `__xoxo__.own('X', lambda: X)`: the layers, then the name. Else a closure would hide the subshell's value: in a function with `y = 1`, `$ ( $y = 2; echo $y )` must print 2 (in a script, on lines of its own: see the facts above).
  - `export X` in a body: `X` local to the body, its cell; else its current value, copied into the layer.
  - `exit`, `$?`, `$LAST_RETURN_CODE` and redirections do not change.
- **Docs**: architecture.md: "The subshell is fork-less" rewritten, and `XSH.env` in State owners.
- **Tests**: `groups.xo`: §1's last example (`locale` prints C, then nothing outlives it); the two cases above, with a child too; `export x; ( $x = 2 ); echo $x`; `( $NEW = "v" ); echo $NEW` an error; `( del $EDITOR; printenv EDITOR )` → status 1, set after; `del $X` of a caller's export in a subshell of the callee shows the global, twice is unset, and in a subshell of the exporting function is unset at once; `( EDITOR = "vim"; printenv EDITOR )` → vim, the shell's own after, the same with `EDITOR=vim`, with an outer global `export x`, in `$(…)` and through a function that runs `printenv`; `( printenv EDITOR; EDITOR = "vim" )` prints the inherited value; `( EDITOR = "a"; del EDITOR; printenv EDITOR )` → 1; `( new = "v"; printenv new )` → 1; `( $PATH.append("/x") )` leaves `$PATH` alone; `( source-bash f.sh )` leaves no variable; `( LC_ALL = "C" )` does not change `locale.setlocale(LC_ALL)`; nested subshells; an exception inside. `tests/runtime/test_subshell.py` rewritten for layers. A `-m perf` row: `$(true)` costs at most 2 ms more than `${ true }`.
- **Done**: the rows pass; `_restore_env` is gone. One session.

### [x] T61 Stages and `&` in their own shell

- **Concern**: §6. The cwd is the process's, so `(cd /usr; sleep 0.4; pwd) | { sleep 0.3; pwd; cat; }` prints `/usr` twice (decision 203). Variables too are shared by the stages.
- **Do**:
  - Where a stage or a function alias goes to Xonsh's thread (`_stage_function`, `XoxoAliases._Guarded`), take `contextvars.copy_context()` on the calling thread when the pipeline is built and run the body in it with `ctx.run`; inside, push the copied stack as T60 does. A function alias as a stage or with `&` becomes a subshell too: its `cd` and its `$X = v` no longer reach the shell. `THREADED` and `RUNNING` are set inside `ctx.run`, as now.
  - First thing in the thread, on Linux: `os.unshare(os.CLONE_FS)`; the cwd and the umask are then the thread's, and nothing restores them. If it fails (`OSError`: a sandbox), treat it as another system.
  - Elsewhere: `cd`, `pushd` and `popd` in such a thread are an error, status 1: "cd: a pipeline stage cannot change directory on this system", hint `( cd DIR; … )` alone or `git -C DIR`. Move the backlog item "`cd` in a subshell thread outside Linux" (`../../ws-xoxo/backlog/agent-proposed.md`) to a comment there. `Backend.chdir` and `wrap_cd` ask one function, `own_cwd()`, which a test can patch.
  - `( L ) &`, `{ L } &` and `f &`: `parser._background` accepts one subshell or group; it runs as a stage does, `[N]` without a PID. Decision 8's reason was the shared cwd. `a && b &` and `!( ( L ) )` stay errors, with the hint `( a && b ) &`. `kill`, `fg` and ^Z on such a job: what `f &` does today; say it in reference.md.
  - `DIRSTACK` stays Xonsh's one list, saved and restored around a stage as today.
- **Docs**: reference.md, Subshells and Aliases; architecture.md, Processes and threads; decisions 8 and 203 rewritten.
- **Tests**: `groups.xo`: the example above prints the shell's directory, then `/usr`; two stages that `cd` at once; `( umask 077; … ) | cat` leaves the umask; a stage started in `sorted_c` sees `LC_ALL=C`; `$X = v` in a stage changes neither the caller's cell nor the other stage; a `ContextVar` set by the caller is read in the stage; `(sleep 0.1; echo a) &` then `echo b; sleep 0.5` prints `b`, `a`; `own_cwd` patched to False gives the error.
- **Done**: the rows pass, those with two threads 20 times under load. One session.

### [x] T62 Tools: names that come from the environment, or from nowhere

- **Concern**: §2 and §7, step 6: a forgotten name silently reads the environment. Tools mark it.
- **Do**:
  - `Scopes.unresolved()` (T50): the `Load` names whose scope is `"global"`, that no module-level code binds, and that are not builtins, shell or process names, nor what xoxo and Xonsh add (`aliases`, …: `lsp/sources.py` knows them). Empty when the file has `from … import *`, `source…`, `exec` or `globals()`: it may bind anything.
  - Server: such a name has the class `p.name.environment`: token type `property`, as `$NAME`. When it holds a lowercase letter, a warning diagnostic too: "`foo` is not defined here: it would be read from the environment". It comes with `analyse(warnings=True)`, never from a run.
  - REPL: a text being typed rarely parses, so `repl/lexer.py` marks names as `mark_unknown` marks commands: a `p.name` that is not in the namespace, the builtins or the names the buffer binds. "Binds" is read from the tokens and errs toward bound: a name before `=` (`x=3` too), `:=` or `,`, or after `for`, `as`, `import`, `def`, `class`, `global`, or in the parameters of a `def` or `lambda`. Style in `config.style`: that of `$NAME`, when the variable is set; the plain name's plus an underline when it is not.
- **Tests**: `test_scopes.py`: a row per exclusion. `tests/lsp/`: the token type, the warning for `foo`, none for `FOO`. `tests/repl/test_lexer.py`: the two styles, no mark inside a `def` for its parameters. `-m perf` (F8, L1).
- **Done**: the rows pass. `rc.xo` and `tests/cases/*.xo` give no false warning, or the list of those left is in the report. One session.

### [x] T63 Docs, the design's examples as tests, close

- **Do**:
  - `tests/cases/design_variables.xo`: every example of §1 as a script, and as typed at the prompt in `tests/e2e/test_repl.py`; each point of §7's "What tests must show" is a row somewhere: list in the report which row proves which.
  - `differences_from_bash_and_zsh.md`: `x=3` (the same, but a local in a function), `export X=1`, `local`, `declare`; new rows for a local read before its assignment, `x=1; (x=$x+1)`, `unset` (bash's rules, not zsh's), `for … : cmd` in a subshell (needs `$ `), a plain local that commands do not see.
  - `differences_from_xonsh.toml`: Environment variables (`$x` reads Python names, bare names reach the environment, a global of an exported name is that variable, a value with no text is an error), then `tools/gen_docs.py`. `tour.md`: Variables, and "Groups and subshells", `x=3`. `config.md`: what `os.environ`, `subprocess` without `env=` and `expanduser` see (§4, last paragraph). `glossary.md`: Subshell, Exported local, Shell variable, Process variable. `rc.xo`: its examples in the new style where that is simpler.
  - reference.md: read the **Variables** section as a whole.
  - architecture.md: threads, State owners and the rules of `XSH.env`, against the code as built.
- **Done**: the full suite on 3.14 and 3.13, `-m perf`, `tests/test_docs.py`; decisions 207–209 say what was built. One session.

### T67–T69: a subshell keeps what it does

Added by the PO during the run of 2026-12-22. The PO's aim: a subshell behaves as bash's, only cheaper, and the user need not know that nothing forks. Accepted as they are: a `global` or `nonlocal` written in Python reaches outside, and so does a change in place of an object that is no environment variable; `cd` as built.

**They change what T60 and T61 built**, and win over the earlier task texts. For the reviewer: judge T56–T66 as amended by these three; what they replace is not a finding. The design note (§4, §6, §8.8), the reference ("A subshell's variables"), the tour, the glossary and decisions 207 and 210 already say what T67–T69 build: correct them if the build differs. `architecture.md` is each task's.

**Order**: T67, T68, T69. The mechanisms below were tried together in a throwaway prototype on 3bd2053: the probes gave the expected output, the suite passed on 3.14 and the global-read budget held. "Subshell" below includes a stage and a job.

### [x] T67 A subshell's own copy of every exported list

- **Concern**: a change in place reaches the caller through the names that do not go through the layers. On 3bd2053:
  - an exported global (`export XPATH`, or a global named like an inherited variable): `XPATH.append(…)` in `( … )`, a stage, a job, a nested subshell, or a function called there. `$XPATH.append(…)` stays inside: the environment copies on read (`xonsh_env._copy_in`).
  - an exported local, from its own function: `ZPATH.append(…)` and `$ZPATH.append(…)` in a body, in a commands-only body (`( echo @(ZPATH.append("/c") or 1) )`, whose list is a lambda), and in a function nested in the exporter that the body calls. From another function it stays inside already.
- **Do**, globals (`runtime/variables.py`, `subshell.py`):
  - `Variables.lists()`: the exported globals whose value is a mutable container and that no layer holds, each typed by `Store.env_typed` (kept as it is if that raises). On the main thread, `retype` the global first, so that the identity below is that of the typed object.
  - `forked` takes them and puts their `copied` values in a **base layer**, outermost (`subshell=True`), only when there are some. Outermost, so that a caller's export of the same name still wins and `del $X` of it uncovers the copy.
  - `Layer.originals: dict[str, object]`: for each name of a base layer, the global's object when the copy was made. The cell counts only while the namespace still holds that object. So after a function's `global XPATH; XPATH = XPATH + [d]`, which reaches outside (accepted), the subshell sees the new list too: `( add("/g"); add("/h"); echo $XPATH )` prints both. `_cell`, `_cells` and `names` apply this rule; `_copy` keeps `originals`.
  - `hides`: a cell that does not count is skipped; it does not end the search.
  - Bare reads need no compiler change: the guard asks `hides`.
  - Without a `Session` (`tests/backend/` starts pipelines without one) there are no lists. `subshell` and `Fork` get them from the backend's bound variables, not from a module global.
- **Do**, locals (`compiler/subshells.py`):
  - `rewrite_variables` passes the set that `export_locals` returns to `read_layers`, and calls it when that set is not empty too.
  - A read (`x`, `$x`, or a word's part) of an exported local, from any scope other than the function it is a local of, lambdas included, becomes `(__xoxo__.own('x', lambda: x) if __xoxo_n__ else x)`, with `own_env` and `own_part` for `$x`. Not in a scope that declares it `nonlocal`, and not the read in the lambda that `Ops.export` takes the cell from (mark it).
  - Only reads: `del` and `+=` keep the rule of `_is_written`. The names that `_is_written` finds keep their unguarded form.
  - `Ops.own`, `own_env`, `own_part`: outside a subshell, the local.
- **Do**, threads: `xonsh_env._changed_in_place` also allows the replacement in a subshell, whose cells are its thread's own. Today, with `def g(): $MANPATH.append("/n")`, `{ MANPATH = "/m"; g(); echo $MANPATH } | cat` prints `/m` (the same in `( … )` prints `/m:/n`): make it a row.
- **Tests**: `groups.xo`, each printing the list inside, where it is changed, then outside, where it is not:
  - a global by `export XPATH`, and one named like an inherited variable: bare and `$`, in `( … )`, `$(…)`, a stage, a job, a nested subshell, a commands-only body, a called function;
  - a caller's `local -x ZPATH`: the same, from its own function, a function nested in it, and a called one;
  - `printenv XPATH` in the subshell after the change; `( add("/g"); add("/h"); echo $XPATH )` as above; `nonlocal ZPATH; ZPATH = […]` reaches the function;
  - `xs = [1]; ( xs.append(2) )`, not exported, reaches outside (on lines of their own).
  - `tests/compiler/test_variables.py`: the lowering of a nested read. `-m perf`: `test_variables_perf.py` unchanged.
- **Docs**: architecture.md, "The subshell is fork-less": the base layer.
- **Done**: the rows pass, those with a thread 20 times under load. One session.

### [x] T68 Aliases of a subshell

- **Concern**: `( alias x='echo hi' ); x` prints `hi`; so do `$(…)`, a stage, a job, `aliases["x"] = …` in a body, `alias x='echo hi' | cat`, and the aliases of `( source-bash f.sh )`. bash and zsh keep them inside.
- **Do**:
  - `runtime/xonsh_aliases.py`: Xonsh keeps the table in `Aliases._raw` and `_docs`. In `XoxoAliases` both become properties: the running subshell's table if there is one, else the object's own. The running table is a module `ContextVar` that holds `(owner, raw, docs)`; a table of another owner is ignored, as `aliases | {…}` makes other objects. So `aliases`, `XSH.aliases`, `alias`, `unalias`, `source-bash` and Xonsh's lookups follow with no other change. `_system` stays shared.
  - `Backend.forked_aliases()`: copies both dicts now, and returns a callable that gives the context manager under which the copy is the running table. `subshell()` uses both at once; `Fork` copies in `__init__` and enters in `_run`. `tests/fakes.py`: a `nullcontext`.
  - The copy leaves out the `__xoxo_stage_N` entries. A stage's copy is taken while they are in the table, and `{ alias; } | cat` lists one today.
  - `alias` and `unalias` as a stage, or with `&`, run as a user's function alias does there: `XoxoAliases.get` gives a `_Guarded` for them, unless the user replaced them. Without it their thread has an empty context: `( alias x=…; alias | cat )` would list the shell's table, and `alias x=… | cat` would write to it. The other builtins as stages stay as they are (agent-proposed, "A builtin as a stage is no subshell": take `alias` and `unalias` as done there).
  - `interpreter/aliases.py`, `compile`: `exec(alias.code, scope, found)` with a dict of its own for `found`, instead of a name put in the namespace and popped, on which two threads can collide.
- **Tests**: `aliases.xo`: for each of `( … )`, `$(…)`, a stage, a job and a nested subshell, an alias defined there runs there and is not found after; `unalias` of an outer alias inside, which still works after; `aliases["x"] = "…"` and a function alias in a body; a subshell sees the outer aliases; `alias | cat` lists, also inside a subshell that defined one; `alias x=… | cat` leaves nothing; `{ alias; } | cat` has no `__xoxo_stage_`. `test_sources.py`: the aliases of `source-bash` and `source-zsh` in a subshell (skip without zsh). `test_xonsh_compat.py`: `Aliases` keeps its entries in `_raw` and `_docs` only.
- **Docs**: architecture.md, State owners: the alias table.
- **Done**: the rows pass; `test_a_subshell_costs_little` holds. One session.

### [ ] T69 `source` in a subshell stays inside

- **Concern**: after `y = "outer"`, `( source inc.xo )` with `y = "sourced"` in the file leaves `y` as `sourced`; in a job, the shell sees it while the job runs. `( y = 1; source inc.xo; echo $y )` prints 1: the file neither sees nor sets the body's `y`. The variables of `source-bash` and `source-zsh` already stay inside, their aliases with T68. `source-xonsh` (so `source f.xsh`) binds in the session as xoxo's does.
- **Rule**: in a subshell, a sourced file runs as if its top level were the body's. What it binds, exports, or defines is the subshell's:
  - the rest of the body sees it, and so do the functions called there and nested subshells;
  - the file reads and assigns the body's own names (`( y = 1; source inc.xo; echo $y )` prints `sourced`), then the session's globals, which it does not change;
  - a function of the file keeps working on the subshell's names, its `global n; n += 1` included;
  - inherited variables are variables there: `EDITOR = "vim"` in the file reaches the subshell's commands;
  - a local of a *function* around the subshell stays unseen by the file, and hides what the file binds, as for a `source` outside a subshell.
- **Do**, the namespace (`runtime/variables.py`, or a module next to it):
  - `Sourced(dict)`: the globals of the files that a subshell sources. Its own items are what they bound, plus `__builtins__` and `__xoxo_n__` = 1 (code there always asks the layers). It is a field of the subshell's own `Layer`, made at the first `source`; `_count` counts a layer that has one. `_copy` gives a nested subshell a new `Sourced` with the same items (`copied` for an exported one).
  - `__missing__`: the layers' cell (`KeyError` when `DELETED`), then the body's local, then the session's namespace. CPython calls it for a dict subclass in functions and at module level. In a class body it goes from the globals' own items straight to the builtins: so `__builtins__` is a `Builtins` whose `variable` does the same lookup, then the environment. Checked on 3.13 and 3.14.
  - `__setitem__`, which module-level code calls: a dunder name or `_` is a plain item. Else, if the body has a local of that name, or the layers a cell, assign it and drop the plain item; else a plain item. A `DELETED` cell in the subshell's own layer is dropped first, so that `del h`, then `def h`, does not export `h`.
  - `__delitem__`: `KeyError` when the name is not found; else drop the item and empty the body's cell, and `unset_in_subshell` only if the session has the name or it is an inherited variable.
  - `__contains__`, `get`, `keys` and `__iter__` answer for the whole chain (`Variables`, Xonsh's parser). `STORE_GLOBAL` and `dict.update` write plain items directly: fine.
  - `Variables.namespace` becomes the running shell's: the innermost `Sourced` of the stack, else the session's dict, which `lists`, `Sourced` and the `originals` of T67 use under another name. `$x`, bind on write and `export x` then follow. `Session.namespace` stays the session's dict: the prompt, completion and jedi read that.
  - `Variables.export` in a subshell: a name that is a local of the body exports its cell. `Variables.unset`: nothing to do when the running namespace is a `Sourced`.
  - `hides` is true, and `Ops.read` answers, for a plain item of a `Sourced` in the stack, after the cells. Test it in the same loop (`layer.sourced is not None and …`): a second loop broke the 10× budget.
- **Do**, the body's locals:
  - `Ops.inherit` gets them all already: keep every cell in the own layer's `locals`, next to `inherited`. `_copy` copies those that have a value, sharing the new cell with `cells` for an inherited one.
  - `compiler/subshells.py`: T67's guarded read also applies to a name bound by a *subshell's body* and read from any other scope. `Ops.own` looks in the layers, then in `locals`, then calls the lambda. Else `( y = 1; ( source inc.xo; echo $y ) )` prints 1.
- **Do**, who runs files:
  - `run_source` executes in the running subshell's `Sourced`, made if there is none, else in `session.namespace`.
  - Xonsh's `source` executes in `XSH.ctx`: a property on `XSH`'s class that gives the same answer. Not a swap of the attribute, which is the process's.
  - `pipeline.py`: `not_found_message` gets the running namespace (the hint "`fn` is a Python name").
- **Known limits**, in `Sourced`'s docstring: a function defined *outside* the subshell that does `global n; n = …` writes the session's `n` (accepted), and does not see its own write if a file bound `n` in the subshell. `:=` in a comprehension of the file does not reach the body's local of that name.
- **Tests**: `tests/interpreter/test_sources.py`, with files in `tmp_path`, each looking inside, then outside:
  - a variable, a function, a class whose body reads a session global, an import, `$X = v`, `export y`, an alias; in `( … )`, `$(…)`, a stage, a job (the shell does not see them *while* it runs) and a nested subshell;
  - the body's local, read and set by the file, assigned again after (`printenv` when it is exported), and from a nested subshell;
  - `EDITOR = "vim"` with `EDITOR` inherited; after `$y = "mine"`; after `del $EDITOR`; `del` in the file of its own name and of the session's;
  - a counter with `global`, called twice; two nested `source`s of the file that defines it;
  - `source` in a function, called in a subshell, then outside; an alias and a function alias that source a file, as stages;
  - `source f.xsh`; `source-bash` and `source-zsh`: a variable, an alias;
  - a file that raises, and one that runs `exit 3`: nothing is left;
  - `source` outside a subshell: the existing tests, unchanged.
- **Docs**: architecture.md: State owners (the user namespace) and "The subshell is fork-less".
- **Done**: the rows pass, those with a thread 20 times under load; the full suite on 3.14 and 3.13 and `-m perf`, as this is the last task. One long session.

## Wish list

To design and do only if it betters the project, ux+code. wishes can be split into multiple tasks.





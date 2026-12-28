# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75, M76, M77 and T78 to T85 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5), `git show 8b416c8:project/TASKS.md` (M77), `git show 1ceec69:project/TASKS.md` (T78 to T83), `git show e462675:project/TASKS.md` (T84, T85).

## Conventions for implementers

- **Commands** (from the repo root; `uv run tools/test.py` takes the same arguments as `uv run pytest` and runs it in the sandbox: prefer it, AGENTS.md):
  - `uv sync`: create or refresh `.venv`
  - `uv run pytest -n auto`: tests in parallel with `pytest-xdist` (excludes `perf`; about 80 s instead of 137 s on 8 cores); `uv run pytest`: the same serially, for debugging a failure that may depend on the order or the load
  - `uv run pytest -m perf`: latency budgets, always serial (`-n` with `-m perf` is refused by `tests/conftest.py`: other workers' load would make the budgets noise)
  - seeds 1–6: `uv run pytest -n auto --hypothesis-seed=N tests/syntax tests/completion tests/compiler` (the seed reaches every worker)
  - `uv run ruff check --fix && uv run ruff format`: lint and format
  - `uv run mypy src`: type check (strict)
  - all four must pass before a commit. `-m perf` must pass before a commit that touches a budgeted path (scanner, completion, lexer, jedi provider) and in the last task of a milestone (M8 review: it is not run for every task).
- **Milestones.** A feature that takes several tasks is a milestone: a section `## M71: <title>` (what the tasks share: the goal, the design), then its tasks `### [ ] T71.1 <title>`, `T71.2`, etc. It only groups them. A task on its own is `## [ ] T70 <title>`. Milestones and lone tasks share one sequence of numbers, never reused.
- **One commit per task.** Message: `T<id>: <title>`, a blank line, optionally a short body, then `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Tick the task's checkbox in this file in the same commit.
- **When the plan is wrong.** If a task shows that the code, ARCHITECTURE.md, a decision or the task itself is wrong, ambiguous or incomplete, stop and report (what, where, options you see). Do not improvise a design. AGENTS.md says where each kind of fact lives.
- **Scope.** Do only what the task says. A construct the task does not cover is a diagnostic "not implemented yet", never a different reading (ARCHITECTURE.md, Principles, 5).
- **No compatibility with earlier versions of xoxo** (PO, 2026-12-28), as a general rule: xoxo is past its MVP but experimental (0.x.y). What changes or goes leaves nothing behind: no alias, fallback, deprecation, hint about the old form, test that it is gone, or "no longer" in the docs.
- **Clean code.** One concern per module, said in its docstring; respect the import rules in `tests/test_layers.py` (it states and enforces them). When a change does not fit the current structure, restructure instead of piling on. Type every public function.
- **Python versions.** 3.13 and 3.14 (decision 6). `-m perf` runs on 3.14 only. The last task of a milestone and its review also run the suite on 3.13, in the sandbox: `UV_PROJECT_ENVIRONMENT=.venv-py313 uv run --python 3.13 tools/test.py -n auto` (a venv under `/tmp` is hidden by the sandbox; a bare `pytest` fails at teardown when the PO's own xoxo session writes its history meanwhile).
- **Parallel tests.** Parametrize ids must not depend on the hash seed (no `repr` of a set: sort it), or xdist's workers collect different tests. A test that fails only under `-n` is fixed; if it cannot be, pin it with `@pytest.mark.xdist_group("name")` and write the reason next to it (the config would need `--dist loadgroup`).
- **Flaky tests.** A fix for a flaky row is checked by running that row (or its file) in a loop under load, for example `for i in $(seq 20); do uv run tools/test.py -n auto tests/…::row || break; done` with a full `tools/test.py -n auto` started beside it. Repeated full runs on a quiet machine are not an exit criterion: M19's sixteen found nothing, while M18's failure showed only under a load of 16–18 (PO, 2026-11-22). Otherwise one full run, plus the warnings summary check, is enough.
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's Xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.

## Next unit: T86, T87

Names that read their old value: T86, then T87. Two loose tasks, each one session, tried in a prototype on 2026-12-28, whose results the examples show. Decisions 215 and 216 have the options. The question at the end of T86 blocks nothing.

## [x] T86 In a subshell, a name has its outside value until it is assigned

- **Concern**: `( P=$P:/x; cmd )`, common shell, raises `UnboundLocalError`: a name that the body assigns is new from the body's start (Python's rule for functions). But a subshell stands for a copy of the shell, not for a function.
- **What the user gets** (decision 215): each name that a subshell's body binds starts with the value that it has around the subshell, if it has one. Nothing done to it reaches outside, as today.

  ```xoxo
  ( P=$P:/x; printenv P )                  # the inherited P, then :/x
  n = 1
  ( n = n + 1; echo $n ); echo $n          # 2, 1: Python too, `+=` too
  ( echo $P; P=2; echo $P )                # the inherited P, then 2
  ( [[ -n $P ]] && P=$P:2; echo $P )       # assigned or not, P has a value
  ( Z=${Z:-d}:1; echo $Z )                 # d:1 when Z is set nowhere
  ( del P; echo ${P:-gone} )               # gone
  @ print([$(f=$f.bak; echo $f) for f in "ab"])     # ['a.bak', 'b.bak']
  ```

  - The same in `$(…)`, `<(…)`, a stage and a job. Not in `{ … }`, `${ … }`, `![…]` and `$[…]`, which run in the scope around, nor for a name that the body declares `global` or `nonlocal`.
  - "Around" is what `$NAME` reads there: a local of a function, comprehension or subshell around, a caller's export, a global, the environment. Not a builtin.
  - The value is the object itself: `xs.append(…)` is still seen outside. An exported one is the subshell's copy, as today.
  - Set nowhere, `$Z` stays an `UnboundLocalError`, with a new hint: ``hint: `Z` has no value yet, in this subshell or around it; `${Z:-default}` reads a name that may have none``.
  - `local -x X` with no value, in a subshell, exports the value that `X` starts with. In a function nothing changes.
- **How**: `Ops.inherit`, which starts each such body and has the cells of its locals, fills them. By name for a global or a variable; for a local around, which the body's own name hides, the thunk passes a table of lambdas, as only the thunk sees the names of a comprehension:

  ```python
  def __xoxo_b0__(__xoxo_outer__):
      __xoxo__.inherit(__xoxo_outer__, f=lambda: f)
      f = …
  … __xoxo__.capture(lambda: __xoxo_b0__({'f': lambda: f})) for f in 'ab'
  ```

  With no local around, the lowering stays as it is today (`inherit(P=lambda: P)`).
- **Do**:
  - `compiler/bodies.py`, `_resolve`, first: for each "subshell" function, the names it binds (not `global`, `nonlocal` nor `subshells.is_private`) that are no global seen from its thunk (`scopes.binder(scopes.scope_of(thunk), name).kind != "module"`), or that a comprehension or lambda binds around it or around a generated function that holds it. If there are some, the table is the last argument of the thunk's call and `abi.OUTER` the last parameter. Its lambdas are marked `xoxo_local_value`, so that `_Reads` leaves them.
    - Then `analyse` again, before the parameters are computed: a table inside another body reads names, which may have to be that body's parameters. `print([$( ( P=$P.bak; echo $P ); Q=1; echo $P$Q ) for P in "ab"])` gives `['a.bak\na1', 'b.bak\nb1']`, whether `P` is in the environment or not.
  - `compiler/subshells.py`, `inherit_locals`: passes the parameter on when the function has it.
  - `runtime/ops.py`, `inherit(outer=None, /, **names)`: the outside value is `self.own(name, outer[name])` for a name in the table whose lambda has a closure, else `self._session.variables[name]`; `NameError` and `KeyError` mean none. Read it, put it in the cell, then `variables.inherit` as today.
  - `${NAME:-d}` of a local of a subshell's body: `_Locals.visit_Tuple` (`compiler/variables.py`) gives `('var_default', 'P', __xoxo__.maybe(lambda: P), 'd')`; `Ops.maybe` calls it, None on a `NameError`, which `var_default` takes as unset. Only there: elsewhere a local with no value stays an error, as the name may have a value outside that it would hide.
  - `interpreter/errors.py`: the hint. `compiler/abi.py`: `OUTER`, `MAYBE`. The docstrings of `subshells.py`, `bodies.py` and `variables.py` (runtime), where they say that an inherited name has no value at first.
- **Tests**:
  - `tests/cases/groups.xo` or `variables.xo`, run rows: the examples above; a parameter and a local of a function around; two nested subshells that each extend the name; `for x in []` leaves `x`; a job; a stage; after `$P = "in"` in the same body; after a `source` that sets `P`; an exported list changed in place, then assigned, unchanged outside; `xs.append(2); xs = xs + [3]`; `x` declared `global` in the function around; a class body around (its variables are not seen). Lowering rows: the comprehension above, and one with no local around.
  - To change: `groups.xo`, `( x = x + 1 )`, whose status is now 0; `test_errors.py`, `test_an_unbound_local_of_a_subshell_has_a_hint` (names set nowhere). In the prototype nothing else of the suite failed for this task.
- **Checks**: seeds 1–6; `-m perf` (`tests/interpreter/test_variables_perf.py`).
- **Docs**: `docs/language/reference.md`: "What Python binds in a body", first item (its `UnboundLocalError` example goes); "A subshell's variables", the item on a name that the body assigns; Variables, "A local read before it is assigned": in a function; "`export` and `local -x`", `local -x X`. `differences_from_bash_and_zsh.md`: the item ``x=1; (x=$x+1)`` goes. `docs/language/tour.md`, the subshells section: one example.
- **Done**: the rows pass.
- **Files**: `compiler/{bodies,subshells,variables,abi}.py`, `runtime/ops.py`, `interpreter/errors.py`, tests, docs.
- **Question for the PO**: this drops Python's "read before assignment" error in subshells, for bare names too, which design §8.3 had kept. Option: only the value of `NAME=word` and `NAME = v` reads the outside value, and `( echo $P; P=2 )` stays an error.

## [x] T87 `local -x X = v`: `v` can read the `X` around

After T86 (`Ops.maybe`, the read of the outside value).

- **Concern**: `local -x PATH="$PATH:/x"` raises `UnboundLocalError`: `PATH` is a local from the function's start.
- **What the user gets** (decision 216): in the value of `local -x X = v` and `local -x X=word`, `X` is the function's own `X` if it has a value, else what `$X` is outside the function: a caller's export, a global, the environment.

  ```xoxo
  def build():
      local -x PATH="$PATH:/opt/x/bin"      # or: local -x PATH = $PATH + ["/opt/x/bin"]
      $ make
  def f():
      for d in "12":
          local -x P="$P:$d"                # P:1, then P:1:2
      local -x Z="${Z:-none}"               # none when Z is set nowhere
  ```

  - `$(…)` in the value reads it too: `local -x P="$(echo $P | tr a-z A-Z)"`.
  - `local -x XPATH = $XPATH`, then `$XPATH.append(…)`: the caller's list does not change. A variable of the environment is copied; any other object is the same one, as in Python.
  - Unchanged: a read of `X` before the statement, `X=$X:1` without `local -x`, and `local -x X` with no value (commands have no `X` until it is assigned). When `X` is a local of a function around, the value still raises, as reading the global in its place would be wrong.
- **Do**:
  - `compiler/exports.py`, `visit_Assign`: before an assignment whose target is marked `xoxo_local`, add `__xoxo__.before('P', lambda: P)`, the lambda marked `xoxo_cell`. Not when the holder is a subshell's body (T86 does it), nor when `P` is a local around the holder (`binder(holder.parent, name).kind != "module"`).
  - `runtime/ops.py`, `before(name, local)`: when the cell is empty and `$NAME` has a value outside, puts it there: `variables.copied(…)` of it if `Variables.inherited(name)`.
  - A `${P:-d}` in that value is lowered as T86 does for a body's local: mark the tuple in `visit_Assign`, read the mark in `_Locals.visit_Tuple`.
  - `compiler/abi.py`: `BEFORE`.
- **Tests**:
  - `tests/cases/variables.xo`, run rows: `PATH` (its last entry) and an ordinary name, as a word and as Python; the loop; `${Z:-none}`; `$(…)` in the value, one with a `for` too; a function that extends `P` and calls another that does, then `printenv P` after both; the list; a name set nowhere (`UnboundLocalError`); a local of a function around (the same).
  - `tests/compiler/test_variables.py`, `test_export`: the rows `local -x x = 1` and `local -x x y=2` get the new line; a row in a subshell has none.
- **Docs**: `docs/language/reference.md`, "`export` and `local -x`": one item and the first example. `docs/language/tour.md`, where `local -x` is: the `PATH` example. `differences_from_bash_and_zsh.md`, "in a function, `$y` before `local y=…`": still true; add that the value of `local -x y=…` reads the outer one.
- **Done**: the PO's example works; the rows pass; the suite on 3.13 too (Conventions, Python versions), for T84 to T87.
- **Files**: `compiler/{exports,variables,abi}.py`, `runtime/ops.py`, tests, docs.

## Review fixes: T86, T87

- [ ] R1 `${x:-d}` of a body's local that a subshell inside writes crashes the compiler
  - **What**: `( x=1; ( $x = 2; echo ${x:-d} ) )` ends in an `AssertionError` traceback of `ast.py`; so do `del $x` and `export x` in place of `$x = 2`.
  - **Where**: `compiler/subshells.py`, `_Reads.visit_Tuple`. `_read` gives an `IfExp` for a shared local, but the bare `Ops.own_part(…)` call for a written one: `_let_be_unset` takes `found.body` or `found`.
  - **Done**: run rows in `tests/cases/groups.xo` for the three forms (`2`, `d`, `1`), and for `( ( echo ${nowhere:-d}; $nowhere = 2 ); nowhere=1 )` (`d`).
- [ ] R2 The value of `local -x X = v` reads the outer `X` also when `X` is already exported and has no value (decision 216)
  - **What**: after `local -x P="a"; del P`, or after `local -x P`, `local -x P="$P:b"` raises `UnboundLocalError`: `Ops.before` reads `$P` through the layers, which hold the function's own empty cell.
  - **Where**: `runtime/ops.py`, `before`: read `self.env[name]` and `inherited(name)` while the cell is out of the call's layer, and put it back whatever happens. For that a context manager in `runtime/variables.py`, `without(name, cell)`: nothing to do unless `_target()` holds this very cell. The assignment to the cell stays after it.
  - **Done**: run rows in `tests/cases/variables.xo`, with `$P = "out"`: both forms (`out:b`); `local -x P` in a function called by one that exports `P` (`caller:b`); after `del P`, `local -x P="${P:-d}:$(echo $P)"` (`out:out`); then `del P` alone, `printenv P` finds nothing; with a name set nowhere, `UnboundLocalError` still.

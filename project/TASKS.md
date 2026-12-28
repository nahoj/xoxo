# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74 and T75 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75). So are T76.1 to T76.3 (arrow lambdas): `git show 5308616:project/TASKS.md`.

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

## M76: Arrow lambdas, and no more `it`

From the PO's note: Coconut's ways to write a lambda, at least `x => x + 1` and `(=> _ + 1)`; no `x -> x` (deprecated in Coconut); `it` on the function side of a value pipe goes, replaced by these lambdas. Reference: `../coconut/DOCS.md`, "Lambdas" and "Implicit Lambdas". Five tasks, in order, one session each. No other task depends on them.

```xoxo
f = x => x + 1                                # lambda x: x + 1
add = (x, y=1, *rest) => x + y                # any parameter list, in parentheses
config.prompt = () => f"{Path.cwd().name} $ "
@ sorted(files, key=p => p.stat().st_size)
@ map(=> _ + 1, xs) |> list                   # lambda _=None: _ + 1
ls |> x => x.upper() |$ wc -l                 # was: ls |> it.upper() |$ wc -l
ls |> => _.upper() |> print
curl -s $API |> json.loads |> d => d["items"][:3]
if $ whoami |> u => u == "root": print("careful")
```

**Design**

- **An arrow lambda is Python's `lambda`**, with its precedence, scopes and errors: `x => y => x + y` nests to the right, `1 + x => x` is refused as `1 + lambda x: x` is, `f = x => x |> g` is `lambda x: g(x)`. It exists in Python text only: in a command `=>` stays text, so `x => 1` typed as a statement runs `x` (`@ x => 1` is the lambda).
- **Parameters**: one name, or a parenthesized list with all that `lambda` accepts, `()` included. No annotations (Coconut has them in statement lambdas only).
- **Implicit**: with no parameters before it, `=> E` is `lambda _=None: E`, as in Coconut: called with one argument or none. Parentheses are not required where a `lambda` needs none. `_` inside is always its own argument, never the prompt's last value; `() => _` reads the outer `_`.
- **A stage of a value pipe can be an arrow lambda without parentheses**, as in Coconut, after `|>` and `<|`. Where does it end?
  - (a) as in Coconut, it takes all that follows, pipes included: `a |> x => b |> c` is `a |> (x => b |> c)`. The same result when `b` is a plain call, but `5 |> x => x > 3 |> print` is `x > (3 |> print)`: Coconut prints 3, then raises a `TypeError` (tried). A `|$ cmd` after it would run inside the lambda, so the statement would no longer end in a command (display, `$?`, checks).
  - (b) **chosen**: it ends at the next value pipe of its level, so a chain reads left to right: `5 |> x => x > 3 |> print` prints True. Comparisons, `and`, `if … else` are in the lambda, so `|> x => x if x else []` needs no parentheses. The cost: the stage lambda's `x` is not visible in the stages after it, and Coconut code that relies on that must add parentheses.
  - Only a lambda that is itself a stage ends there: in `f = x => x |> g` and `a |> (x => x |> g)` the pipe is in the lambda.
  - A lambda nested in a stage lambda, outside brackets, ends where it does: `a |> x => y => x |> g` pipes into `g` after both.
- **`it` goes, with every reference to it in the code, the tests and the docs** (PO), and no hint for it (Conventions, No compatibility). The function side is a callable, or starts with `.name` (kept: it is Coconut's too, and the shortest form). `f(it, 1)` becomes `x => f(x, 1)`.
- **Not taken**: `->`, Coconut's statement lambdas (`def (x) => …`), `⇒`, a bare `lambda x: …` as a stage (parentheses, as today).

**Question for the PO** (blocks nothing; (b) is built): does a stage lambda end at the next value pipe (b), or take the rest of the chain as in Coconut (a)? Going from (b) to (a) changes one rule of `syntax/arrows.py`, plus the display and checks of a chain that ends in `|$`.

**How it is built.** One module, `syntax/arrows.py`, reads the tokens and says for each `=>` where its parameters start and its body ends. The parser, the names of the buffer and completion all use it: none finds the bounds itself. The parser turns them into pieces, `compiler/prewrite.py` writes these as `lambda`, and `ast.parse` does the rest. No new AST node, nothing at run time.

### [x] T76.4 Remove `it`

- **Concern**: `compiler/vpipes.py`, `compiler/checks.py`, `completion/`. After this task nothing in the code, the tests or the docs refers to the placeholder.
- **Do**:
  - `_apply`: a `.name` stage as today; anything else is called with the value. Remove `free_it` and the call of `check_function_side`: no stage is turned into a lambda any more, so `await`, `yield` and `:=` in one mean what Python says. `check_function_side` stays for the bodies of forms.
  - `abi.IT` keeps its use (the value before `.name`), but its name and its value (`__xoxo_it__`) no longer say `it`.
  - Completion: remove the readings of `it` (`_name_chain`, `shadow_of`, `_bound_names`, `drop`). For `|> .a.` the shadow writes `__xoxo_v1__.a.`, with no line `it = …`.
  - No hint, and no special case for the name `it` anywhere: it is a name like any other.
- **Tests**: the rows with `it` in `test_vpipes.py`, `test_checks.py`, `test_parser.py`, `test_positions.py`, `test_shadow.py`, `contexts.py`, `test_jedi.py`, `test_jedi_perf.py`, `test_scripts.py`, `test_prewrite.py`, `test_abi.py`, `programs.py`, `chains.xo` become arrow lambdas, or go when T76.2 or T76.3 has the same. New: `x |> f(await g())` in an `async def`; `x |> f(y := 2)` binds `y`. No row about `it`.
- **Docs**: `reference.md`: "The function side" (a callable, or `.name`, with the examples as lambdas; a comparison after a stage is outside it, unless the stage is an arrow lambda), "Operators that chain stages" in the introduction, `if $ whoami |> it == "root":`, the `|$ wc -l` example; `glossary.md` ("Function side"; the entry `it` goes); `architecture.md` (the pipeline drawing); `differences_from_xonsh.toml` (two rows), then `tools/gen_docs.py`. Comments and docstrings too. Decision 26: only bodies are left in it, and its title loses "a function side". Decision 147 becomes

      ## 147. The function side of a value pipe has no placeholder

      It is a callable, or starts with `.name`. A lambda names the value: `x => f(x, 1)`, `=> f(_, 1)`. By: the PO (2026-12).

      Options: a name that stands for the value and turns the whole stage into a lambda: one more rule to learn next to arrow lambdas.
- **Done**: the suite, seeds 1–6, `-m perf`; `rg -n '`+it\b|\|> *it\b|\bit(\.\w|\[)|"it"|\bit = |\bIT\b|free_it|_it__|lambda it' src tests docs project/decisions.md project/skills README.md` finds nothing about the placeholder.
- **Files**: those above, `compiler/abi.py`, `compiler/prewrite.py`, tests, docs, `decisions.md`.

### [x] T76.5 Arrow lambdas: the tour, by hand, close

- **Do**:
  - `docs/language/tour.md`, value pipes: one or two examples with a stage lambda and one with `key=x => …`, in what a user would type. `docs/interactive.md`, `docs/config.md` and `src/xoxo/data/rc.xo` keep `lambda` where it stands, except one function setting in `config.md` shown as `() => …`, to say that it works.
  - By hand (`xoxo-hands-on`), as a user would type them, spacing varied: the design's examples; a block pasted with a lambda over two lines; `aliases['up'] = args => print(*args)`; colours of `=>` and of the parameters while typing. What is wrong and small is fixed here with a row; the rest is a line in STATUS.md.
  - The suite on 3.14 and 3.13 (Conventions), `-m perf`, seeds 1–6.
- **Files**: docs, tests for what is found.

To plan:

- the xoxo README intro + examples should be rewritten. First an intro for people who don't know xonsh "xoxo is an experimental shell ... It is a rework of Xonsh ...", then an "If you know Xonsh" intro. The first examples in the readme should be replaced with a new tape gif. To the extent possible, it and further text examples should show a realistic shell scenario rather than forced examples like "a" |> print.
  - the "if you know Xonsh" part can take inspi from https://github.com/xonsh/xonsh/discussions/6702 but shorter, and should briefly mention P NAME == U $NAME, inheritance of caller dyn env, and subshell isolation (experimental).

- there should be in the docs/ an intro to xoxo coming from Xonsh, either as a separate doc of as a static (md-defined) intro to the differences md and html docs.
  - should have a "survival kit" like:
    source-xonsh file.xsh  # An alias to Xonsh's native `source` command
    source file.xsh        # Detects file type
    @.imp.xonsh.built_ins.XSH.builtins.evalx("Xonsh expression")
    from xonsh.built_ins import XSH
    XSH.builtins.execx("Xonsh code")

- :

@@ TZ = ZoneInfo("Europe/Paris")
xoxo: prompt: ExpansionError: $TZ: a ZoneInfo has no text form; a command cannot receive it
hint: `del $TZ`, or another name for the value
xoxo: right prompt: ExpansionError: $TZ: a ZoneInfo has no text form; a command cannot receive it
hint: `del $TZ`, or another name for the value
xoxo$$ echo hi
File "<xoxo-9>", line 1
echo hi
^^^^^^^
xoxo: $TZ: a ZoneInfo has no text form; a command cannot receive it
hint: `del $TZ`, or another name for the value

→ could check on assign that the value detypes to an str?

- **`__file__` in a script**: `d = __file__ |> os.path.dirname` in `xoxo s.xo` is a `NameError`; Python and xonsh scripts have it (seen with xoxo 0.1.0, 2026-12-27; not looked into).

- (from plumbum) accepted exit codes: a command where 1 is an answer (`grep`, `diff`) should still raise on 2 (Plumbum: `retcode=(0, 1)`). Today: capture a `Result` and test `.returncode`. `Result.check_returncode` (`runtime/types.py`) could take the codes, for a start.

- agent-proposed polish candidates

- Background functions and subshells: f & and ( … ) & are jobs without a pid, and fg and bg refuse them.
  - fg, bg and disown, as xoxo builtins, should have some way to work on threaded subshells if doable

- `local -x PATH="$PATH:/x"` and `( P=$P:/x; cmd )` raise, with a hint: the name is new from the start of the function or subshell (design §8.3). `export PATH=…` and `$P = …` work.
  - find a sensible design in which it works

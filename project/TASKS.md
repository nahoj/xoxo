# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74 and T75 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75).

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
  - A lambda nested in a stage lambda, outside brackets, ends where it does: `a |> x => y => x |> g` pipes into `g` after both (built in T76.1; for the reference in T76.2).
- **`it` goes, with every reference to it in the code, the tests and the docs** (PO), and no hint for it (Conventions, No compatibility). The function side is a callable, or starts with `.name` (kept: it is Coconut's too, and the shortest form). `f(it, 1)` becomes `x => f(x, 1)`.
- **Not taken**: `->`, Coconut's statement lambdas (`def (x) => …`), `⇒`, a bare `lambda x: …` as a stage (parentheses, as today).

**Question for the PO** (blocks nothing; (b) is built): does a stage lambda end at the next value pipe (b), or take the rest of the chain as in Coconut (a)? Going from (b) to (a) changes one rule of `syntax/arrows.py`, plus the display and checks of a chain that ends in `|$`.

**How it is built.** One module, `syntax/arrows.py`, reads the tokens and says for each `=>` where its parameters start and its body ends. The parser, the names of the buffer and completion all use it: none finds the bounds itself. The parser turns them into pieces, `compiler/prewrite.py` writes these as `lambda`, and `ast.parse` does the rest. No new AST node, nothing at run time.

### [x] T76.1 The `=>` token and the bounds of an arrow lambda

- **Concern**: `syntax/`. `=>` is an `ERROR` token "arrow lambdas: not implemented yet" (`scan_pforms.arrow`).
- **Do**, scanner:
  - `Tok.ARROW`, emitted by `scan_pforms.arrow` in mode P, with `state.touch(frame, Tok.ARROW)`. Before the `=` of `_OPERATOR`, as now, so that it never sets `assign_seen`. Add it to `_OPERAND_FOLLOWS` (`x => @.env`).
  - A line that ends in `=>` outside brackets does not continue (`lambda x:` does not either).
  - `$ ` in the body is refused where it is in a `lambda`'s (`x => $ ls`), also after `not`, `and`, etc. in a header (`if xs |> x => not $ ls:`): a flag on `PRegionFrame` set by an arrow, read by `_open_form_legal`. The message and hint are today's.
  - `_FORM` (`scan_p.py`) also matches `=>`, so that an f-string field that holds one is scanned. It is searched in the expression only, which must stay so: `f"{3:=>10}"` and `f"{$HOME:=>40}"` are format specs (fill `=`, align `>`).
- **Do**, `syntax/arrows.py`: `arrows(text, tokens) -> list[Arrow]`, in source order; empty at once when there is no `ARROW`. Pure, never raises, usable on an unfinished text. An `Arrow` has the index of its `=>`, the tokens of its parameters (none: implicit), the pipe it is a stage of (`|>` or `<|`), the index where its body ends (when it is a stage, or its parameters hold a newline: T76.2 wraps these), and its `Diagnostic` if it is wrong.
  - Parameters: the token before `=>` is a name that is no keyword, or a `)` whose `(` is a `PY_OPEN`; and the token before *that* leaves room for an operand. Otherwise, if the token before `=>` itself leaves room for an operand, it is implicit. `scan_pforms._operand_starts` has this rule for a frame: share one function of the token kind and text, with `ARROW` in it.
  - A stage: the first token before the parameters (before `=>` when implicit) that is not `CONT` or `COMMENT` is a `VPIPE` or `LPIPE`.
  - The end of the body: before the first token, at the depth of the `=>`, that is a value pipe (for a stage only: any other lambda takes the pipes); a closer; `,`; `=`; a `:` that is not a `lambda`'s; `for`, `async`, `as`, `from`; an `else` with no `if` of the body; or any token that is not Python text or a form in it (`NEWLINE`, `SEMI`, `AND_AND`, `HEADER_COLON`, `STMT_…`, etc.). Then back over `CONT` and `COMMENT`.
  - An f-string field has no bracket token: a `PY_STR` that ends in `{` and not in its quote opens a level, one that does not start a literal (it starts with `}`, `!`, `:` or `=`) closes one. So the body ends before the `}` in `f"{xs |> x => x[0]}"`, and goes on after the string in `x => f"{$A}b" + x`.
  - Diagnostics, at the `=>`:
    - no parameters it can read (`f(x) => 1`, `a.x => 1`, `1 => 1`, `None => 1`): "`=>` needs a name or a parenthesized list of parameters before it", hint "`x => …`, `(x, y) => …`, or `=> …`, whose argument is `_`";
    - a `:` at the depth of the parameters that is not a `lambda`'s: "a lambda's parameters have no annotations";
    - no body (`f = x =>`, `a |> x => |> f`): "`=>` needs an expression after it".
- **Do**, readers of tokens: the parser says "arrow lambdas: not implemented yet" for `ARROW` until T76.2 (`_NOT_IMPLEMENTED`); `highlight.py`: class `p.operator`, and `match => 1` is a name (`_NOT_AFTER_SOFT`); `bound_names.py`: the parameters are bound, and `_` for an implicit one.
- **Tests**: `test_scanner_modes.py` (the two `ERROR[=>]` rows change; `x=>1` in a call, `==`, `>=`, the two format specs, `x => @.env`); `tests/syntax/test_arrows.py`, a table (source → parameters, stage, body, or message) with one row per rule and per ender above, nested lambdas, a chain of three stage lambdas, a comment after the body, unfinished texts; highlight, bound names; `test_status.py`: `f = x =>`, `f = (x =>` and `ls |> x =>` have the verdicts of the same texts with `lambda x:`.
- **Done**: the suite, seeds 1–6 (Conventions), `-m perf` (the scanner is a budgeted path).
- **Files**: `syntax/{tokens,scan_pforms,scan_p,arrows,highlight,bound_names,parser}.py`, tests.

### [x] T76.2 Arrow lambdas compile

- **Concern**: `syntax/parser.py`, `syntax/nodes.py`, `compiler/prewrite.py`.
- **Do**: the parser computes `arrows` once, as `_guard_indices`, and raises an arrow's diagnostic when it reaches it. New pieces, named after what they are, handled wherever pieces are matched (`sexpr.py`, `prewrite.py`, `nodes.PRegion`; look for `Guard`):

  | Source | Rewritten |
  |---|---|
  | before `x` in `x =>` | `lambda ` (zero width) |
  | the `(` of `(x, y) =>` | `lambda ` |
  | its `)` to `=>`, or `=>` alone | `: ` |
  | an implicit `=>` | `lambda _=None: ` |

  - Always `: ` with the blank: `x =>= 3` must not become `:=`.
  - A lambda that is a stage is wrapped: `(` before `lambda`, `)` at the end of its body. So is one whose parameters hold a newline (without the user's parentheses the line would end); the `)` then goes where its body ends. Any other is not wrapped, so that Python's precedence decides.
  - The `(` of the parameters is never a `Guard`, even with a value pipe in a default (`(x=a |> f) => x`).
  - `vpipes.py` needs no change for it: a wrapped lambda is an operand of the spine. Update its docstring and `prewrite`'s.
  - `f"{(x => x)(1)=}"`: Python would copy the rewritten text into the value. Error "`=>` in a `{…=}` field: not implemented yet" (the same leak of `|>` is in the backlog).
- **Tests**:
  - `tests/syntax/test_parser.py`, `tests/compiler/test_prewrite.py`: one row per piece. `test_vpipes.py`, `CHAINS`:
    - `@ y = a |> x => x + 1 |> f` → `y = f((lambda x: x + 1)(a))`
    - `@ y = a |> x => x > 3 |> f` → `y = f((lambda x: x > 3)(a))`
    - `@ y = a |> => _ + 1` → `y = (lambda _=None: _ + 1)(a)`
    - `@ f = x => x |> g` → `f = lambda x: g(x)`
    - `@ y = a |> (x => x |> g) |> h` → `y = h((lambda x: g(x))(a))`
    - `@ y = a |> x => y => x + y` → `y = (lambda x: lambda y: x + y)(a)`
    - `@ y = a |> x => x | 1 |> g` → `y = g((lambda x: x | 1)(a))`
    - `@ y = f <| x => x` → `y = f(lambda x: x)`
    - `ls |> x => x.upper() |$ wc -l`: as today's row of `it.upper()`, with the lambda; its statement rules too (nothing displayed).
  - `tests/cases/chains.xo`, replacing "arrow lambdas are not built": the design's examples that need no network; each kind of parameter; `(=> _)()` is None; `() => _`; in a call's arguments (`key=x => -x`), a comprehension, a dict value, a slice, a ternary (`3 if xs |> x => x else 4`), `@(…)`, `$(…)`, an f-string field, a header, `make && @ …`; parameters over two lines; a lambda that reads `$x` of its parameter (`echo hi |> x => $(echo $x)`); in a subshell's body, reading its local; in a string alias; each error.
  - `test_positions.py`: a `NameError` in a stage lambda's body and in a default has its carets on the user's text, after a non-ASCII character too. A Python syntax error in the body (`a |> x => 1 +`) points into the source and names no sentinel.
  - Language server: `test_diagnostics.py`, `test_python.py`, `test_symbols.py`: a file with `f = x => x` has no diagnostic, `f` is in the outline, and hover on a name inside a lambda works as in the `lambda`.
  - `tests/programs.py`: `f = x => x`, `a |> x => g(x)`, `xs |> => _` in `FORMS`.
- **Docs**: `reference.md`, "Arrow lambdas" rewritten from the design (parameters, implicit, where one ends as a stage, in a command `=>` is text), its place in "Precedence", and `=>` out of "Not included"; `differences_from_xonsh.toml`, the row "Arrow lambdas" (status `mvp`), then `tools/gen_docs.py`. Decisions: 39 becomes

      ## 39. An arrow lambda that is a stage ends at the next value pipe

      `a |> x => b |> c` is `(a |> (x => b)) |> c`. Anywhere else an arrow lambda has `lambda`'s precedence.

      Options: Coconut's, where it takes the rest of the chain: `5 |> x => x > 3 |> print` compares 5 with what `print` returns, and a `|$ cmd` runs inside the lambda. The stage lambda's name is then visible in the later stages.

  and in 148 "implicit lambdas" leaves the list "left for later"; "Not planned" gets `->` and statement lambdas.
- **Done**: the suite, seeds 1–6.
- **Files**: the three above, `sexpr.py`, tests, docs, `decisions.md`.

### [x] T76.3 Completion knows the parameter of a stage lambda

- **Concern**: `completion/analyze_p.py`, `completion/shadow.py`. After `ls |> x => x.sp` Tab should offer `str`'s methods, as `ls |> it.sp` does today. `it` itself still works until T76.4.
- **Do**:
  - `arrows` on the tokens before the cursor gives the lambdas whose body holds it. When the name before the `.` is the first parameter of such a lambda, and that lambda is a stage of a `|>` (without parentheses, or alone in them: `ls |> (x => x.sp`), its value is the pipe's. For an implicit one the name is `_`. The innermost lambda that binds the name decides; other parameters, and lambdas that are no stage, are completed as a `lambda`'s today.
  - `_name_chain`: the static answer with no jedi, as for `it` (`Typed(str)` after a Unix pipeline, `Attr` after a plain name).
  - `shadow.py`: the line `x = __xoxo_v{k}__` before the primary, `x` not free. `_Render.range` writes an arrow lambda as `lambda` (parentheses around a stage), with its parameters bound. A stage lambda before the cursor is a function applied to the value: `(lambda x: x.split())(__xoxo_v0__)`.
  - `_chain`, `_enclosing_pipe`: walking left, a stage lambda is crossed whole: `ls |> x => x > 3 |> .` must not stop at the `>`. The `=>` of any other lambda is a boundary (`f = x => x |> .` starts at `x`).
  - Names: after `=>`, as after any operator.
- **Tests**: `contexts.py`: rows 58 and 59 leave `LATER` (58 is `Attr(("x",))`, as `lambda x, y: x.` is today; check it first); one row per point above. `test_shadow.py`: a stage lambda at the cursor, implicit, in parentheses, after one or two stages, with a header before (`for p in ps: p |> x => x.a`), and before the cursor. `test_jedi.py`: `ls |> .splitlines() |> x => x[0].st`, `$(ls) |> x => x.split() |> .`
- **Done**: the suite, seeds 1–6, `-m perf`; by hand in the REPL (`xoxo-hands-on`): `ls |> x => x.sp`, Tab, and `ls |> => _.sp`, Tab.
- **Files**: the two above, tests.

### [ ] T76.4 Remove `it`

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

### [ ] T76.5 Arrow lambdas: the tour, by hand, close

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

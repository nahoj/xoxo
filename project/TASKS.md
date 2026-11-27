# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

- [x] T24.10 More examples in the user docs (done; the PO's reading is pending)
- [x] T27.1 Indent after an opener at the end of a line (decision 155)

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


### T24.10 More examples in the user docs

- **Concern**: the PO: the docs could use more examples. Rules in `docs/*.md` often have none, or one.
- **Do**: per page, an example for >=1/2 of rules that have none, typed as at the prompt, with what it prints when that helps. Prefer examples from real use (the PO's `examples/rc.xo`, the e2e rows). Keep pages readable: an example replaces a sentence where it can.


### T27.1 Indent after an opener at the end of a line

The PO's outline (2026-11-27): "after an openings such as $( @( etc followed by enter, the next line(s) should be indented", with the example `echo @(` ⏎ `    2+2` ⏎ `)`. The design is decision 155: read it first. One session, one commit (`T27: Indent after an opener at the end of a line`).

- **Concern**: Enter at the end of `echo @(` starts the next line with the line's own indentation (none), as xonsh does; after a header colon it indents four (decision 103). Probed today: `continuation_indent("echo @(")`, `("x = $(")`, `("print(")` all give `""`; `"if 1:\n    x = $("` gives four spaces. A `)` typed on the indented line stays where it is typed.
- **Do**:
  - `syntax/status.py`, `continuation_indent`: after the header-colon branch (unchanged, it stays first), when the last significant token (the function's `tokens`: `COMMENT`, `NEWLINE`, `INDENT` left out; `CONT` counts, so `echo @(` then a newline, or a backslash after the opener, does not match) is the opener of the innermost open frame (`result.stack[-1]`: `token.kind is frame.opener and token.start == frame.start`) and that opener is one of `PAREN_OPENERS | {Tok.PY_OPEN}` (name the set in the module, with a comment: the U forms of `tokens.PAREN_OPENERS` and a P bracket), return the last line's indentation plus `INDENT_STEP`. Otherwise the last line's indentation, as today. Update the docstring (one sentence: after a line that ends with an opener, that line's indentation plus four).
  - `syntax/status.py`: `closer_indent(text: str, closer: str) -> str | None`: `text` is the input up to the cursor, its last line blanks only. When the innermost open frame of `scan(text)` is closed by `closer`, the leading blanks of the line that holds `frame.start`; else None. The closer of a frame: a `PBracketFrame`'s `closer`; `)` for `SUBST_OPEN`, `JOB_OPEN`, `GROUP_OPEN`, `PSUBST_OPEN`; `]` for `RESULT_OPEN`; `}` for `BRACE_OPEN` and `CSUBST_OPEN`; any other frame (a quote, `U_GLOB`, the statement's own list, an f-string field) None. Export it from `syntax/__init__.py` beside `continuation_indent`.
  - `repl/keys.py`: `handle_closer(buffer, char)`, bound to `)`, `]` and `}` with the `insert_mode` filter (as Shift+Enter) and not while `question.pending` (that binding is eager, check it still wins): when the cursor's whole line holds only blanks, split the margin as `handle_enter` does (`split_margin` of `text[:cursor]`), call `closer_indent` on the body, and on a result replace the line's blanks with the line of the opener's own blanks from the raw text (same line index: `split_margin` keeps lines; the margin is then included); then insert `char`. Otherwise insert `char` only. The docstring cites decision 155. `handle_enter` itself is unchanged.
  - Rows, `tests/syntax/test_status.py`, `INDENTS` (text, indent): `echo @(`, `echo $(`, `x = $(`, `x = @$(`, `![`, `x = !(`, `{`, `echo ${ `, `(`, `print(`, `x = [`, `x = {`, `echo $(  # c`, `echo "a $(`, `x = $(ls) + $(` → four spaces; `echo @(f(` → four (one step); `echo $(\n    ls @(` → eight; `if 1:\n    x = $(` → eight; `if 1:\n\tx = $(` → `"\t    "`; `for x in $(` → four; `for x in $(\n    echo a b\n):` → four (the header rule). Unchanged (the last line's indentation): `echo $(\n    ls` → four; `echo @(\n    ` → four; `echo @(\n` → `""`; `x = (1,` → `""`; `x = $(echo \\` → `""`; `echo $(ls |` → `""`; `[ -f x` → `""`; `echo 'a` → `""`.
  - Rows, a table `CLOSER_INDENTS` (text, closer, result) for `closer_indent`: `echo @(\n    ` `)` → `""`; `echo @(\n    ` `]` → None; `if 1:\n    x = $(\n        ` `)` → four spaces; `![\n    ` `]` → `""`; `{\n    ` `}` → `""`; `echo ${\n    ` `}` → `""`; `x = [\n    1,\n    ` `]` → `""`; `echo $(\n    ls @(\n        ` `)` → four; `if x:\n    ` `)` → None; `echo "\n    ` `)` → None (a quote).
  - Rows, `tests/repl/test_keys.py`: `AT_THE_END` gains `("echo @(", False, "echo @(\n    ")`, `("  echo @(", False, "  echo @(\n      ")` (the margin), `("x = [", False, "x = [\n    ")`. A table for `handle_closer` (text, cursor or None for the end, char, text after): `echo @(\n    ` `)` → `echo @(\n)`; `  echo @(\n      ` `)` → `  echo @(\n  )`; `echo @(\n    1 ` `)` → `echo @(\n    1 )` (text before the cursor); `echo @(\n    ls` with the cursor after the four blanks, `)` → `echo @(\n    )ls` (text after it); `echo @(\n    ` `]` → `echo @(\n    ]`; `if x:\n    ` `)` → `if x:\n    )`; the cursor at the end after each. A row that the three keys are bound (as `test_enter_and_alt_enter_are_bound`).
  - By hand, once (xoxo-hands-on, agent-tui, temp HOME): `echo @(` ⏎ `2+2` ⏎ `)` ⏎ prints `4`, the screen shows the PO's example; `x = $(` ⏎ `echo a |` ⏎ `tr a b` ⏎ `)` ⏎ then `print(x)` prints `b`.
  - Docs: `docs/interactive.md`, Enter and several lines: one sentence (after a line that ends with an opener, the next line is indented four more; a closer typed on a line of blanks goes back to its opener's line; xonsh keeps the line's indentation there) and the example of decision 155 beside the one there. `docs/keys.md`: the Enter row keeps its length (replace "As xonsh." with a link to that section); a row for `)` `]` `}` under 150 characters. `docs/differences_from_xonsh.toml`, domain `shell`, after "completion display…": a row `topic = "Enter inside an open bracket or form"`, `xonsh = "the next line keeps the line's indentation (`$INDENT` only after a colon); a closer stays where it is typed"`, xoxo the rule in a line, `reasons = ["intent"]`, `decisions = [155]`, `status = "mvp"`; then `uv run python tools/gen_docs.py`. `docs/language_reference.md` is about the language, not the keys: unchanged. Decision 155: correct it where the build differs.
- **Done**: the rows pass; the hand run as stated; `tests/test_docs.py` passes; ruff, mypy, the suite. No `-m perf` (neither the scanner nor completion changes; `closer_indent` scans only on a closer typed on a line of blanks).
- **Files**: `src/xoxo/syntax/{status,__init__}.py`, `src/xoxo/repl/keys.py`, `tests/syntax/test_status.py`, `tests/repl/test_keys.py`, `docs/{interactive,keys}.md`, `docs/differences_from_xonsh.toml` and its generated files, `project/architecture/decisions.md` (155, only if the build differs).


### T27.2

typing in the repl, when reaching the right side of the screen, it should wrap to the left side of the screen, not to after the prompt

Currently:

```
my > super > duper > prompt $ echo aaaaaaaaaaaaaaaa bbbb |
                              cccc dddd # but wanted:
cccc dddd
```

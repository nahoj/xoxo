# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done. Wishes not yet planned: `backlog/nahoj.md` (the PO's), `backlog/agent-proposed.md` and `backlog_xonsh` (changes to Xonsh). Why things are as they are: `decisions.md`. Lessons learned: `project/skills/`.

Citations: `../docs/technical/architecture.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `../docs/language/reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

M73, T74, T75 and M76 are done and reviewed; their tasks: `git show 9693d33:project/TASKS.md` (M73), `git show 1a4bca9:project/TASKS.md` (T74, T75), `git show 5308616:project/TASKS.md` (T76.1 to T76.3), `git show d69bbb3:project/TASKS.md` (M76's design, T76.4, T76.5).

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

## M77: User documentation: Python API, README, coming from Xonsh

The PO's words:

- "I'd like a generated Python API doc for things exposed to the user, such as the Job and Result classes. Maybe some things would be irrelevant. If you see a large nb of things that could be documented so, do a subset first."
- "the xoxo README intro + examples should be rewritten. First an intro for people who don't know xonsh "xoxo is an experimental shell ... It is a rework of Xonsh ...", then an "If you know Xonsh" intro. The first examples in the readme should be replaced with a new tape gif. To the extent possible, it and further text examples should show a realistic shell scenario rather than forced examples like "a" |> print."
  - "the "if you know Xonsh" part can take inspi from https://github.com/xonsh/xonsh/discussions/6702 but shorter, and should briefly mention P NAME == U $NAME, inheritance of caller dyn env, and subshell isolation (experimental)." (The discussion's text: `project/com/2026-12-14_announcement-xonsh.md`.)
- "there should be in the docs/ an intro to xoxo coming from Xonsh, either as a separate doc of as a static (md-defined) intro to the differences md and html docs. should have a "survival kit" like: […]" (the kit is in T77.3).

Design:

- **API page**: `docs/python_api.g.md`, written by a new `tools/gen_api.py` from the docstrings, committed, and checked by a test, as the differences page is. Set aside: pdoc or Sphinx (a second site and theme next to `build_site.py`, a dependency, and pages that GitHub does not show). The script reads the source with `ast`, without importing xoxo: only the source has the docstrings of attributes.
- **Subset**: `Result`, `Job`, `CommandError` (what `from xoxo import …` gives), then `@.`. Not `config` (its home is `docs/config.md`), nor Xonsh's names (`docs/python_builtins.md`).
- The page says what each member gives. The rules (when a failure raises, capture flags) stay in the reference, and the page links to them.
- **Coming from Xonsh**: a page of its own, `docs/language/coming_from_xonsh.md`, that the two differences pages link to. Set aside: an intro inside them, which needs a Markdown renderer in `gen_docs.py` for the HTML one.
- **README**: the gif, then short text examples that do something else than the gif. Both use the same small project (a git repository, `photos/`, `logs/access.jsonl`).

Every example is run before it is written, and its output is pasted, not imagined. Temp home and `LC_ALL=C.UTF-8`: `project/skills/xoxo-hands-on`.

### [ ] T77.1 A generated Python API page: `Result`, `Job`, `CommandError`

- **Concern**: a user who has a `Result` or a `Job` finds its members only in the prose of the tour and the reference.
- **Do**, docstrings (`src/xoxo/runtime/types.py`; no change of behaviour). They become text for users, and `help(Result)` shows them too:
  - Every public member of the three classes has one. The comments after `returncode`, `pipestatus`, `cmd` and `argv` in `Result` become strings under the attribute, as in `config.py`. `Job` gets class-level annotations `cmd: str` and `pid: int | None` with theirs (what its class docstring says of `pid` moves there), and `done` gets one. `CommandError` gets `result: Result` with one.
  - Out of the docstrings of these classes: decision numbers and "language reference, …" (a comment beside, if a reader of the code needs it), and the sentence on `Result`'s constructor (to a comment on `__init__`: users do not build one).
  - A short example, in a fence ` ```xoxo `, in the docstrings of `Result`, `Job`, `Job.lines` and `CommandError`. For `Job`:

        tests = !(make test)
        make lint
        if not tests.wait(): print("tests failed")

- **Do**, `tools/gen_api.py` (standard library only, `ast`, the command line of `gen_docs.py`: no argument writes, `--check` exits 1 when stale):
  - A table at the top: for each entry, its heading, the source file, the class, and a line to say how a user gets one (`Result`: "What `![…]`, `$ cmd` as a value, `j.wait()` and `$?` give. `from xoxo import Result`").
  - The page: an H1 `Python API`, a line "Generated from the docstrings by `tools/gen_api.py`; do not edit", then per class an H2 with the line above, the class docstring, and an H3 per member, in the order of the source, attributes and properties first. An attribute or property is `` `returncode`: `int` ``, a method `` `parse(parser: str | None = None)` → `object` `` (no `self`).
  - Skipped: names that start with `_`, `__init__` included, and `inverted` (listed by name in the table: it is for `! p`). A public member without a docstring is an error that names it.
  - Text: ` ``x`` ` becomes `` `x` ``. A paragraph or list item is joined into one line. A fence is copied as is.
- **Docs**: `docs/index.md`, "Learn More": `[Python API](python_api.g.md)`, the classes that xoxo's Python code meets. In the tour ("The result") and the reference ("Background", "Capture flags"), a link where the members are first named. What these say stays.
- **Tests** (`tests/test_docs.py`): the page is current (as `test_generated_file_is_current`, with the command to run in the message); it holds no "decision"; for a small source given as text, one row each: an attribute's docstring, a property, a method with a default, a hard-wrapped paragraph, a fence, a private name skipped, a missing docstring refused.
- **Done**: the tests pass on 3.13 and 3.14 (the page is the same from both); `uv run python tools/build_site.py` and a look at `_site/python_api.g.html` (then delete `_site`); `help(Result)` in xoxo reads well.
- **Files**: `src/xoxo/runtime/types.py`, `tools/gen_api.py`, `docs/python_api.g.md`, `docs/index.md`, `docs/language/tour.md`, `docs/language/reference.md`, `tests/test_docs.py`.

### [ ] T77.2 The API page: `@.`

- **Concern**: `@.env` is a mapping with two methods of its own (`swap`, `help`), known only from prose.
- **Do**: two entries in the table of `tools/gen_api.py`, from `src/xoxo/runtime/at_session.py`:
  - "The session object `@.`" (`AtSession`): `env`, `imp`, `lastcmd`
  - "The environment `@.env`" (`EnvView`): `swap`, `help`; its docstring says that it is a `MutableMapping` (`[]`, `get`, `in`, `del`, iteration), and its other methods are the mapping's, not listed
  - Docstrings as in T77.1 (no internals such as "the backend", `Variables`). Examples: `with @.env.swap(LC_ALL="C"): $ sort names.txt`, and `@.imp.json.loads(text)`.
- **Docs**: a link from the reference's "The session object `@.`" and the tour's.
- **Done**: the tests of T77.1 cover it; the page regenerated.
- **Files**: `src/xoxo/runtime/at_session.py`, `tools/gen_api.py`, `docs/python_api.g.md`, `docs/language/reference.md`, `docs/language/tour.md`. One short session.

### [ ] T77.3 `docs/language/coming_from_xonsh.md`

- **Concern**: a Xonsh user has only a table of about 130 differences to start from.
- **Do**: the page, about a screen and a half, title "Coming from Xonsh", in this order:
  - **What stays**: xoxo runs on Xonsh's runtime: environment, aliases, `cd`, `source-bash`, job control, `$(…)`, `@(…)`. What changes is the syntax in front, the prompt and the completion. It is installed apart, and does not read Xonsh's rc files.
  - **What to unlearn first**: six pairs, as a list, each `- Xonsh form` then `  - xoxo: …`: `x` to show a value → `@ x`; a command in a block → `$ ls`; `!(cmd).out` → `![cmd |-o].out`; `$FOO='bar' cmd` → `FOO=bar cmd`; `e>` → `2>`; `@json cmd` → `cmd |> json.loads`. Take the wording from the rows of `differences_from_xonsh.toml`.
  - **What is new to use**: value pipes, one-line blocks, one variable for `NAME` and `$NAME`, subshells: a line of example each, and a link to the tour's section.
  - **Survival kit**: running Xonsh code from xoxo. The PO's lines, in one `xoxo` block:

        source-xonsh file.xsh  # An alias to Xonsh's native `source` command
        source file.xsh        # Detects file type
        @.imp.xonsh.built_ins.XSH.builtins.evalx("Xonsh expression")
        from xonsh.built_ins import XSH
        XSH.builtins.execx("Xonsh code")

    With an expression and code that run (`evalx("$HOME")`, `execx("aliases['ll'] = 'ls -la'")`), and three remarks:
    - `source-xonsh ~/.xonshrc` brings the aliases, functions and variables of an rc file; the settings of Xonsh's own prompt (`$PROMPT`, …) have no effect
    - a name that `execx` assigns is lost at its end, unless called with `glbs=globals()`
    - a tool that gives a Xonsh init script: write it to a file and `source-xonsh` it, as the default `rc.xo` does for atuin
  - **More**: links to the differences, the tour, `config.md`.
- **Do**, around it:
  - `differences_from_xonsh.toml`: `meta.title` becomes "Differences from Xonsh" (the new page is the one for Xonsh users). `tools/gen_docs.py`: a line "New to xoxo? Start with Coming from Xonsh" under the title, a link to `coming_from_xonsh.md` in the Markdown and to `coming_from_xonsh.html` in the HTML page. Regenerate.
  - `docs/index.md`: the page goes in "Start Here", after the tour.
  - `docs/interactive.md`, "atuin": its snippet fails (`atuin init Xonsh`: "invalid value 'Xonsh'", the name is lowercase). Replace it by the one of `src/xoxo/data/rc.xo`, and say that the default rc file has it already. `tests/e2e/README.md`, scenario 26, cites the old lines: update it.
- **Tests** (a case file, `project/skills/xoxo-testing`): each line of the survival kit, run in a temp directory with a small `.xsh`: the name it defines, `evalx("$HOME")`, a name of `execx` with and without `glbs=globals()`. Look first for rows that exist (`rg 'source-xonsh|evalx' tests`), and add only the missing ones.
- **Done**: the tests; `gen_docs.py --check`; the link from the HTML page opens in the built site.
- **Files**: `docs/language/coming_from_xonsh.md`, `docs/language/differences_from_xonsh.*`, `tools/gen_docs.py`, `docs/index.md`, `docs/interactive.md`, `tests/`.

### [ ] T77.4 The demo: `tools/demo.tape` and `docs/assets/demo.gif`

- **Concern**: the README has no picture, and the gif of the announcement (`project/com/`) counts files for the sake of it.
- **Do**: a tape for `vhs` (installed here; it renders in about 40 s), 20 to 30 s of film, under 400 kB, that tidies up a small project. Rendered from the repository root with `vhs tools/demo.tape`.
  - `tools/demo_setup.sh` (bash), which the tape sources while hidden. In a `mktemp -d`: a home with an `rc.xo` whose prompt is `❯ `, and a project (`git init -b main`, a few empty commits by invented authors, the merged branches `fix/typo` and `feature/search`, `photos/{beach,cat,sunset}.jpeg`, `logs/access.jsonl` with four lines such as `{"path": "/search", "status": 500, "ms": 950}`). It exports `HOME`, the four `XDG_*` and `LC_ALL=C.UTF-8`, then does `exec` of the repository's `.venv/bin/xoxo`. Do not write these in the tape: `vhs` has no escape for quotes in a string.
  - The film (each line probed on 2026-12-28; `Type` takes backticks when the text holds quotes):
    1. `ls photos`, then `for p in gp"photos/*.jpeg": $ mv @p @(p.with_suffix(".jpg"))`, then `ls photos`. While typing `p.wi`, a Tab shows the completion: it inserts `with_`, so go on with `suf` and Tab.
    2. `for b in $(git branch --format='%(refname:short)' --merged).splitlines(): if b != "main": $ git branch -d @b`
    3. `import json`, then `jq -s . logs/access.jsonl |> json.loads |> rows => [r for r in rows if r["ms"] > 500]`, which shows a table.
  - Settings: as `project/com/2026-12-14_demo.tape` (theme, 20 px), wide enough that no line wraps.
- **Tests** (`tests/test_docs.py`): `link_errors` checks images too (it skips `![…](…)` today), with a row for a missing one.
- **Done**: extract frames (`ffmpeg -ss N -i docs/assets/demo.gif -frames:v 1 x.png`) and look at them: no traceback, no wrapped line, no path or name of the real machine. No `vhs`, `ttyd` or xoxo that you started still runs, and the temp directory is removed.
- **Files**: `tools/demo.tape`, `tools/demo_setup.sh`, `docs/assets/demo.gif`, `tests/test_docs.py`.

### [ ] T77.5 The README: intro, "If you know Xonsh", examples; close

- **Concern**: the README opens by comparing xoxo to Xonsh and Coconut, and its examples are forced (`2 |> sqrt |> print`).
- **Do**: replace what is between the warning at the top and "What xoxo is not". The rest stays, except a sentence that would now say the same thing twice.
  - **Intro**, for someone who knows neither. Starting text, to polish without making it longer:

    > **xoxo** is an experimental shell that mixes Unix commands and Python. A line is a command, as in bash (`ls -la | grep py`), unless it plainly is Python (`for …:`, `x = 1`, `print(x)`) or starts with `@ `. Commands and Python chain from left to right, so that you rarely go back to what is already typed.
    >
    > It is a rework of [Xonsh](https://xon.sh/), whose runtime it uses, with a few operators from [Coconut](https://coconut-lang.org/). It is not POSIX-compatible.

  - **The gif** (`docs/assets/demo.gif`), with an alt text that says what it shows, then the link to the docs.
  - **"A few examples"**: 4 or 5 blocks of 1 to 4 lines, each with a sentence on the need, `console` fences as today. Not what the gif shows. From these, checked on 2026-12-28:
    - plain shell: `jq .status logs/access.jsonl | sort | uniq -c`, `git diff --quiet && echo clean`, `(cd photos && ls)`
    - who commits most: `from collections import Counter`, then `git log --format=%an |> .splitlines() |> Counter |> .most_common(3)`
    - a command in a Python condition: `if $ git diff --quiet: print("nothing to commit")`
    - Python data to a command: `@ [r for r in rows if r["status"] >= 500] |$ jq -r .path`
    - tests in the background while linting: `tests = !(make test)`, `make lint`, `if not tests.wait(): print("tests failed")`
  - **"If you know Xonsh"**, after the examples, at most about 12 lines, one line per point:
    - the mode of a text is read from left to right, never from what is defined; `$ ` and `@ ` switch it without a closing bracket
    - value pipes `|>`, `<|`, `|$`; blocks on one line
    - `![…]` gives a `Result`, `!(…)` a `Job`; no `@thread` or `@unthread`
    - closer to bash and zsh: `NAME=v cmd`, `{a,b}`, `${X:-y}`, `<(…)`, glob qualifiers, `\ `
    - `NAME` in Python and `$NAME` in a command are the same variable
    - a function's exported locals (`local -x NAME = …`) reach the functions and commands it calls, and end with it
    - subshells `( … )` and `$(…)`, experimental: a `cd`, a variable or an alias set inside does not leak out
    - links: Coming from Xonsh (T77.3), all the differences
- **Do**, close: `docs/index.md`'s line on the README, if it no longer fits; the checks for the last task of a milestone (Conventions: `-m perf`, 3.13).
- **Done**: each example run in the project of `tools/demo_setup.sh`; the README read once as GitHub renders it (`gh api markdown` sends the text out: use `build_site.render` on it instead); the links resolve (`tests/test_docs.py`), those to the site included, whose pages exist in a local build.
- **Files**: `README.md`, `docs/index.md`.

## To plan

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

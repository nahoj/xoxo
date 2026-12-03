# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

T33 written (the PO's three wishes of 2026-12-03); T33.1–T33.5 done (review pending). The last closed unit, T32: `git show e462692:project/TASKS.md`.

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

## cd ancestors, zsh in the bash page, `help` (T33)

The PO's wishes of 2026-12-03. Decisions 180–185 (written) are the design. T33.1–T33.2 (ancestor paths), T33.3 (the bash page) and T33.4–T33.5 (`help`) are independent; T33.2 needs T33.1, T33.5 needs T33.4.

Examples (from `/home/me/src/app`, `$PWD` logical):

    cd \src\me                # cd ../.. → /home/me (decision 180)
    cd \x                     # cd: \x: not an ancestor of /home/me/src/app, status 1
    cd \⇥                     # \src      Tab again: \src\me (decision 181)
    help ll                   # ll is aliased to `ls -la', then ls's lines and man page
    help cd                   # cd is a shell builtin, then its section of the builtins page

### [x] T33.1 Ancestor paths in `cd`

One session. Decisions 180 and 183.

- **Concern**: `cd \src\me` names ancestors of `$PWD`; the builtin `cd` rewrites it to `../..` before xonsh's `cd` runs. Today `\src` is a plain word (`\s` is no escape: `U_ESCAPABLE`), so `cd \src` looks for a directory named `\src`.
- **Do**:
  - New `src/xoxo/runtime/ancestor_path.py`, standard library only. Docstring: what an ancestor path is, decisions 180 and 183, and the feature's two hooks (`wrap_cd` here; `BUILTIN_SPECS["cd"]` from T33.2). Public:
    - `class AncestorError(Exception)`.
    - `ancestors(pwd: str) -> list[str]`: the names of the ancestors of `os.path.normpath(pwd)`, parent first, the root left out (`/home/me/x` → `["me", "home"]`, `/` and `/home` → `[]`). The list stops before the first name that holds `\`, a newline or a backquote (no word can write it bare).
    - `names_of(value: str) -> list[str] | None`: for a value that starts with `\`, `value[1:].split("\\")` without a last empty name (`\a\b\` → `["a", "b"]`); None when the value does not start with `\`, or when a name is empty after that (`\`, `\\a`, `\a\\b`).
    - `lower(arg: str, pwd: str) -> str`: `arg` itself when `names_of(arg)` is None; `"/".join([".."] * n)` when the n names equal `ancestors(pwd)[:n]` (and n ≤ its length); else raise `AncestorError(f"{arg}: not an ancestor of {pwd}")`.
  - `runtime/xonsh_builtins.py`, `wrap_cd`'s `cd`, after `sync_pwd()`: `pwd = str(XSH.env["PWD"])`; a new list where each argument that is not an existing directory (`os.path.isdir`) goes through `ancestor_path.lower(arg, pwd)`; on `AncestorError` return `"", f"cd: {error}\n", 1`. Pass the new list to `xonsh_cd` (it deletes `-P` from its argument). Comment: decision 183's hook. Update `wrap_cd`'s docstring.
  - `tests/test_layers.py`: `xoxo.runtime.xonsh_builtins` may import `xoxo.runtime.ancestor_path`.
- **Tests**:
  - `tests/runtime/test_ancestor_path.py`, three tables: `ancestors` (`/home/me/x`, `/home/me/x/` and `/home/me/./x` the same, `/`, `/home`, a name with `\` stops the list); `names_of` (`\a`, `\a\b`, `\a\b\`, `\`, `\\a`, `\a\\b`, `a`, `''`); `lower` (`\x` from `/a/x/y` → `..`, `\x\a` → `../..`, the error for a wrong name, for a right name at the wrong level, for more names than ancestors; `-P`, `..`, `/tmp` unchanged).
  - `tests/cases/cd.xo`, after the existing cases, under `# ancestor paths (decision 180)`: `mkdir -p a/b/c`, `cd a/b/c`, `cd \b\a`, `basename $PWD` → `a`; `cd '\b\'` from `a/b/c` → `b`; a wrong name (`cd \x`) → `#? 1`; a literal directory wins (`mkdir '\x'`, `cd '\x'`, `basename $PWD` → `\x`); the logical `$PWD`: `mkdir -p r/s`, `ln -s r l`, `cd l/s`, `cd \l`, `basename $PWD` → `l`.
- **Docs**:
  - `docs/builtin_unix_commands.md`, `### cd`: one sentence: `cd \NAME…` goes up to the ancestor of `$PWD` that the names lead to, from the parent up (`cd \src\me` from `/home/me/src/app` is `cd ../..`); other names are an error (status 1); a directory with the literal name wins; Tab completes them ([interactive.md](interactive.md#what-each-position-offers)). Example line `cd \src\me              # from /home/me/src/app: /home/me`.
  - `docs/glossary.md`, after **Builtin**: `**Ancestor path**: \`\src\me\`, an argument of \`cd\` that names ancestors of \`$PWD\` from the parent up; \`cd\` reads it as \`../..\`.`
  - `docs/differences_from_xonsh.toml`: a row after `builtin \`cd -\``: domain `shell`, topic ``builtin `cd` with ancestor names``, xonsh "no such form: `\src` is a file name", xoxo "`cd \src\me` is `cd ../..` when `src` and `me` are the names of `$PWD`'s parent and grandparent, else an error; Tab completes them", reasons `["intent"]`, decisions `[180, 181]`, status `"mvp"`. Then `uv run python tools/gen_docs.py`.
- **Done**: the four checks of the Conventions; the rows above pass; `uv run env HOME=<tmp> xoxo -c 'cd /usr/share/doc; cd \share\usr; pwd'` prints `/usr`.
- **Files**: `src/xoxo/runtime/ancestor_path.py`, `src/xoxo/runtime/xonsh_builtins.py`, `tests/test_layers.py`, `tests/runtime/test_ancestor_path.py`, `tests/cases/cd.xo`, `docs/builtin_unix_commands.md`, `docs/glossary.md`, `docs/differences_from_xonsh.toml` and its generated files.

### [x] T33.2 Completing ancestor paths

One session. Decisions 181, 182, 183. After T33.1.

- **Concern**: `cd \⇥` gives nothing useful today: the scanner reads the `\` before the cursor as a line continuation, so the analysis sees a new empty word after it (`uv run xoxo --complete 'cd \'` lists the directory at offset 4).
- **Do**:
  - Decision 182, `completion/analyze_u.py`: in `read_command`, a `Tok.CONT` token that is the last of `tokens` and one character long (`end - start == 1`: a `\` with no newline yet) is a word part (`_add_part`, as `W_TEXT`); `decode` reads such a token as its text (`\`). Nothing else changes in the scanner or the highlighting. Check the contexts with `--complete`: `cd \` (word `\`, span 3–4), `cd \a\` (word `\a\`), `ls my\` (word `my\`), `echo a \` (word `\`), and `echo a \⏎b` unchanged (the newline makes it a continuation). If `_Reader` decides elsewhere that the cursor starts a new word, make it agree; if that needs a scanner change, stop and report.
  - `completion/results.py`: `Kind` gains `"ancestor"`.
  - New `completion/providers/ancestors.py`: `provide(ctx: CmdArg, sources: Sources, *, otherwise: Provider) -> ProviderResult`. It answers only a word with no quote, no substitution and no brace (`not ctx.quote and not ctx.raw and ctx.brace_head is None`) whose `ctx.prefix` starts with `\`; any other word goes to `otherwise(ctx, sources)`. Then:
    - `pwd`: `sources.env_str("PWD")` when it is absolute and `os.path.samefile` with `sources.cwd()` (an `OSError` counts as no), else `sources.cwd()`.
    - `typed = ctx.prefix[1:].split("\\")`; `full, partial = typed[:-1], typed[-1]`; `ups = ancestor_path.ancestors(pwd)`; `k = len(full)`.
    - `full != ups[:k]` or `k >= len(ups)`: no candidate, marker `f"ancestors: no ancestor of {pwd} matches"`.
    - `partial == ups[k]`: the chain `ups[:k + 2]` (one more level); when `k + 1 >= len(ups)`, marker `f"ancestors: nothing above {that directory}"` instead.
    - else `rank.matches(ups[k], partial)`: the chain `ups[:k + 1]`; else the "no ancestor" marker.
    - The candidate: `Candidate("\\" + "\\".join(chain), "ancestor", meta=<the absolute directory it leads to>, nospace=True)`, alone in the result (`prefix=None`: ranking matches it against the whole value).
  - `completion/routes.py`: `ANCESTORS_OR_DIRECTORIES: Provider = partial(ancestors.provide, otherwise=DIRECTORIES)`; `BUILTIN_SPECS = {"cd": ANCESTORS_OR_DIRECTORIES, "pushd": DIRECTORIES}`, with the comment: decision 183's hook. The module docstring says it.
  - `completion/quoting.py`, `insertion`, `CmdArg` case first: a candidate of kind `"ancestor"` gives `(_ancestor_word(cand.name), ctx.span.start)`: no quote, no space. `_ancestor_word(value)`: for each name of `value[1:].split("\\")`, the separator `\\` (an escaped backslash) when the name's first character is in `syntax.tokens.U_ESCAPABLE`, else `\`; then the name with a backslash before each of its characters in `U_ESCAPABLE` (`my dir` → `\my\ dir`, `(x)` → `\\\(x\)`). Docstring of the module: one line for this case.
  - `tests/test_layers.py`: `xoxo.completion` may import `xoxo.runtime.ancestor_path`; the docstring's layer list says so.
- **Tests**:
  - `tests/completion/test_contexts.py` (or the table that holds the CmdArg rows): the five `--complete` cases of the first bullet.
  - `tests/completion/test_engine.py`, a table over `tmp_path/a/b/c` as cwd and `PWD` (texts, then the `(text, start, end)` items or the marker): `cd \` → `\b`; `cd \b` → `\b\a`; `cd \b\` → `\b\a`; `cd \B` → nothing (an uppercase prefix matches exactly), `cd \x` → the "no ancestor" marker; `cd 'x`, `cd $HOME/`, `pushd \` → as before (directories); `ls \` → paths, not ancestors. A row with `PWD` a symlink's logical path (`tmp/l/s` with `l -> r`): `cd \` → `\l`. A row at `/` level: cwd and `PWD` `/tmp`-like with one ancestor: `cd \<it>` → the "nothing above" marker.
  - `tests/completion/test_quoting.py`: `_ancestor_word` round trip: for `\a`, `\my dir\x`, `\(x)\a$b`, `\~\#c`, the inserted text analysed as `cd <text>` decodes to the value (`analyze` then `ctx.prefix`).
  - `tests/test_layers.py` passes.
- **Docs**: `docs/interactive.md`, "What each position offers", under "an argument": a sub-item: `cd`'s argument starting with `\`: the parent's name, then one level up per Tab (`cd \⇥` → `\src`, `⇥` → `\src\me`), see [cd](builtin_unix_commands.md#cd). In the example block: `cd \⇥                     # \src, the parent's name; Tab again: \src\me`.
- **Done**: the four checks; `-m perf` (the analysis is a budgeted path); by hand in agent-tui (xoxo-hands-on), from a directory three levels deep: `cd \` then Tab twice shows `\<parent>\<grandparent>`, Enter runs it with no continuation line, `pwd` shows the grandparent.
- **Files**: `src/xoxo/completion/analyze_u.py`, `results.py`, `providers/ancestors.py`, `routes.py`, `quoting.py`, `tests/test_layers.py`, `tests/completion/…`, `docs/interactive.md`.

### [x] T33.3 The bash page covers zsh

One session. No decision (the PO's request; the page states it).

- **Concern**: `docs/differences_from_bash.md` compares with bash only. zsh is mostly the same; where it is not, the row says so.
- **Do** (the page only; keep its file name, `docs/index.md` and `docs/builtin_unix_commands.md` link to it):
  - Title `# xoxo for bash and zsh users`. The intro's check sentence adds: and against zsh 5.9 (`zsh -f -c`, `zsh -f -i -c` for prompt behaviours) on the day of the task. `docs/index.md`'s line: "what differs from bash and zsh, and why".
  - `## The same as bash and zsh`. In the paragraph, `${ cmd; }` becomes "(bash 5.3; not zsh 5.9)" and the leading space becomes "(bash's `HISTCONTROL=ignorespace`, zsh's `setopt hist_ignore_space`)". Tables: the first column's header becomes `bash and zsh` in every table of the page.
  - Rows and bullets where zsh differs: a table row is split in two, its first column `bash: …` then `zsh: …`; a bullet gets a sub-item `  - zsh: …` before `  - xoxo: …`. These, checked on 2026-12-03 with `env -i HOME=<tmp> PATH=/usr/bin:/bin zsh -f -c '…'`:
    - `jobs` lines: zsh `[1]  + running    sleep 5`; xoxo has bash's lines.
    - `shopt`: zsh has none, `setopt NAME`/`unsetopt NAME`.
    - `{ a; b }`: zsh accepts it as xoxo does; bash needs `b; }`.
    - `${ pwd; }/x`: zsh 5.9 "bad substitution" (bash row only).
    - `cmd | read x`: zsh sets `x` (the last stage runs in the shell).
    - `echo *.nomatch`: zsh "no matches found", status 1, as xoxo.
    - `**` and symbolic links: zsh's `**/` does not follow them either; `***/` does.
    - `echo ~nosuchuser`: zsh "no such user or named directory", as xoxo.
    - `$VAR` split and globbed: zsh splits and globs neither (as xoxo); it splits `$(…)`.
    - `$((a && b))`: zsh reads `$((` as arithmetic only (as OSH).
    - `$x{a,b}`: zsh reads `$x` first (`1a 1b`), as xoxo.
    - unmatched brackets: zsh's `echo }` is a parse error too; `tr { [` and `echo a]` are literal.
    - `[[ $s =~ re ]]`: zsh sets `$MATCH` and `$match` (`BASH_REMATCH` with `setopt bash_rematch`).
    - extended globs: zsh has `*.(py|md)` without an option.
    - `nullglob`, `pipefail`: zsh's `setopt null_glob`, `setopt pipe_fail`.
    - `<(cmd)`: zsh also has `=(cmd)`.
  - Every other row: run its bash form in zsh the same way; if it differs, add the zsh part as above and say so in the report. Rows about bash only by nature (OSH's notes, `[[ … ]]` running in bash) keep "bash".
  - `## Not bash at all` → `## Neither bash nor zsh`.
  - No row over about 150 characters (AGENTS.md, Documents).
- **Done**: `uv run tools/test.py -n auto tests/test_docs.py` (links, slugs); the page read once from top to bottom; the report lists the rows checked beyond the list above.
- **Files**: `docs/differences_from_bash.md`, `docs/index.md`.

### [x] T33.4 The `help` builtin: lines, aliases, functions, builtins

Decisions 184 and 185. Files on `$PATH` get their lines here and their help in T33.5 (until then, nothing after the lines).

- **Concern**: `help NAME` says what NAME runs and shows its documentation. Today `help ls` is "command not found"; `help(len)` is Python's and stays so (`(` in the first word makes the line Python).
- **Do**:
  - New `src/xoxo/runtime/definitions.py`, standard library only: `@dataclass(frozen=True, slots=True) class Definition` with `kind: Literal["alias", "builtin", "function", "file"]`, `detail: str` (an alias's text, a function's `FILE:LINE` or `""`, a file's path, a builtin's name), `doc: str | None = None` (a function's docstring; a builtin's parser help, else its docstring); and `files_on(name: str, dirs: Sequence[str]) -> list[str]`: `os.path.join(d, name)` for each `d` that holds an executable regular file of that name, in order, each kept once by `os.path.samefile` (`/bin/ls` and `/usr/bin/ls` on a merged `/usr`). A name with `/` gives `[]`.
  - `Backend.definitions(name: str) -> list[Definition]` (`runtime/backend.py`, docstring: `type -a`'s order: the alias table's entry, then the files of `$PATH`). In `XonshBackend`, through `Builtins.definitions` (`runtime/xonsh_builtins.py`):
    - the table's entry, if any: a string alias (`TextAlias`, a `str`) or a list alias → `alias` with its text (a list joined by spaces); a builtin (`name in self.names` and not replaced by the user: the backend knows, `replaced_builtin`) → `builtin` with `doc` = its parser's `format_help()` when the unwrapped object has a `parser` (xonsh's `ArgParserAlias`; unwrap `FuncAlias.func`, `functools.partial.func` and `__wrapped__`, `inspect.unwrap`), else `inspect.getdoc` of the unwrapped function, else None; never a docstring that comes from a class (`ArgParserAlias`'s "Provides a structure…"); any other callable → `function`, `detail` `f"{inspect.getsourcefile(f)}:{f.__code__.co_firstlineno}"` when it has them (`<xoxo-3>:1` for one defined at the prompt), `doc` its `inspect.getdoc`.
    - then `files_on(name, <$PATH as a list>)`, each a `file`.
    - `tests/fakes.py`'s `FakeBackend` gets a `definitions` that returns `[]` (or a dict it is given).
  - New `src/xoxo/interpreter/help.py` (one concern: the `help` builtin), `help_builtin(session: Session, args: Sequence[str]) -> int`, defined in `interpreter/startup.py` by `backend.define_source("help", partial(help_builtin, session))` (it runs on the main thread, as `source`; T33.5 runs commands from it). Output with `print(…, flush=True)` to `sys.stdout`, errors to `sys.stderr`.
    - `help`, `help -h`, `help --help`: the usage, status 0: `usage: help NAME` then `What NAME runs (as \`command -V\` and bash's \`type -a\`) and its documentation. help(obj) is Python's help on a Python object.` Another `-…` first: `help: -x: option not supported`, status 2. Two names or more: the usage on stderr, status 2.
    - The lines: one per definition, bash's `type -a` words: `NAME is aliased to \`TEXT'`, `NAME is a shell builtin`, `NAME is a function alias (FILE:LINE)` (no parenthesis when `detail` is empty), `NAME is PATH`.
    - No definition: `help: NAME: not found`, status 1; when NAME is a Python keyword (`keyword.iskeyword`) or a name of `builtins`, a second line `hint: help("NAME") is Python's help`.
    - Then the help of the first definition, status 0 unless T33.5 says otherwise:
      - `alias`: the target is the first blank-separated word of the text, when it is a plain name (`re.fullmatch(r"[\w.+-]+", …)`). A target other than NAME, not seen yet in this call: `help` of the target (its lines, then its help), recursively. The target NAME itself: the help of the next definition (the file that `ls='ls --color'` runs). Else nothing more.
      - `function`: its docstring, or `(no docstring)`.
      - `builtin` (decision 185): its section of the builtins page, then `doc` when not None. The section: the lines after the `###` heading whose backquoted names include NAME (`` ### `popd`, `pushd` ``), up to the next heading, stripped. The page: `importlib.resources.files("xoxo.data") / "builtin_unix_commands.md"` when it is a file (the wheel), else `<repository>/docs/builtin_unix_commands.md` from `Path(xoxo.__file__)` (a checkout). Neither, or no section: `doc` alone.
  - `pyproject.toml`: `[tool.hatch.build.targets.wheel.force-include]` `"docs/builtin_unix_commands.md" = "xoxo/data/builtin_unix_commands.md"`.
  - `lsp/sources.py`: `help` in `_COMMON_COMMANDS` (its test compares with a real session).
  - `tests/test_layers.py`: `xoxo.runtime.xonsh_builtins` may import `xoxo.runtime.definitions`.
- **Tests**:
  - `tests/runtime/test_definitions.py`: `files_on` over a temp `$PATH` (two dirs, one a symlink to the other: one path; a non-executable file and a directory skipped; order kept).
  - `tests/backend/test_xonsh_backend.py`: `definitions` for a string alias, a list alias, a builtin with a parser (`pushd`: `doc` starts with `usage:`), one without (`cd`), a user's function (its `FILE:LINE`), a user's function that replaced a builtin (`function`), a name with an alias and a file (alias first).
  - `tests/interpreter/test_help.py` over a real session (as `test_alias_builtin.py`): every name of `Builtins.names` (the session's builtins, `help` included) has a section on the page (this finds `xexec`: give `exec`'s heading `` `exec`, `xexec` ``, and add a `### help` section); the usage cases and statuses; `help nosuch` and `help for` (the hint).
  - `tests/cases/help.xo` (new, `xoxo -c` rows): `help cd` prints `cd is a shell builtin` then a line of the `cd` section; `alias ll='ls -la'` then `help ll` starts with ``ll is aliased to `ls -la'`` then `ls is …`; a function alias with a docstring; `help nosuch` → `#? 1`; `x = $(help cd)` captures it; `help(len)` still Python's (`#>` its first line).
- **Docs**:
  - `docs/builtin_unix_commands.md`: a `### help` section (what it prints, by kind; `help(obj)` is Python's; `help NAME | cmd` is an error, as `source` in a pipeline: `help NAME > f` and `$(help NAME)` work), examples `help ll`, `help cd`, `help(len)`; remove `help` from "Bash builtins absent from xoxo"; `### exec` becomes `` `exec`, `xexec` ``.
  - `docs/differences_from_xonsh.toml`: a row ``xoxo builtin `help` `` after `command`'s: xonsh "`help` is Python's; `help ls` runs a command `help`; `x?` and `x??` describe a Python object", xoxo "`help NAME`: `type -a`'s lines, then the documentation of what runs (alias target, docstring, the builtins page, `man`); `help(obj)` is Python's", reasons `["bash"]`, decisions `[184, 185]`, status `"mvp"`. `uv run python tools/gen_docs.py`.
  - `docs/differences_from_bash.md` (after T33.3 if done, else the bash column): in "The same as bash", a row `help cd` → "same for builtins; also aliases, functions and programs (`man`)".
- **Done**: the four checks; the rows above; `uv build --wheel -o <tmp>` then `unzip -l` lists `xoxo/data/builtin_unix_commands.md`; by hand: `xoxo -c 'help pushd'` shows the section then xonsh's usage, with no `SystemExit`.
- **Files**: `src/xoxo/runtime/definitions.py`, `runtime/backend.py`, `runtime/xonsh_builtins.py`, `runtime/xonsh_backend.py`, `src/xoxo/interpreter/help.py`, `interpreter/startup.py`, `lsp/sources.py`, `pyproject.toml`, `tests/…` as above, `docs/builtin_unix_commands.md`, `docs/differences_from_xonsh.toml` and its generated files, `docs/differences_from_bash.md`.

### [x] T33.5 `help` for a program: `man`, else `--help`

One session. Decision 184. After T33.4.

- **Concern**: the help of a `file` definition (first, or reached through an alias's target).
- **Do** (`interpreter/help.py`, through `session.ops`, as generated code does: `ops.run([ops.cmd([...])])`, so that `$PATH`, the environment and the terminal are the shell's):
  - `man -w NAME` run with `capture="both"` (nothing shown); status 0: run `man NAME` and return its status.
  - Else: `PATH --help` (the definition's path, so that no alias runs) with `ops.redir(0, "<", "/dev/null")`, joined by `|&` to the pager: `shlex.split($PAGER)` when `$PAGER` is set and not empty, else `["less"]`; when the pager's first word is not found (`shutil.which` over the shell's `$PATH`), no pager. Return the status of the `--help` command (its `pipestatus[0]`), not the pager's.
  - The lines are flushed before (`flush=True`): `man` takes the screen after them.
- **Tests** (`tests/cases/help.xo` or `tests/interpreter/test_help.py`, with a temp dir first on `$PATH` holding fakes: a `man` script that answers `-w` with status 0 for `known` only and prints `MAN known` otherwise; a `tool` script that prints `usage: tool` and whether its stdin is empty; `PAGER=cat`):
  - `help known` (a file `known` on the path) → its line, then `MAN known`.
  - `help tool` → its line, then `usage: tool` and "stdin empty".
  - `PAGER=` (empty) and a `PAGER` naming no program: the `--help` text still printed.
  - `alias t='tool -v'` then `help t` → the alias line, `tool`'s line, `usage: tool`.
  - a `tool` that exits 2 on `--help`: `help tool` has status 2.
- **Docs**: the `### help` section says it (`man`, else `--help` through `$PAGER`, `less` by default).
- **Done**: the four checks; the rows; by hand in agent-tui (xoxo-hands-on): `help ls` opens `man ls`, `q` comes back to the prompt with the lines above it; `alias ll='ls -la'` then `help ll` shows both lines, then `man ls`.
- **Files**: `src/xoxo/interpreter/help.py`, `tests/…`, `docs/builtin_unix_commands.md`.

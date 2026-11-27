# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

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
- **Tests first-class.** Table-driven, one row per behavior (`.xo` case files and tables: `tests/xocases.py`, `project/skills/xoxo-testing`). No test may touch the user's xonsh or xoxo configuration: the autouse session fixture `isolated_home` sets `HOME`, `XONSH_*` and `XDG_*` to a temp dir for every test and every process a test starts, and a session check fails the run if the real home's xoxo directories changed.


### T24.10 More examples in the user docs

- **Concern**: the PO: the docs could use more examples. Rules in `docs/*.md` often have none, or one.
- **Do**: per page, an example for >=1/2 of rules that have none, typed as at the prompt, with what it prints when that helps. Prefer examples from real use (the PO's `examples/rc.xo`, the e2e rows). Keep pages readable: an example replaces a sentence where it can.

## M26: g-strings

The PO's outline (2026-11-27, was "T25 g-strings": renamed, T25.1–T25.3 are M25's): in P, `g"..."` → contents interpreted as a globbing U word, `{}` `~` `$var` `$(...)` etc allowed, `g"a"` a pattern that matches only `a`; result `list[str]`; no match → empty list regardless of `failglob`, other options applied; `gp"..."` → `list[Path]`; `fg"..."` → error.

The design is decision 154: read it first. Every rule a task builds is stated there; the tasks say where it goes and what proves it. One Sonnet session can take the four tasks in order, one commit each (`T26.n: <title>`). T26.1 stands alone; T26.2 needs it (`tests/compiler/test_abi.py` checks that `Ops` has `glob`).

How it differs from the p-strings (T25.3, decision 152), in short: a p-string is a Python literal (escapes, `r`, `f` fields, triple quotes) whose value goes through xonsh's `expand_path`, scanned in P as `PATH_OPEN`, `PY_STR`, `PATH_CLOSE` and rewritten by prewrite pieces; a g-string's content is a U word scanned in mode U in a frame of its own, parsed into a hole like `$(…)`, lowered by `lower_u`, expanded by xoxo's `expand_word`: no fields, no `r`, one quote, unset `$NAME` an error, `~` from `$HOME`.

- [x] T26.1 g-strings: expansion at run time
- [x] T26.2 g-strings: syntax and lowering
- [x] T26.3 g-strings: highlighting and completion
- [x] T26.4 g-strings: docs and decisions

### Review fixes

- [x] R1 g-strings: completion inserts text the g-string cannot hold
  - **What** (probed in review with `tests/completion/test_quoting.py`'s `apply`): inside a g-string a finished file gets the trailing space of a word, which is then the blank error (`x = g"a.p¦` + `a.py` gives `x = g"a.py `); and a name that needs quoting is quoted with `'` even when `'` is the g-string's own closer (`x = g'sp¦` + `sp ace.py` gives `x = g''sp ace.py' `, which closes the g-string at once).
  - **Do**: the context of a word inside a `U_GLOB` frame carries that it is in a g-string and its closer (a field of `CmdArg`, set in `completion/analyze.py` from the `GlobFrame`). `completion/quoting.py`: in a g-string, a finished file is followed by nothing (no space, the g-string is not closed: as a p-string's `PyStrPath`), and the quoting never uses the closer: in `g'…'` it is `"…"` or backslashes (`sp\ ace.py`). Say it in the module docstring's list.
  - **Done**: rows in `tests/completion/test_quoting.py` `ROWS`: `x = g"a.p¦` + file `a.py` → `x = g"a.py`; `x = g"sr¦` + dir `src` → `x = g"src/`; `x = g"sp¦` + file `sp ace.py` → `x = g"'sp ace.py'`; `x = g'sp¦` + file `sp ace.py` → a form with no `'` that the scanner reads back as the name (`x = g'sp\ ace.py` or `x = g'"sp ace.py"`); `x = g'it¦` + file `it's` → `x = g'it\'s`. Each fails before the fix. The round trip (`test_words_round_trip`) gets a g-string variant (`x = g"` and `x = g'` before the word, the parsed `GlobString` word decodes to the name) if it fits its shape, else a note in the row why not. ruff, mypy, the suite, `-m perf` (completion is budgeted).

### T26.1 g-strings: expansion at run time

- **Concern**: a g-string expands as a word does, but every alternative is a pattern, with no URL exception, and no match gives nothing whatever `failglob` says (decision 154).
- **Do**:
  - `runtime/expand.py`: `expand_word(parts, env, *, glob=True, pattern=False)`. With `pattern=True`: each alternative is matched even without a glob character and even with `://` (in `_expand_one`), and one with no match adds nothing (in `expand_word`: no error, not passed as typed, the brace `misses` rule off). The docstrings of the module and the function say so.
  - `runtime/ops.py`: `Ops.glob(self, *parts: Part, paths: bool = False) -> list[str] | list[pathlib.Path]`: `expand_word(parts, self._expansion_env, pattern=True)`, mapped to `pathlib.Path` with `paths`; docstring "`g"…"` and `gp"…"` (language reference, Glob strings)". `compiler/abi.py`: `GLOB = "glob"`, in `METHODS`.
  - Rows in `tests/runtime/test_expand.py`, a table of their own (`pattern=True`, in a `tmp_path` with `a.py`, `b.py`, `c.md`, `.h.py`, `d/e.py`, `chdir` to it):
    - `bare("*.py")` → `["a.py", "b.py"]`; `bare("a.py")` → `["a.py"]`; `bare("zz")` → `[]`; `bare("*.zz")` → `[]` with `failglob` on and with it off.
    - braces: `*.{md,py}` → `["c.md", "a.py", "b.py"]`; `*.{zz,yy}` → `[]` (no error); `{a,a}.py` → `["a.py", "a.py"]`.
    - `lit("*.py")` → `[]` (a quoted `*` is literal); `lit("")` → `[]`; `("env", "DIR")` with `DIR="d"`, then `bare("/*")` → `["d/e.py"]`; an unset variable → `ExpansionError`; a value `["a", "c"]` then `bare(".*")` → `["a.py", "c.md"]`.
    - `bare("**/*.py")` → `["a.py", "b.py", "d/e.py"]`; `dotglob` → `[".h.py", "a.py", "b.py"]`; `nocaseglob` with `*.PY` → `["a.py", "b.py"]`.
    - `bare("http://x/?")` → `[]` (matched, where a word passes it through).
    - `bare("~/x*")` with `HOME` set to a dir holding `x1` → `[f"{home}/x1"]`.
- **Done**: the rows pass; the existing rows of `test_expand.py` are unchanged; `test_abi.py` passes; ruff, mypy. One short session.
- **Files**: `src/xoxo/runtime/{expand,ops}.py`, `src/xoxo/compiler/abi.py`, `tests/runtime/test_expand.py`.

### T26.2 g-strings: syntax and lowering

- **Concern**: `g"*.py"` in P is the name `g`, then a string: Python's "invalid syntax" today (probed: `x = g"*.py"`, tokens `PY 'g'`, `PY_STR`). In a word, `echo g"x"` prints `gx`; decision 154 makes it decision 14's error.
- **Do**:
  - `syntax/pylex.py` (the one place for string prefixes): `GLOB_PREFIXES = {"g", "gp", "pg"}` and `GLOB_FIELD_PREFIXES` (the same with one `f` or `F` at any place, built like `PATH_PREFIXES`); a g-string is no Python string, so `string_start` does not take them; the module docstring says where they are read.
  - `syntax/tokens.py`: `Tok.GLOB_OPEN` (prefix and quote; `value` `"p"` for `gp`/`pg`, else `""`), `Tok.GLOB_CLOSE` (the closing quote); `FrameKind.U_GLOB`; `GlobFrame(UListFrame)` with `kind=U_GLOB`, `closer: str`, created with `cmd_pos=False`.
  - `syntax/scan_p.py`, `_name`: before `string_start`, a g prefix glued to a quote. Refused `f` forms: the error over the prefix, then the g-string scanned all the same (no cascade). `g"""`/`g'''`: the error over prefix and quotes. Otherwise emit `GLOB_OPEN` (mode P) and push the frame. The checks of `_string` apply too: after a `.` (`os.g"x"`), and joined to another string (extend `_joined_to_path` to `GLOB_CLOSE` and to a g-string, with decision 154's message). `_FORM` also finds a g prefix, so a field that holds one is scanned like one that holds a form (`f"{g'*'}"`).
  - `syntax/scan_u.py`: `scan_u_glob(state, frame)`. At the closer: an open bracket of the frame is the error `_ends_command` gives, then pop, emit `GLOB_CLOSE` (mode of the frame below), `state.touch(parent, Tok.PY_STR)` so that P reads what follows as after a string. A newline, or the end of a complete text: "unterminated g-string" from the opener, pop, the newline left to the frame below. Blank, `;`, `|`, `&`, `<`, `>`: the interim error, one per character run. `)`: "`)` inside a g-string", hint "quote or escape it". Anything else: `word_part(state, frame, pos, boundary=False)`, so `#` is text, `$NAME=` is no assignment, and a `"` or `'` that is not the closer, `$(…)`, `${ … }`, `@(…)` open their frames as in a word. A quote inside a g-string must close on its line (`x = g"it's*"` must not run to the end of the text, as `echo it's` does): handle `'` and `"` in `scan_u_glob`, or bound their frames by the line, and give "unterminated g-string"; rows for both quotes. The glued-prefix check of `_text` takes the g prefixes and the `f` forms, with decision 154's hints.
  - `syntax/scanner.py`: the handler in `_HANDLERS`, the frame in the docstring's list. Readers of the stack (`ScanState.mode_of`, `closes_form`, `form_below`, `paren_closes_below`, `bracket_closes_below`, `brace_closes_below`, `finish_u`, every `isinstance(…, UListFrame)`: `rg UListFrame src`): a `U_GLOB` frame is a wall (nothing inside it closes a frame below), its mode is U, and `finish_u` does not end it as a command. Check each with a row.
  - `syntax/nodes.py`: `GlobString(span, word: Word, paths: bool)`. `syntax/parser.py`: in the P-region loop, `Tok.GLOB_OPEN` → `pieces.hole(…)` of a `GlobString` whose parts are read with `_part` up to `GLOB_CLOSE`, braces parsed as in `_word`; an empty g-string is one empty quoted `Lit`, as `""`. The readers that ask whether the token before ends an atom take `GLOB_CLOSE` as a string's end (`parser` near `Tok.PATH_CLOSE`, `completion/analyze_p._FINISHED`, `completion/shadow._ATOM_TOKENS`): `g"*"[0]`, `g"*" + g"*.md"`.
  - `compiler/lower.py`, `hole`: `GlobString` → `self.u.glob(node)`. `compiler/lower_u.py`: `ULowering.glob`: `call(abi.GLOB, [self._part(p) for p in word.parts], [paths=True only for gp])`, never `_constant`.
  - Lowering cases, new `tests/cases/globs.xo` (header: "Glob strings (T26, decision 154)"). The shapes below follow today's `O.word` lowering of the same word (`--dump python` of `echo <word>`); confirm each once built:
    - `x = g"*.py"` and `x = g'*.py'` → `x = O.glob(('bare', '*.py'))`; `x = gp"*.py"` and `x = pg"*.py"` → `x = O.glob(('bare', '*.py'), paths=True)`.
    - `x = g"a"` → `x = O.glob(('bare', 'a'))` (no constant); `x = g""` → `x = O.glob(('lit', ''))`.
    - `x = g"$D/*.py"` and `x = g"${D}/*.py"` → `x = O.glob(('env', 'D'), ('bare', '/*.py'))`; `x = g'"$D"*'` → `x = O.glob(('env', 'D'), ('bare', '*'))`.
    - `x = g"{a,b}*"` → `x = O.glob(('brace', (('bare', 'a*'),), (('bare', 'b*'),)))`.
    - `x = g"'a b'*"` → `x = O.glob(('lit', 'a b'), ('bare', '*'))`; `x = g"a\ b*"` → `x = O.glob(('bare', 'a'), ('lit', ' '), ('bare', 'b*'))`; `x = g"~/x/*"` → `x = O.glob(('bare', '~/x/*'))`.
    - `x = g"@(d)/*.md"` → `x = O.glob(('value', d), ('bare', '/*.md'))`; `x = g"$(echo src)/*.py"` → `x = O.glob(('value', O.capture(lambda: O.run([O.cmd(['echo', 'src'])]))), ('bare', '/*.py'))`; `x = g"$(echo "a b")*"` (the inner quotes belong to `$(…)`).
    - `for f in g"*.py": print(f)`; `x = len(g"*") + 1`; `x = g"*"[0]`; `x = g"*.py" + g"*.md"`; `x = f"{g'*.py'}"`; `echo @(g"*.py")` (a list value in a word).
  - Error cases (`#? 1`): `x = fg"*"`, `x = gf"*"`, `x = gpf"*"`, `x = g"""a"""`, `x = g"a b"`, `x = g"a;b"`, `x = g"(a)"`, `x = g"{a"`, `x = g"*.py" "b"`, `x = "a" g"b"`, `x = g"a" g"b"`, `import os` then `x = os.g"a"`, `echo g"*.py"`, `g"*.py"` alone (a U statement: the "start the line with `@ `" hint). Not prefixes (Python's error, `#? 1`): `x = G"a"`, `x = gr"a"`, `x = gg"a"`.
  - Run cases in the same file, each starting with `touch a.py b.py c.md .h.py; mkdir d; touch d/e.py` (the e2e cwd is a temp dir):
    - `print(g"*.py")` → `['a.py', 'b.py']`; `print(gp"*.py")` → `[PosixPath('a.py'), PosixPath('b.py')]`.
    - `print(g"a.py", g"zz", g"*.zz")` → `['a.py'] [] []`; the same after `shopt -u failglob`.
    - `print(g"*.{md,py}")` → `['c.md', 'a.py', 'b.py']`; `print(g"**/*.py")` → `['a.py', 'b.py', 'd/e.py']`; after `shopt -s dotglob`, `print(g"*.py")` → `['.h.py', 'a.py', 'b.py']`.
    - `$D = "d"` then `print(g"$D/*")` → `['d/e.py']`; `print(g"'*.py'")` → `[]`; `print(g"$XOXO_NOT_SET/*")` → `#? 1`.
    - `touch ~/x1` then `print(g"~/x*" == [$HOME + "/x1"])` → `True`.
    - `echo @(g"*.py")` → `a.py b.py`; `for f in gp"*.py": print(f.stem)` → `a`, `b`.
  - Scanner rows (`tests/syntax/test_scanner_words.py`, or a new `test_scanner_globs.py`): the tokens and modes of `x = g"$D/*.{py,md}"` (`GLOB_OPEN` P, `VAR` U, `W_TEXT` U, `GLOB_CLOSE` P); `g"$(echo "a")*"` closes at the last quote; `g'"a b"*'` holds one double-quoted part; `g"a\"b"` holds a `W_ESC`; `${ echo @(g"}") }`: the `}` inside the g-string is an unmatched closer, not the end of `${`; `x = g"*` then a newline: the error, and the next line scans as usual; `scan(…, stop=n)` inside `g"sr` leaves the `U_GLOB` frame open. `GLUED_GLOB_PREFIXES` (`'echo g"x"'`, `"echo gp'x'"`, `'echo pg"x"'`, `'echo fg"x"'`) with their hint.
- **Done**: the cases and rows pass; the rule-1, statement-start and scan-cache properties pass with seeds 1–6; `-m perf` passes (the scanner is budgeted); ruff, mypy, the suite.
- **Files**: `src/xoxo/syntax/{pylex,tokens,scan_p,scan_u,scanner,scan_state,nodes,parser}.py`, `src/xoxo/compiler/{lower,lower_u}.py`, `src/xoxo/completion/{analyze_p,shadow}.py` (the atom readers only), `tests/cases/globs.xo` (new), `tests/syntax/test_scanner_words.py` (or a new scanner file).

### T26.3 g-strings: highlighting and completion

- **Concern**: the highlighter and completion know nothing of `GLOB_OPEN`, `GLOB_CLOSE` and the `U_GLOB` frame.
- **Do**:
  - `syntax/highlight.py`: `GLOB_OPEN` and `GLOB_CLOSE` → `p.string`; the parts inside get the classes of an argument word (`u.word`, `u.variable`, `u.string`, `u.escape`, forms as in a word), never `u.command`: a `_List` with `cmd_pos=False` from `GLOB_OPEN` to `GLOB_CLOSE`. The LSP's semantic tokens follow the classes.
  - Completion inside a g-string: the context of an argument word of a command (paths, `$NAME`, `~`, braces as in a word), never a command name: `analyze._context` routes a `U_GLOB` frame there, and `analyze_u.read_command` takes `GLOB_OPEN` as the start of a command whose first word is an argument. After a closed g-string: `analyze_p._FORM_TYPES` gives `Typed(list)` for `GLOB_OPEN`, and `completion/shadow.py` makes it a primary whose placeholder is typed `list[str]`, or `list[Path]` for `gp` (closer `GLOB_CLOSE`).
  - Rows: `tests/syntax/test_highlight.py`: `x = g"$D/*.py"`, `x = gp"'a'*"`, `x = g"$(ls)*"`. Completion (where the path and jedi rows live): `x = g"sr⇥` (a dir `src`) gives `src/`; `x = g"$HO⇥` gives `$HOME`; `x = g"~/⇥` lists the home directory; `x = g"*".app⇥` gives `append`; `x = gp"*"[0].ste⇥` gives `stem`, or a note in the row if jedi cannot type a subscript of the placeholder.
- **Done**: the rows pass; `-m perf` passes (completion and the lexer are budgeted); ruff, mypy, the suite.
- **Files**: `src/xoxo/syntax/highlight.py`, `src/xoxo/completion/{analyze,analyze_u,analyze_p,shadow}.py`, `tests/syntax/test_highlight.py`, the completion tests.

### T26.4 g-strings: docs and decisions

- **Concern**: the user docs say nothing of g-strings, and decisions 14, 148 and 150 still say what decision 154 changes.
- **Do**:
  - `docs/language_reference.md`, The Python side: a subsection "Glob strings" after "Path strings": the prefixes and the refused ones; the content as a word (a link to Parts and Expansion, and the differences: every alternative a pattern, `[]` on no match whatever `failglob`, no URL exception, values literal); the interim on blanks; one quote, one line; the errors shared with p-strings; `list[str]`, `list[Path]`; examples (`for f in gp"src/**/*.py": print(f.stem)`, `if not g"*.lock": …`, `g"$D/*.{py,md}"`, `g"@(d)/*.py"`). In Words → Strings: the glued g prefix with its hint. In Not included: "backquote globs (write `g"…"`, Glob strings)".
  - `docs/language.md`, Globs: a short "In Python: g-strings" with two examples, linking the reference. `docs/glossary.md`: **g-string** (`g"*.py"`, `gp"…"`: a glob in P whose content is a word; a list, `[]` when nothing matches; in a word, an error).
  - `docs/differences_from_xonsh.toml`: the row "Regex / path globs" becomes xoxo's `g"…"`/`gp"…"` (a word's rules for `$` and `~`, `[]` on no match, no regex globs, no `f`, no search functions, backquotes reserved), `decisions = [154]`; the row "`r"…"`, `f"…"`, `p"…"` in a command" adds `g"…"` and its hint, `decisions = [14, 152, 154]`. Then `uv run python tools/gen_docs.py`.
  - `project/architecture/decisions.md`: in 14, the rule covers the g prefixes (`echo g"x"`, decision 154); in 148, after "backquote globs": "(`g"…"` instead: decision 154)"; in 150, "a `glob()` helper … for P" gets "(superseded by decision 154)". Decision 154 itself is written; correct it where the build differs.
- **Done**: `tests/test_docs.py` passes (generated files current); every example of the new subsection run once by hand (`uv run env HOME=… xoxo -c …`, a temp dir) gives what the page says.
- **Files**: `docs/{language_reference,language,glossary}.md`, `docs/differences_from_xonsh.toml` and its generated files, `project/architecture/decisions.md`.



### T27

after an openings such as $( @( etc followed by enter, the next line(s) should be indented)

ex:

echo @(
    2+2
)




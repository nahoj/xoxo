# xoxo: upcoming work

What comes next. A task's text is deleted once it is done, reviewed and its fixes are done: git keeps it. Wishes not yet planned: `backlog/nahoj.md` (the PO's) and `backlog/agent-proposed.md`. Why things are as they are: `architecture/decisions.md`. Lessons learned: `project/skills/`.

Citations: `ARCHITECTURE.md` is cited by its heading ("ARCHITECTURE.md, Latency budgets"), never by a number. Other jointly authoritative sources: `docs/language_reference.md`, the tests, the decisions and `runtime/semantics.py`.

## State

Unit T31 (aliases, terminal, prompt echo, LSP rename) planned below; T31.1–T31.8 built and reviewed; R1 fixed and checked; R2 (round 2 of the check) is left. The last closed milestone, T30: `git show eb12690:project/TASKS.md`.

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

## Aliases, terminal, prompt echo, LSP rename (T31)

The PO's six "To do" items of 2026-12-02 (their words: `git show a860320:project/TASKS.md`). Decisions 174–178 hold the choices; nothing waits for the PO. The tasks are independent; T31.3 comes after T31.2 (same module). Each is one session.

### [x] T31.1 A trailing blank chains as in bash

- **Concern**: decision 159's trailing blank is built but its chain is not bash's. `_chain` (`runtime/aliases.py`) skips a name already expanded in the command, and after expanding the next word it looks up the first word of that word's replacement instead of the word after it. Probed (`alias e='echo '; alias x='echo X '; alias ll='ls -l'`): xoxo `e e ll` prints `e ll`, `e x ll` prints `echo X ll`. bash 5:
  - `e e ll` → `echo ls -l`; `sudo sudo ll` (`alias sudo='sudo '`) runs `sudo sudo ls -l`
  - `e x ll` → `echo X ls -l`
  - `t ll` with `t='s '`, `s='echo S'` → `S ls -l`; `w ll` with `w='u f'`, `u='echo '`, `f='foo'` → `foo ll`
  - `v ll` with `v='u '`, `ls='ls --color'` → `ls --color -l` (`ls` expanded once)
  - `e s ll` with `s='echo S'` (no blank) → `echo S ll`
- **Do** (`runtime/aliases.py` only; decision 159 unchanged):
  - `_chain` walks words, not first words. At position `i` (start: the first argument), the word is expanded when it names a `TextAlias` of kind `command`, not `open`, whose one command has no redirection and no `NAME=value` (today's test), and is not in ``blocked`` (`RUNNING` and the alias whose body is being built: not the names expanded earlier in the command). Its words (`build([])`) replace it; their first word is expanded again the same way with that name blocked (bash's rule inside a replacement). The walk goes on to the word right after the replacement only if the replacing alias chains: its text ends in a blank, or its text is that first word alone and the alias it named chains. Otherwise it stops.
  - Each word is chained once. `_expand` takes `done: int` (default 0): how many words at the end of the command went through a chain already. An alias that chains runs `_chain` on its arguments, then expands its built command with `done=len(args)`; `_chain` stops before those `done` words. (So `v ll` above expands `ll` and `ls` once, and `w ll` still expands `f` after `u`.)
  - `_count` still counts every expansion (100 at most).
- **Done**: `tests/runtime/test_aliases.py`: one row per bash probe above (fake lookup, as the three trailing-blank tests); the existing rows pass. `tests/cases/aliases.xo`: `e e ll`, `e x ll` and `t ll` with `echo` aliases and their outputs. `docs/language_reference.md`, Aliases: the trailing-blank sentence gains "and so on (`sudo sudo ll`)".

### [x] T31.2 Completion of an alias's arguments

- **Concern**: `ll -⇥` asks carapace about `ll`, which it does not know (`routes.arg_route`: "an alias is routed as itself"). Backlog item "expanding a command alias for carapace". Decision 174.
- **Do**:
  - `completion/sources.py`: `Sources.alias_text(name) -> str | None`: the text of a string or list alias, None for a function alias, a builtin and a name that is no alias. `interpreter/sources.py`: `backend.alias(name)`, its `.text` when a `TextAlias`. `lsp/sources.py`: None (the editor has no rc). `tests/fakes.py` `FakeSources`: from a dict given to its constructor (default empty).
  - `completion/aliases.py` (new; docstring: decision 174, nothing runs): `expand(ctx: CmdArg, sources: Sources) -> CmdArg`. Its own `Analyzer()` (no scan cache); the analysis of a text kept in an `lru_cache(64)` keyed by the text.
    - `words(text)`: analyze `text + " "` at its end. `CmdArg`: its `argv` without the last (empty) word: the last command's words. `CmdName` (an open text, `cd .. &&`): `()`, and the user's words are the command. Anything else (`ls >`): None, the alias is not expanded.
    - Command position: while `argv[0].value` names an alias with a text and was not expanded yet in this call: `argv = words(text) + argv[1:]`. Stop when `argv` would keep only the word being typed (it is then a command name: out of scope, return `ctx`), or after 100 steps.
    - Chain: if the text of the last alias expanded at the command position ends in a space or tab, the word after the alias's words (when it is not the word being typed) is expanded the same way, spliced at its place, and so on while the replacing text ends in a blank (T31.1's rule, over `Word`s; the names already expanded may be expanded again there).
    - Return `dataclasses.replace(ctx, argv=argv)`; `prefix`, `span` and the typed word are unchanged.
  - `completion/engine.py` `_complete`: a `CmdArg` goes through `aliases.expand` before `route`. `routes.py`'s docstring: an alias's arguments are routed by what it expands to (`completion.aliases`).
- **Done**: a table in `tests/completion/test_aliases.py` (aliases, buffer, the `argv` values `expand` gives):
  - `ll -` with `ll='ls -l'` → `ls -l -`; `ls -` with `ls='ls --color=auto'` → `ls --color=auto -`
  - `sudo ll ` with `sudo='sudo '` → `sudo ls -l `; with `s='sudo'`, `s ll ` → `sudo ll `
  - `g ` with `g='git log | less'` → `less `; `up ls -` with `up='cd .. &&'` → `ls -`; `up ` → unchanged
  - `e ` with `e='echo $HOME'` → `echo` and a word whose value is None (carapace then gives its marker)
  - a function alias, and `x='ls >'` → unchanged
  - in `test_routes.py`: `c ` with `c='cd'` routes to the directories. `docs/interactive.md`, "What each position offers": the argument line adds "an alias's arguments as those of what it expands to (`ll -⇥` as `ls -l -⇥`)". `-m perf` passes.

### [x] T31.3 Completion inside `alias NAME='TEXT`

- **Concern**: `alias ll='ls --col⇥` completes paths for `ll=ls --col`. Decision 174.
- **Do**:
  - `completion/aliases.py`: `inner(ctx: CmdArg, text: str) -> tuple[str, int] | None`: the alias text typed so far and its offset in the buffer, when `argv[0].value == "alias"`, the word is the second or later, `ctx.value_start > 0`, `ctx.quote` is `'` or `"`, `ctx.brace_head is None`, not `ctx.glob`, and the buffer reads the text with no escape: `start = ctx.span.end - len(t)` with `t = ctx.prefix[ctx.value_start:]`, `text[start:ctx.span.end] == t` and `text[start - 1] == ctx.quote`. Else None (`"ls $HOME/` keeps today's paths).
  - `engine._complete`: when `inner` gives `(t, start)`, complete `t` as a buffer of its own (a fresh `Analyzer`, not the shared cache: the same steps, T31.2 included), then shift each item's `start` and `end` by `start`, escape its text for the quote (`'…'`: `'` → `'\''`; `"…"`: a backslash before `\`, `"`, `$`, `` ` ``) and drop one trailing space. Its markers are kept.
- **Done**: rows in `tests/completion/test_engine.py` (fake carapace and sources): `alias ll='ls -` gives `ls`'s options with no trailing space; `alias ll='gi` gives `git`; `alias x='cd .. && l` gives commands; `alias ll="ls -` as `'…'`; a file `it's` in `'…'` is inserted escaped; `alias ll="ls $HOME/` is completed as today. `docs/interactive.md`: one sentence and the example `alias ll='ls --col⇥`. `-m perf` passes.

### [x] T31.4 The terminal through `/dev/tty`

- **Concern**: xonsh gives the terminal with `tcsetpgrp(FD_STDERR, …)` (`xonsh.procs.jobs.give_terminal_to`, called as `xj.give_terminal_to` from `procs/pipelines.py` and by name in `jobs.py`). In `$(… |-e)` or `![… |-e]` fd 2 is the capture's file, the call fails with ENOTTY, which xonsh ignores: `![bash -ic 'echo hi' |-e]` ends with status 148 (bash stops itself), as does a `source-bash` function or `;` alias in such a capture (decision 145). Decision 175.
- **Do**: in the seam, beside the other job glue (`runtime/xonsh_jobtable.py`), `install_terminal_fd()` called by `XonshBackend.setup_interactive` after `_setup_controlling_terminal()`: open `/dev/tty` (`O_RDWR | O_NOCTTY | O_CLOEXEC`); on `OSError`, `os.dup(2)` when `os.isatty(2)`; else return and leave xonsh's function. Then set `xonsh.procs.jobs.give_terminal_to` to xoxo's copy of xonsh's POSIX body (same signals blocked, same errnos 22, 25, 13 and `ProcessLookupError` giving False) on that fd. The fd stays open for the process. A comment says why (decision 175).
- **Done**: `tests/e2e/test_pty.py`: `print(![bash -ic 'echo hi' |-e].returncode)` prints `hi` then `0` (148 before; check the row fails without the change), and `x = $(bash -ic 'exit 3' |-e)` gives a `CommandError` with status 3, not 148. The full suite passes.

### [x] T31.5 A capture inside a threaded function alias is an error

- **Concern**: in xonsh's thread (a function alias in a pipeline, `!(…)` or `&`: decision 137) xoxo's descriptor swap (`runtime.streams.destination`) is process-wide and races with the pipeline, and xonsh tees the thread's commands to the stage's stream. Probed: with `def _g(args): x = $(echo hi); print("got", repr(x))`, `$(g | tr a-z A-Z)` gives `"HI\nGOT ''"`; with `def _h(args): $ { echo seen; } > /dev/null; print("kept")`, 20 runs of `$(h | tr a-z A-Z)` gave `'SEEN\nKEPT'` 13 times and `''` 7. `docs/language_reference.md` ("The commands it runs inherit the shell's streams, not the stage's") disagrees with the probe: they reach the stage's stdout. Decision 176.
- **Do**:
  - `runtime/aliases.py`: `THREADED: ContextVar[str | None]` (default None), the name of the function alias running in xonsh's thread.
  - `runtime/xonsh_aliases.py` `_Guarded`: set it around the call of the function, reset after (token). The main-thread call of decision 137 (`FunctionAlias.call`) does not set it.
  - `runtime/streams.py` `destination`: when `redirects` is not empty and `THREADED.get()` is set, raise `AliasError` before any `dup`: "NAME runs in a thread (a stage of a pipeline, `!(…)` or `&`): it cannot capture or redirect a group", then "hint: run it alone: `$(NAME …) |$ …`". `_Guarded` reports it as any exception (status 1).
- **Done**: `tests/cases/aliases.xo` (or an interpreter table if the case format cannot define functions): `h | tr a-z A-Z` and `g | tr a-z A-Z` above give status 1 and the message on stderr; a function alias that runs `$[echo x]` in a pipeline too; one that runs `echo x > /dev/null` then `print("kept")` in a pipeline gives `KEPT`; `$(g) |$ tr a-z A-Z` gives `GOT 'HI'`. `docs/language_reference.md`, Function aliases: the wrong sentence becomes "The commands it runs write to the stage's streams. A capture or a redirected group inside it is an error: run it alone (`$(f a) |$ tr a-z A-Z`)." `docs/differences_from_xonsh.toml`, row "function aliases": the same in `xoxo`, `decisions = [137, 176]`; run `tools/gen_docs.py`.

### [x] T31.6 No echo while the prompt is computed

- **Concern**: held Enter under Starship gives blank lines among prompts: between two prompts the terminal is in cooked mode, so the kernel echoes each Enter typed while the next prompt is computed (about 100 ms with Starship). Judged clean and bounded (decision 177): only the REPL's prompt computation changes; the PO's "repeat the last prompt" was not built (Enter would no longer refresh the prompt).
- **Do**: `repl/loop.py`: a context manager `_no_echo()`: when `sys.stdin.isatty()`, `termios.tcgetattr(0)`, clear `ECHO` in the local flags, `tcsetattr(0, TCSANOW, …)` (never `TCSAFLUSH`: it drops typeahead); restore the saved attributes with `TCSANOW` at exit, also on an exception; a `termios.error` or `OSError` makes it a no-op. In `_read`, `_refresh_known()`, `prompt_text(…)` and `right_prompt_text(…)` run under it, and the attributes are restored before `self.prompt.prompt(…)` (prompt_toolkit restores at its exit the attributes it found: entered with ECHO off, commands would run without echo). Nothing else runs under it.
- **Done**: `tests/e2e/test_pty.py`: an rc with `def _p(): time.sleep(0.3); return "P> "` and `config.prompt = _p`; after the first prompt, five `\r` in one write; once quiet, the screen shows six `P> ` lines and no blank line between them (check the row fails without the change). `docs/interactive.md`: one sentence: keys typed while the prompt is computed are not echoed; the next prompt reads them.

### [x] T31.7 Rename in the language server

- **Concern**: no `textDocument/rename`. Backlog: "Language server", rename. Decision 178.
- **Do**:
  - `lsp/python.py`: `rename_spans(shadow, offset, path) -> list[Span] | str`: the source spans to rewrite, or why not. Name at the offset (`_name_at`; none: "no Python name here"). In one jedi job: `script.goto(line, column, follow_imports=False)`; refused when it gives nothing, or a name not in this file (`_is_this_file`: "`x` is defined in another file"; builtins included), or a definition inside an import statement (from `ast.parse(shadow.text)`: the definition's shadow offset inside an `ast.Import` or `ast.ImportFrom`: "`x` comes from an import"). Then `get_references(line, column, scope="file", include_builtins=False)`, each through `_place`; refused when one is not `Here` or its source text is not the name ("a use of `x` is not plain text here"). The spans sorted, without duplicates.
  - `lsp/server.py`: `TEXT_DOCUMENT_PREPARE_RENAME`: the range of the name under the cursor when `rename_spans` gives spans (the one that holds the offset), else None. `TEXT_DOCUMENT_RENAME` with `RenameOptions(prepare_provider=True)`: a new name that is not `str.isidentifier()` or is `keyword.iskeyword` raises `JsonRpcInvalidParams` with the reason; a refusal raises `JsonRpcInvalidRequest` (pygls's `exceptions`) with it; else `WorkspaceEdit(changes={uri: [TextEdit(range, new_name), …]})`. Both `@server.thread()`, no shadow: None.
- **Done**: `tests/lsp/test_python.py` table (file, cursor, spans or reason): a variable used in `@(…)`, a function and its calls, a parameter, a class attribute; refused: `import os` (`os`), `from m import x` (`x`), `print`, a cursor on a command word. `tests/e2e/test_lsp.py`: one prepareRename and one rename round trip, and an invalid new name. `docs/xoxo-lsp.md`, "What it does": "Rename: a Python name the file defines, in this file only; not a name from an import or another file." `jedi: false` lists rename too.

### [x] T31.8 The real carapace and atuin rows run under a temp HOME

- **Concern**: 4 rows fail on this host, in and out of the sandbox: `tests/completion/test_carapace.py::test_real_*` (3) and `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status`. `carapace` and `atuin` are mise shims; under the tests' temp HOME mise tries to install them and they answer nothing.
- **Do**: resolve the binary once, before HOME changes: `mise which NAME` when `shutil.which(NAME)` is a mise shim (a symlink to `mise`), else as is; one helper in `tests/`, used by `REAL` and by the atuin row. `tools/test.py`: mount what the resolved binary needs, if the sandbox hides it.
- **Done**: the 4 rows pass with `.venv/bin/python tools/test.py` and with a bare pytest; a skip (not a failure) when the tool is missing. Delete the "Baseline failures" line of `project/STATUS.md`.

### Review fixes

- [x] R1 The runtime chain inside an argument's replacement, as bash and completion
  - What: `_replacement` (`runtime/aliases.py`) expands only the first word of an argument's replacement; when that word's alias chains, the words after it in the replacement are not reached. With `alias e='echo ' w='u f' u='echo ' f=foo x='echo X ' y='x x' ll='ls -l'`, xoxo runs `e w ll` as `echo echo f ll` and `e y ll` as `echo echo X x ll`; bash 5 prints `foo ll` and `X echo X ls -l` (argv `echo echo foo ll`, `echo echo X echo X ls -l`), and `completion.aliases.expand` already gives bash's words. bash's rule is a token stream: after a word replaced by an alias's text, the next word read is looked up when the previous one ended a text that ends in a blank; an alias's name is blocked only while its own text is being read.
  - Where: `_chain`/`_replacement` only (decision 159 and T31.1's rows unchanged). One way: `_chain` walks a list of pending words, each tagged with the names whose text it comes from; a replaced word's words are pushed in its place with that name added, the first one looked up, the next ones looked up when the word before them ended a text that ends in a blank.
  - Done: the two rows above in `CHAIN_ROWS` (`tests/runtime/test_aliases.py`) with bash's argv, and the same two buffers in `tests/completion/test_aliases.py` (they pass today: they keep the two homes aligned); all existing rows pass; `tests/cases/aliases.xo` unchanged.
- [x] R2 Held Enter is still echoed in the gap before prompt_toolkit's raw mode
  - What: `tests/e2e/test_pty.py::test_enter_typed_while_the_prompt_is_computed_is_not_echoed` failed once in the full 3.13 run (`.venv-py313`, `-n auto`: a bare `\r\n` after the first prompt), passed alone 3 times and in its file. A real gap behind it: `_read` (`repl/loop.py`) restores ECHO when `_no_echo` exits, and prompt_toolkit enters raw mode only later (`Application.run_async`: session setup, `pre_run`, then `input.raw_mode()`); an Enter typed in between is echoed, and load widens it.
  - One way: keep ECHO off until `pre_run` and restore it there (chained before `self._warm_up`): `raw_mode()` reads the attributes it restores at exit after `pre_run`, so prompt_toolkit still finds and restores ECHO on (commands and `run_in_terminal` bindings keep echo). Decision 177's "restored before `prompt(…)`" becomes "restored in its `pre_run`" (the code's docstring; no new decision unless the fixer changes more). The gap after prompt_toolkit's exit (an empty line: job notices, `sync_pwd`) stays out of scope.
  - Done: the row passes 20 times in a loop with a full `-n auto` run beside it (Conventions, Flaky tests), on 3.14 and once on 3.13.

## to Write and implement

- J'aimerais que la complétion de la commande cd, lorsque l'argument chemin commence par \, propose `\<parent>\`, puis `\<parent>\<grandparent>\`, etc. puis qu'à la l'exec ça se transforme en ../../../ .
  -  pour l'instant, ça peut être implémenté dans la commande cd built-in, mais à terme, j'aimerais que cette fonctionnalité soit séparée du cœur de xoxo, soit chargée de façon optionnelle par l'utilisateur.

- J'aimerais que `docs/differences_from_bash.md` mentionne aussi zsh. A priori aux mêmes endroits, colonne "bash and zsh", car zsh souvent identique à bash, mais à voir.

- A `help NAME` command (as in bash and fish): the documentation of what `which -a NAME` finds, by kind, as zsh's `run-help` does (`/usr/share/zsh/functions/Misc/run-help`).
  - String alias: its expansion, then the help of its target. Function alias: its docstring and `file:line`.
  - Builtin: its parser's `format_help()`, else its docstring. Not through `--help`, whose `SystemExit` ends the shell (backlog: "which --help exits the shell").
  - `$PATH`: `man`, else `NAME --help` in `$PAGER` with stdin closed.
  - Several definitions: one line for each shadowed one; a file reached twice (`/bin` and `/usr/bin`, `os.path.samefile`) counts once.
  - `help` alone: its usage, and `help(obj)` for Python objects (no clash: `help(x)` is Python, `help x` a command).
  - Later: Alt-h on the command under the cursor, the line kept (zsh's widget); subcommands, as zsh's `run-help-git` and `run-help-sudo` (`git commit` → `man git-commit`, `sudo rm` → `man rm`).

# xoxo architecture

Status: design for the MVP, 2026-11-16. Based on `SPEC.md` draft 0.4, the three studies in `notes` (spec review, completion study, Oils runtime study) and the experiments in §4. Updated after the M2 review: §5, §6.1, §7.1, §7.5, §7.6, §10.2, §10.5, §12, §13, §15, decisions 44–45. After the M3 review: §5.3, §6.4, §8, §9.4, §10.1–§10.3, §10.5, §10.6, §15, §19, decisions 28, 46–47. After the M4 review: §5.3, §10.5, §10.6, §12, §13, §14. After the M5 review: §5, §6.2, §7.3, §8, §9.2–§9.5, §10.1, §10.3, §11, §12, §13.6, decisions 5, 48–50. After the xonsh comparison (2026-11-17, `XONSH.md`): §6.4, §7.5, decisions 51–52; after its round 2 (decisions 53–61): §6–§10, §12, §18. After the M6 review (2026-11-18): §5.1, §5.3, §6.4, §7.3, §7.4, §8, §9.2, §9.4, §9.5, §10.1, §10.3, §10.4, §10.6, §12, §13.1, §13.3, §14, §15, decisions 62–70. After the M7 review (2026-11-18, MVP complete; post-MVP M8 designed): §5, §10.5, §10.6, §12 (new §12.1 highlighting), §13.1, §13.3, §13.5, §13.6, §13.8, §13.9 (new, jedi), §14, §15, §16, §18, §19, §20, decisions 72–87. After the M8 review (2026-11-18): §12.1 (the window per statement, the colours' contrast), §13.8 (F4, F6 during the warm-up, F2 after it, F8 for a long statement), §13.9 (frozen modules, the import guard, memory and GC), §17 (decisions 74, 75, 84, 85 updated; 88–90 new), §18, §19, §20. After T9.1 (2026-11-18, M9 designed: one-line nested blocks, `notes`): §5.1, §5.3, §6.2, §7.2–§7.4, §7.6, §8 (new §8.1), §9.1, §9.2, §9.5, §9.6, §11, §12, §12.1, §13.1, §13.9, §15, §17 (38 updated, 91–96 new), §18, §19, §20. After the M9 review (2026-11-18, M9 accepted with fixes T10.0a–c): §5.3 (the `syntax.nesting` and `syntax.highlight` rows), §7.3 (`@ ` before a compound header), §8.1 (the order of the plan's error and the parser's), §12 (^C before `main`), §13.8 (`-m perf` after M9), §13.9 (names bound inside a header's comprehension or lambda), §17 (decisions 68, 91, 96 updated), §18, §20. After the M10 review (2026-11-18, M10 accepted; the review fixed its findings itself): §5.1 (`__main__.py`), §7.3 (`@ ` before a header built; `match` and `case` need a subject), §8.1 (the order of errors built; the scanner's come first), §12 (^C before `main` built and measured; Python's own start), §12.1 (soft keywords after `@ `), §16 (the entry point), §17 (decisions 68, 91 updated), §18, §20. After the direction session that followed M10 (2026-11-18, M11 planned from the PO's notes of that day, `notes`; M12 outlined): §7.3 (rule 3: `@if`), §9.5 (a bare `$(…)`), §10.5 (`define_source`, `runtime_builtins`), §12 (Enter, history keys, one candidate, `source`), §13.4–§13.6 (smart case through carapace, xonsh's builtins), §17 (84 answered, 86 and 56 updated, 92–93 to be revisited by T12.1, 97–100 new), §18, §20. Each planned change says "(T11.n, planned)" until its task builds it. After the M11 review (2026-11-18, M11 accepted with fixes T12.0a–b): §5.2 (the package module), §7.3 (`@if` after a colon or a `;`), §10.6 and §19 (xonsh reaps a pipeline's last process twice: its status can read 0, T12.0a), §12 ("Continuation": `cd my⇥⏎` with a quoted directory still continues the quote), §13.6 (a quote that Tab opened is closed after a directory: T12.0b), §17 (98 built, 101 new), §18, §20. After T12.1 (2026-11-19, M12 designed: clause lines in Python's columns, `notes`): §5.1, §5.3, §6.2 (`Nest` without depth, `Reindent` for `Shift`), §7.3 (a clause after a statement; clause words in a nested command), §8.1 (rewritten: one stack, columns), §9.2, §11, §12, §13.9, §17 (92, 93, 95 rewritten; 102–105 new), §18, §19. Each change said "(T12.n, planned)" until built; all of M12 is built (T12.5). After the M12 review (2026-11-19, M12 accepted; one test fix, T13.0a): §12 ("Continuation": the M9 sentence on the next line's indentation marked as replaced by T12.4), §18, §20 (the shadow's copy of the clause rule; one ⏎ after a clause line). After the M13 review (2026-11-19, M13 accepted; two test fixes, T14.0a–b): §17 (106 built), §18, §20 (two notes on the docs). Direction session after the M13 review (2026-11-19, M14 planned): §11 ("Bash forms", planned), §18, §20 (bash's compound syntax and `$((…))` taken by M14). After the M14 review (2026-11-19, M14 accepted; fixes T15.0a–e): §11 ("Bash forms": what is left, two lines and arithmetic with blanks), §18, §20 (the lost-^C window closed by T14.0a; `$((x * 2))`). After the comparison with OSH (2026-11-20, `notes`, T15.4): §10.5 (`Proc.not_found_name`), §10.6 (`command`), §11 ("Bash forms": `$((`, extended globs, T15.0b dropped), §17 (110–114). T15.5 (2026-11-20, the builtins in one place): §5.1, §5.2, §5.3, §10.6, §17 (115). After the M15 review (2026-11-21, M15 accepted; fixes T16.0a–c): §11 ("Bash forms": a lone `for`/`while` header, T16.0c), §13.10 (insertion from the alternative's start accepted; a dotted literal group, T16.0a), §17 (109 settled), §18, §20. T16.1 (2026-11-22, `@.`): §5.2, §5.3, §6.1, §6.2, §7.3, §7.4, §9.2, §10.7, §13.5, §17 (119). After the M16 review (2026-11-22, M16 accepted; fixes T17.0a–g): §7.3 (`@.` alone while typing), §7.4 (`match`/`case`, T17.0a), §10.7 (deviations accepted; the proxy, the `KeyError` and the properties, T17.0b–d), §17 (119), §18, §20. After the M17 review (2026-11-22, M17 accepted; fixes T18.0a–b): §7.3 (a `;` after a header colon keeps the whole list refused), §12 ("Continuation": Alt+Enter during ^R), §18, §20. T18.1 (2026-11-22, decision 120): §5.1, §5.3, §12 ("History"), §12.2, §17 (106, 117, 120). After the M18 review (2026-11-22, M18 accepted; fixes T19.0a–d): §12.2 (the events xonsh's runtime still fires; `on_postcommand`'s text and `exit`), §17 (120), §18, §20. After the review of T19.0a–d (2026-11-22; M19 stays open for the PO's T19.1; fix T20.0a): §9.5 (the effect rule's hint for a command in a block that is not valid Python, planned), §13.10 (a one-element sequence is an expansion), §20. T19.1 (2026-11-22, decision 121): §5.1–§5.3, §12, §13.7, §16 (pre-commit, decision 122), §17 (121, 122). After the M19 review (2026-11-22, M19 accepted; the review fixed its stale names itself, no fix task): §12.2 (`repl`, not "the shell layer"), §18, §20. T20.1 (2026-11-22, M20 designed: the language server, `notes/2026-11-22_language-server-design.md`): §5.1–§5.3, §13.8 (L1, L1b, L2), §16, §17 (123–132), §20, new §21. T20.2–T20.6 (2026-11-22, M20 built): §5.1–§5.3, §13.8, §16, §17 (133), §21. The PO (2026-11-22, after T20.6): pygls a normal dependency (no `lsp` extra), `-` a trigger character, the user's pages `docs/xoxo-lsp.md` and `docs/editors/`: §16, §21. After the M20 review (2026-11-22, M20 accepted; fixes T21.0a–c): §13.9 (a truncated parse cache, planned), §14, §17 (123–125, 127, 131, 132), §20, §21 ("Diagnostics": the compile error kept while it lies before the edit, and a check that raises, planned). T21.D (2026-11-22, the aliases, wcmatch and `)` in `![` designed, decisions 135–140): §5, §7.5, §10.1, §10.2, §10.5, §10.6, §10.8 (new), §14, §18. T21.1–T21.7 (2026-11-23, M21 built): §5.3, §7.5, §10.2, §10.8, §16 (decision 141). After the M21 review (2026-11-23, M21 accepted; fixes T22.0a–e): §10.6 (a background function alias's output, T22.0e), §10.8 (blocked names reach the backend unaliased, a replaced builtin, `which`, `|`, planned), §17 (142), §18, §20. After the M22 review (2026-11-23, M22 accepted: T22.0a–e, T21.10, T21.11; fixes T23.0a–c): §10.4, §10.6 (`sync_pwd` also when `$PWD` is read and before a command starts, planned), §17 (139 and 141 confirmed by the PO; 143, 144 new), §18, §20.

This document is the input for the build plan. It fixes the module layout, the data structures, the seams and the interim answers to the spec's open questions (§17). Where it deviates from the spec, the deviation is listed in §17 with a "confirm" flag.

Reading guide: §1–§3 give the shape of the system; §5 is the module map; §6–§12 the compiler, runtime and REPL in detail (§12.1 highlighting, M8); §13 completion (§13.9 Python inference with jedi, M8); §15–§16 tests and tooling; §17 decisions; §18 MVP scope and what came after; §19 risks; §20 future; §21 the language server (M20).


## 1. Principles

1. **One scanner, two consumers.** The pushdown scanner in `xoxo.syntax` is the single source of truth for modes. The compiler and completion both use it, so they cannot disagree (the main cause of xonsh's unpredictable completion).
2. **Python parses Python.** P text is never parsed by xoxo. Each P region is rewritten by token substitution and handed to the running interpreter's `ast.parse` (spec review, Appendix A; verified in E5). xoxo parses only U syntax.
3. **One seam to xonsh.** Only `xoxo/runtime/xonsh_backend.py` imports `xonsh`. It implements a small `Backend` protocol (§10.5) that takes fully expanded argv lists and redirections to paths, and returns exit statuses. Word expansion, captures, stdin values, the current destination and subshells are xoxo's own pure-Python code, so what xoxo needs from xonsh stays small and visible.
4. **xonsh is a library, not the front end.** xoxo does not replace `XSH.execer`, does not reuse `PromptToolkitShell`, and does not use xonsh's completer chain. It uses xonsh's process pipeline, environment, aliases and builtins (`cd`, `exit`, `jobs`, `fg`, …), job table and commands cache.
5. **Unimplemented means error, not "something else".** A construct of the spec that the MVP does not implement is a compile error ("not implemented yet"), never a silent different reading. Adding it later then changes no working program.
6. **Completion latency is a requirement.** Budgets (§13.8) are tested in CI. Execution speed is not optimized: little development effort and no code complexity go into it, but an easy win is still taken (the PO, 2026-11-23; decision 145: a file of `alias` lines through `source-xoxo` ran at half the speed of `source-bash`). Shell start-up time matters to an extent.


## 2. Overview and data flow

### 2.1 Execution

```
source text ──▶ scanner ──────────▶ tokens + frame stack ──▶ parser ──▶ xoxo AST
 (SourceFile)   (modes, §7)                                  (§8)      Program
                                                                          │
                                                                          ▼
                                    lowering (§9): for each P region:
                                      rewrite P text (holes, sentinels) ──▶ ast.parse
                                      ──▶ substitute holes with lowered U nodes
                                      ──▶ value pipes, `it`, lists, checks, display
                                      ──▶ remap positions to the xoxo source
                                                                          │
                                                                          ▼
                                    Python ast.Module ──▶ compile() ──▶ exec(code, ns)
                                                                          │
                     generated code calls  __xoxo__.run / capture / …  (Ops, §10.1)
                                                                          │
                     word expansion, temp files, fd swaps (pure Python)   ▼
                                    Backend.start(commands) ──▶ xonsh run_subproc
```

### 2.2 Completion

```
text before cursor ──▶ scanner (same code, stops at cursor) ──▶ frame stack + last token
        ──▶ analyze() ──▶ typed Context (CmdName, CmdArg, Redir, EnvVar, Py, …)
        ──▶ ROUTES[type(context)] ──▶ providers (one fixed set per kind)
        ──▶ rank (total, documented key) ──▶ quote/insert (xoxo rules) ──▶ ptk menu
   runs in ptk's completion thread; external providers have a hard timeout
```

### 2.3 Processes and threads

One process, one thread for execution (the REPL loop calls `exec`). prompt_toolkit's completion runs on its own worker thread. xonsh may start reader threads and `ProcProxyThread`s for callable aliases internally. Background jobs are child processes in xonsh's job table; there is no background Python evaluation in the MVP (§17, R1).


## 3. Key decisions at a glance

- Bypass `Execer`; compile to Python AST ourselves; call `xonsh.procs.specs.run_subproc(cmds, captured="hiddenobject", envs=…)` only (E1, E2).
- All stream wiring (captures, stdin values, `2>` over every command) is done with redirections to temporary file paths; xonsh's own capture modes are never used (E2).
- The current destination is a swap of file descriptors 0/1/2 (`os.dup2`) for the dynamic extent, not a `ContextVar` plus `sys.stdout` proxy (E4).
- Own prompt_toolkit REPL; xonsh's terminal setup and job control are reused (E6, E8).
- The supported Pythons (decision 6) all have PEP 701, so the scanner's PEP 701 f-string lexing and `ast.parse` agree.
- Failure rules (OPEN-8), `&&`/`||` operands (OPEN-I/J), `&` (R1) follow the spec review's recommendations; see §17.


## 4. Experiments

All in `scratchpad/arch/` (not kept), with `xonsh[ptk]==0.25.0` from PyPI in a uv venv on Python 3.14.4, `XONSH_CONFIG_DIR`/`XONSH_DATA_DIR` pointed at the scratchpad, no rc file.

**Version check.** The `xonsh` on PATH (`~/.local/xonsh-env`, Python 3.11) is an editable install of the checkout `../xonsh` at `b3c9e1e3` = `0.25.0-12-g…`. Against PyPI 0.25.0, the only difference in modules xoxo touches is in `procs/specs.py`, and it is Windows-only (`.bat`/`.cmd` handling). `pipelines.py`, `built_ins.py`, `environ.py`, `dirstack.py` and the ptk shell are identical.

| # | Tried | Result |
|---|---|---|
| E1 | `XSH.load(execer=Execer())` headless, then `run_subproc` directly with hand-built `cmds` | Works. Boot ≈ 0.4 s warm. `captured="hiddenobject"` returns a `HiddenCommandPipeline`; the uncaptured last command inherits fd 1. `.pipestatus` gives every status (`[2, 0, 5]`), `.returncode` the last. A word `">"` inside argv stays an argument (rule 4 holds). `envs=[{…}]` sets per-command env. `("2>&1",)` on the left command gives `\|&`. Command not found: xonsh prints its message, `cp.proc is None`, `returncode == 1`. About 28 ms per `/bin/true` (noted, not optimized). |
| E2 | Captures and stdin through redirect tuples | Redirect tuples with **int fds break** xonsh's threadable predictor (`predict_shell` reads argv, which includes the flattened tuples). With **file paths** everything works: `("2>>", tmp)` on every command collects stderr of the whole pipeline, `(">", tmp)` on the last command captures stdout, `("<", tmp)` gives stdin from a value, `("<", "/dev/fd/N")` streams from a pipe with a writer thread. No fd leaks. A Python callable is accepted as a pipeline stage. `"&"` as last element starts a background job in xonsh's job table; `.end()` waits. |
| E4 | Current destination as an fd-1 swap (`os.dup2` of a temp file) around: two uncaptured pipelines, `print`, a callable alias alone and in a pipeline, `os.system` | All output lands in the buffer, then the terminal is restored. Ordering is wrong unless Python's buffered `sys.stdout` is flushed **before each pipeline start** and at the swap boundaries. |
| E5 | Appendix A pipeline: rewrite P text (U holes → names, `\|>` → `\| sentinel \|`, `.m` → `it.m`), `ast.parse`, NodeTransformer for pipes, remap every node's `(lineno, col_offset)` (UTF-8 byte columns) through an offset map, register the source in `linecache`, `compile`, `exec` | Works. A `NameError` in `x = $(ls -la \|> .splitlines()) \|> len \|> it * 2 + undefined_é` shows the **xoxo source line with the caret under `undefined_é`**. Python's own `SyntaxError` carries rewritten-text positions and must be mapped the same way. |
| E6 | Own `PromptSession(multiline=True)` with an Enter binding that asks a `status(text)` function, and `complete_in_thread=True`, driven with `create_pipe_input` | Continuation works (`ls \|⏎ grep (a⏎ b)` is one input). The completer runs on a worker thread; Tab inserts its single candidate (`gz` → `gzip`). |
| E7 | xonsh builtins through `run_subproc`; subshell snapshot/restore | `cd` changes `os.getcwd()` and `$PWD`; children see it. `XSH.env` is not `os.environ` (`UPDATE_OS_ENVIRON` off); children get `XSH.env`'s detyped values. `exit 3` sets `XSH.exit` and `run_subproc` raises `SystemExit(3)`. Snapshot of cwd, env and `DIRSTACK`, then restore, works. `Env` has public `swap`, `get_detyped`, `detype`, `get_docs`, and iterates its keys. |
| E8 | Real terminal (agent-tui): minimal ptk loop + `run_subproc`, after `xonsh.main._setup_controlling_terminal()`, `ignore_sigtstp()`, `$XONSH_INTERACTIVE = True` | `sleep 20` + ^C: child killed, `returncode -2`, REPL survives. `cat` reads the terminal. `sleep 30` + ^Z: stopped; `jobs` lists it; `fg` resumes it. `less` works full screen and returns. |
| E9 | Scanner speed in pure Python on 2 kB of mixed U/P text | Char loop with a mode stack: 0.16 ms median, 0.20 ms p99. Regex-per-mode token loop: 0.39 ms / 0.52 ms. Both fit the 1 ms budget at this level of detail; the real scanner must be benchmarked (§13.8). |
| E10 | Completion data from xonsh | `commands_cache.all_commands`: dict of 5266 names, 17 ms cold, 1.9 ms warm. `carapace git export git ch`: 40 ms, JSON with `values`, `messages`, `nospace`. `carapace --list` prints JSON keyed by completer name. |

Conclusion: no key assumption failed. Two constraints came out of it: redirect targets must be paths (E2), and `sys.stdout` must be flushed before each pipeline (E4).


## 5. Code layout

### 5.1 Tree

```
xoxo/
├── pyproject.toml            uv project, hatchling backend, PEP 735 groups (§16)
├── uv.lock
├── .pre-commit-config.yaml   ruff, ruff-format, mypy through `uv run` (decision 122)
├── .github/workflows/test.yml
├── README.md                 short usage
├── ARCHITECTURE.md
├── SPEC.md
├── NOTES/
├── docs/                     the user's documentation, tagged by origin (M13, §16.1)
├── tools/gen_docs.py         docs/differences_from_xonsh.g.md, docs/differences_from_xonsh.g.html, the pending list (M13)
├── src/xoxo/
│   ├── __init__.py           __version__
│   ├── __main__.py           python -m xoxo and the console script (`run`)
│   ├── cli.py                argument parsing, entry point
│   ├── config.py             user settings object (prompt, history path, timeouts)
│   ├── syntax/               text → tokens → xoxo AST. stdlib only.
│   │   ├── __init__.py
│   │   ├── source.py
│   │   ├── tokens.py
│   │   ├── keywords.py
│   │   ├── pylex.py
│   │   ├── scanner.py        scan(): driver loop over the frame handlers
│   │   ├── scan_state.py     ScanState: text, position, tokens, stack, emit/error
│   │   ├── scan_module.py    between statements: lines, indentation, statement starts
│   │   ├── starts.py         §7.3 classification, a pure function of the text
│   │   ├── scan_ops.py       U_LIST handler: Unix operators, redirections, line ends
│   │   ├── scan_u.py         Unix words and their parts; `"…"` frames
│   │   ├── scan_p.py         P text: names, strings, brackets, header colons
│   │   ├── scan_pforms.py    xoxo forms inside P text
│   │   ├── scan_cache.py     resumable scans from line-start checkpoints (M4)
│   │   ├── highlight.py      M8: tokens → styled spans (§12.1), a pure function
│   │   ├── nodes.py
│   │   ├── sexpr.py
│   │   ├── parser.py
│   │   ├── braces.py         brace expansion: a word's parts → one `Brace` part, via `bracex` (decision 109)
│   │   ├── nesting.py        M9: nested lines at their columns, clause binding (§8.1)
│   │   ├── status.py
│   │   ├── redirect_rules.py the redirections xonsh cannot run (decision 46)
│   │   └── diagnostics.py
│   ├── compiler/             xoxo AST → Python AST → code. stdlib + syntax.
│   │   ├── __init__.py
│   │   ├── abi.py
│   │   ├── bash_forms.py     M14: `explain`: bash habits on a compile-error path (§11)
│   │   ├── posmap.py
│   │   ├── prewrite.py
│   │   ├── lower.py          P regions: rewrite, parse, remap, substitute the holes
│   │   ├── lower_u.py        U nodes (M5): lists, pipelines, groups, commands, words
│   │   ├── vpipes.py         value pipe chains (M6, §9.3)
│   │   ├── alias.py          T21.3: a string alias's text → its kind and code (§10.8)
│   │   └── checks.py
│   ├── runtime/              semantics of §3–§9, backend-agnostic. stdlib only…
│   │   ├── __init__.py
│   │   ├── types.py
│   │   ├── backend.py
│   │   ├── session.py
│   │   ├── ops.py
│   │   ├── expand.py
│   │   ├── convert.py
│   │   ├── streams.py
│   │   ├── subshell.py
│   │   ├── jobs.py           M7: the `p &` jobs announced at the prompt, bash's lines
│   │   ├── notfound.py       M8: the not-found line and its hint (decision 73)
│   │   ├── command_builtin.py  T15.5: the rules of `command`, lookups passed in (no xonsh)
│   │   ├── aliases.py        T21.3: `TextAlias`, `FunctionAlias`, `resolve` (§10.8)
│   │   ├── xonsh_backend.py  …except these five modules, the only importers of xonsh:
│   │   ├── xonsh_builtins.py   T15.5: the commands xoxo defines itself (decision 115)
│   │   ├── xonsh_aliases.py    T21.3: xoxo's `Aliases` subclass, xonsh's table (§10.8)
│   │   ├── xonsh_jobtable.py   T15.5: xonsh's job table, for the backend and the builtins
│   │   └── xonsh_shell.py      `XSH.shell`: xonsh's `print_color`/`format_color` (`trace`)
│   ├── completion/           stdlib + syntax + runtime.types
│   │   ├── __init__.py
│   │   ├── contexts.py
│   │   ├── analyze.py
│   │   ├── analyze_u.py      the Unix command at the cursor, from the tokens
│   │   ├── analyze_p.py      Python contexts, from the tokens
│   │   ├── braces.py         M15: the brace alternative at the cursor (§13.10)
│   │   ├── results.py        Candidate, ProviderResult, Completions
│   │   ├── sources.py
│   │   ├── routes.py
│   │   ├── rank.py
│   │   ├── quoting.py
│   │   ├── engine.py
│   │   ├── shadow.py         M8: the expression at the cursor as plain Python (§13.9)
│   │   └── providers/
│   │       ├── __init__.py
│   │       ├── commands.py
│   │       ├── paths.py
│   │       ├── env.py
│   │       ├── users.py
│   │       ├── python.py
│   │       ├── flags.py      capture flags after `$(-`, `![-`, `!(-` (M6)
│   │       ├── jedi.py       M8: inference for calls, subscripts, chains (§13.9)
│   │       └── carapace.py
│   ├── interpreter/          builds a session and runs source in it; the only place that picks a backend
│   │   ├── __init__.py
│   │   ├── startup.py
│   │   ├── execute.py
│   │   ├── source_language.py  the language a file is in (shebang, extension)
│   │   ├── shopt.py          `shopt` options
│   │   ├── aliases.py        T21.3 (the compile hook), T21.5 (`alias`, `unalias`) (§10.8)
│   │   ├── colors.py         `print_tokens`: xonsh's coloured output through ptk
│   │   ├── sources.py        completion Sources over the session (M4)
│   │   ├── complete.py       `--complete` (M4)
│   │   ├── dump.py
│   │   └── errors.py
│   ├── repl/                 the interactive loop (T19.1)
│   │   ├── __init__.py
│   │   ├── loop.py           `Repl`
│   │   ├── keys.py
│   │   ├── lexer.py          M8: the ptk `Lexer` and default style (§12.1)
│   │   ├── prompt.py
│   │   ├── hooks.py          M13, M18: before/after each input, xonsh's events (§12.2)
│   │   └── completer.py      `LazyCompleter` (M4) and `XoxoCompleter`, the ptk adapter of the engine
│   └── lsp/                  M20 (§21): `xoxo-lsp`, the language server; pygls only here (T20.2 built `__main__`, `server`, `documents`; T20.3 `positions`, `tokens` and the semantic-tokens feature; T20.4 `diagnostics`; T20.5 `sources`, `items` and completion)
│       ├── __init__.py       nothing imported
│       ├── __main__.py       `run`: `xoxo-lsp`, stdio
│       ├── server.py         the pygls `LanguageServer` and its features
│       ├── documents.py      `Document`: text, version, scans
│       ├── positions.py      offsets ↔ LSP positions (stdlib)
│       ├── tokens.py         the legend and the encoding of semantic tokens (stdlib)
│       ├── diagnostics.py    the scanner's and the compile check's diagnostics
│       ├── sources.py        `EditorSources`: completion `Sources` without a session
│       └── items.py          `Completions` → LSP completion items
└── tests/                    §15
```

`src/` layout (the template uses a flat layout; `src/` keeps tests honest against the installed package and is hatchling's default). No `xontrib` entry point: xoxo is its own shell.

### 5.2 Dependency rules

```
cli ──▶ repl ──▶ interpreter ──▶ compiler ──▶ syntax
 │                    │  └──▶ completion ──▶ syntax, runtime.types, config
 └──▶ interpreter     └─────▶ runtime ──▶ (stdlib)    runtime.xonsh_backend ──▶ xonsh
```

- `syntax`: stdlib only, and `bracex` in `syntax.braces` alone (decision 109, imported lazily). Knows nothing of Python's `ast` beyond lexing strings.
- `compiler`: `syntax` + stdlib (`ast`). Does not import `runtime`: the names it generates are listed in `compiler/abi.py`, and a test checks `runtime.ops.Ops` has each.
- `runtime` (all but the `xonsh_*` modules): stdlib only. Never imports `compiler`. One exception (decision 138, T21.2): `runtime.expand` imports `wcmatch.glob`, lazily, on the first glob (as `syntax.braces` imports `bracex`).
- `runtime.xonsh_backend`: `runtime.backend`, `runtime.types`, `runtime.xonsh_builtins`, `runtime.xonsh_jobtable`, `runtime.xonsh_shell`, `xonsh`; T21.3: `runtime.xonsh_aliases` and `runtime.aliases`.
- `runtime.xonsh_aliases` (T21.3, §10.8): `runtime.aliases`, `runtime.types`, `xonsh`; imported by `xonsh_backend` only (`RESTRICTED`).
- `runtime.xonsh_shell`: `xonsh` only. xonsh prints coloured text (`trace`, `xontrib list`) through `XSH.shell.shell.print_color`; without a shell it printed a token list's `repr`. `XSH.shell` is a stand-in with the few members xonsh calls (`print_color`, `format_color`, `styler.styles`, `settitle`, `restore_tty_sanity`). Tokens are drawn by `interpreter.colors.print_tokens` (prompt_toolkit, so not importable from `runtime`), which `start_session` gives to `XonshBackend.set_color_printer`: plain text when the file is not a terminal. A `{RED}` string keeps xonsh's own `ansi_partial_color_format`.
- `runtime.xonsh_builtins` (T15.5): `runtime.command_builtin`, `runtime.jobs` (bash's job lines), `runtime.xonsh_jobtable`, `xonsh`. `runtime.xonsh_jobtable`: `xonsh` only. Each is imported by `xonsh_backend` (and `xonsh_jobtable` also by `xonsh_builtins`) and by nothing else: `tests/test_layers.py` keeps the seam closed (`RESTRICTED`).
- `completion`: `syntax`, `runtime.types` (for `Result` attributes), `runtime.at_session` (the classes behind `@.`, for the names they offer), `config` (timeouts, `carapace`, `jedi`), stdlib. It reads runtime data through `completion.sources.Sources` (§13.2), never through xonsh.
- `interpreter`: `syntax`, `compiler`, `runtime`, `completion`, `config`; never `repl`. `interpreter.startup` is the only code that instantiates `XonshBackend`.
- `repl`: `interpreter`, `syntax`, `completion`, `runtime`, `config`.
- `cli`: `interpreter`, `repl`, `compiler`, `syntax`.
- `lsp` (M20, §21, decision 123; T20.2): `lsp`, `syntax`, `compiler`, `completion`, `runtime.types`, `runtime.at_session`, `config`, and the third-party `pygls` and `lsprotocol` (no other module imports them). Never `interpreter`, `repl`, the rest of `runtime`, xonsh or prompt_toolkit; no module imports `lsp`. `lsp.positions` and `lsp.tokens` import the standard library only.
- The package module `xoxo` (`__init__.py`): `runtime.types` only, inside a module `__getattr__` (PEP 562), so `import xoxo` loads nothing more (M11, T11.4, decision 99).
- `prompt_toolkit` is imported only by `repl` and `interpreter.colors` (`print_formatted_text` for xonsh's coloured output).
- `jedi` (M8) is imported only by `completion/providers/jedi.py`, and only from the warm-up thread or the jedi worker (never before the first prompt, F5).

`tests/test_layers.py` parses every module's imports with `ast` and enforces these rules.

### 5.3 Modules

| Module | Concern | Public API | Depends on |
|---|---|---|---|
| `cli` | entry point | `main(argv: list[str] \| None = None) -> int`. `xoxo` (REPL), `xoxo FILE [ARGS…]`, `xoxo -c CODE`, `--no-rc`, `--complete TEXT [--cursor N]` (JSON output, like Oils' `compexport`), `--dump {tokens,ast,python} (-c CODE | FILE)` (debug) | shell, compiler, syntax |
| `config` | user settings | `config: Config` (dataclass: `prompt: str \| Callable[[], str]`, `history_path: Path`, `completion_timeout: float = 2.0`, `carapace: bool = True`; M8: `highlight: bool = True`, `style: dict[str, str]` (§12.1), `jedi: bool = True` (§13.9)); `rc_path() -> Path` | stdlib |
| `syntax.source` | text and positions | `SourceFile(name, text)`: `.line_col(offset) -> (line, col)`, `.offset(line, col)`, `.utf8_col(offset)`, `.offset_of_utf8(line, utf8_col)` (M5: Python positions back to offsets), `.line_text(line)`; `Span(start, end)` | – |
| `syntax.tokens` | token and frame types | `Tok` (enum), `Token`, `Mode`, `FrameKind`, `Frame` (§6.1) | – |
| `syntax.keywords` | fixed word lists | `STATEMENT_KEYWORDS`, `HEADER_KEYWORDS`, `OPEN_FORM_AFTER` (§7.4); `RESERVED_NAME` (T7.10, §9.2: the compiler's names, pinned against `abi` and `prewrite` by a test) | – |
| `syntax.pylex` | Python string lexing | `scan_py_string(text, pos) -> StringScan` (prefixes incl. `f`, `t`, `r`, `b`; PEP 701 nesting; reports f-string fields) | tokens |
| `syntax.scanner` | the pushdown lexer | `scan(src: SourceFile, *, default: Mode = Mode.U, stop: int \| None = None) -> ScanResult` | the handler modules below |
| `syntax.scan_*`, `syntax.starts` | frame handlers (§7.1) | internal: one module per concern, functions over a `ScanState`; `starts.classify_statement(text, pos, default, …) -> Start` | tokens, keywords, pylex, diagnostics |
| `syntax.scan_cache` | incremental scans (M4) | `ScanCache().scan(text, *, stop=None) -> ScanResult`: same result as `scan`, resumed from the last checkpoint in the unchanged prefix (§7.1). M8: one cache per REPL, shared by the lexer and the completion `Analyzer` (§12.1) | scanner |
| `syntax.highlight` | highlighting classes (M8) | `spans(text, result: ScanResult, start=0, end=None) -> list[Styled]`: `Styled(start, end, cls)` covering the text (or the window of checkpoints around `start`–`end`, decision 90) in order, `cls` a dotted class name (`u.command`, `p.keyword`, …; §12.1); `window(result, start, end)`: the offsets of that window (T9.0b) | tokens |
| `syntax.nodes` | xoxo AST | dataclasses of §6.2 | source |
| `syntax.parser` | tokens → AST | `parse(src: SourceFile, *, default: Mode = Mode.U) -> Module` (raises `XoxoSyntaxError`) | scanner, nodes, nesting |
| `syntax.nesting` | nested lines (M9) | `plan(text, tokens) -> NestPlan(nests, reindents, diagnostics)`: where a nested header or a same-line clause starts a line of its own and with which indentation, the clause lines bound to a `@ ` header, and the column errors (§8.1, T12.3 built; before: `NestPlan(nests, shifts, diagnostics)` with depths); `open_header_column(text, tokens)` is the column of the header that a line's last colon ends (T12.4: `continuation_indent`); `accepts(kind, last, clause)` is the accept table (T12.4: the shadow); a pure function of the parser's tokens | tokens, source, diagnostics |
| `syntax.status` | input completeness | `status(text: str) -> InputStatus` (`COMPLETE`, `INCOMPLETE`, `INVALID`); `continuation_indent(text) -> str` (§12) | scanner |
| `syntax.redirect_rules` | decision 46 (M3) | `refused_redirect(commands) -> (Redir, message) \| None`: the first redirection of a pipeline that xonsh cannot run | nodes |
| `syntax.diagnostics` | errors | `Diagnostic(span, message, hint)`, `XoxoSyntaxError(diagnostic, src)` with `.render() -> str` | source |
| `syntax.sexpr` | AST printer | `sexpr(node) -> str` (one-line s-expression; parser tests, `--dump ast`) | nodes |
| `compiler` (`__init__`) | facade | `compile_xoxo(src: SourceFile, *, interactive: bool) -> CodeType` (registers source in `linecache` and in a registry of xoxo sources); `check(src) -> XoxoSyntaxError \| None` (T20.4: the same build as `compile_xoxo(src, interactive=False)`, registering nothing); `source_of(filename) -> SourceFile \| None` (for error carets, §11) | all of compiler |
| `compiler.abi` | names used by generated code | `OPS = "__xoxo__"`, `SESSION = "__xoxo_at__"` (T16.1: the object `@.` stands for, bound next to `OPS` by `start_session`), method name constants | – |
| `compiler.posmap` | rewritten → source positions | `PosMap` (`copy`, `replace`, `to_source`), `remap(tree, posmap, rewritten, src)`, `map_syntax_error(err, posmap, rewritten, src, names)`, `source_syntax_error(err, src)` (for `compile()`) | source |
| `compiler.prewrite` | P region → Python text | `rewrite(region: PRegion, names: Iterator[int]) -> Rewritten(text, holes: dict[str, Hole], posmap)` (value pipes and guards as the sentinel rows of §9.2; `Rewritten.pipes` is read by no module, removed in T7.0b); `PLACEHOLDER`, `PLACEHOLDER_RE` (the one definition of `__xh{n}__`) | nodes, posmap |
| `compiler.lower` | P regions to Python AST (M5) | `lower_module(mod: Module, src, *, interactive, reset=False) -> ast.Module`; decides display, the effect rule and `O.check` wrapping per statement (§9.5); with `reset` (what `compile_xoxo` passes), a top-level statement that runs no command (not a list, `![…]`, `!(…)`, `$(…)` statement or a chain ending in U) is followed by `O.reset()` (`$?` becomes `<returncode=0>`, T21.11; the unit rows of the lowering leave it off) | prewrite, posmap, lower_u, vpipes, nodes, abi, checks |
| `compiler.lower_u` | U nodes to Python AST (M5, M6) | `ULowering(src, expression)` (`expression` lowers an `expr` region: a callback into `lower`, which owns the placeholder counter): `.ulist(node, *, checked=False) -> ast.expr`, `.capture(node)`, `.result(node)`, `.job(node)`, `.run(pipeline, stdin, *, capture)` and `.feed(value, pipeline, *, capture)` (the `vpipes.Lowerer` callbacks), `.at(node, span)`, `.unsupported(span, what)`; `call(method, args, keywords)` | nodes, abi, checks |
| `compiler.vpipes` | value pipe chains (M6) | `fold(items, src, low: Lowerer) -> (expr, ends_in_u)`: the stages of one `\|` spine (`spine`, `operands`, `sentinel_op`, `is_chain`) folded per §9.3; U stages through the `Lowerer` protocol, which `ULowering` implements | abi, checks, nodes |
| `compiler.alias` | a string alias's text (T21.3, §10.8) | `build_alias(src) -> AliasCode(kind, takes_args, code)` and `alias_kind(src)`: parse in U, the refusals of S§13.1, the kind, and a module defining `__xoxo_alias__(__xoxo_args__)`; the facade's `compile_alias(src)` calls `build_alias` and registers `src` as `compile_xoxo` does (the registry lives in the facade) | nodes, lower, lower_u, abi |
| `compiler.checks` | static rules on Python AST | `check_effect(stmt)`, `check_function_side(expr)` (no `await`/`yield`/`:=`), `free_it(expr) -> bool` | – |
| `runtime.types` | values crossing the seam and visible to users | `Command`, `Redirect`, `Result`, `NotCapturedError`, `Job`, `CommandError`, `ExpansionError`, `RedirectError` (§6.4) | – |
| `runtime.backend` | **the seam** | `Backend`, `Proc` protocols (§10.5); M8 (T8.0a): `Proc.not_found` | types |
| `runtime.at_session` | the object behind `@.` (T16.1, §10.7) | `AtSession(backend, last)`: `.env` (`EnvView`: a mutable mapping over `Backend.env`, `.swap(**values)`, `.help(name)`), `.imp` (`InlineImporter`: `importlib.import_module`, then attributes, a missing one imported as a submodule), `.lastcmd` (`last()`); `ATTRIBUTES`; any other attribute is an `AttributeError` that names these three | backend, types |
| `runtime.session` | per-process state | `Session(backend, namespace)`: `.last_result`, `.ops`, `.interactive`, `.background` (`runtime.jobs.BackgroundJobs`) | backend, ops |
| `runtime.jobs` | job lines (M7) | `BackgroundJobs` (`.add(number, proc, cmd)`, `.reap(backend) -> lines`), `notice_line(number, mark, code, cmd)`, `status_text(code)` (bash's words); T8.0b: the lines of `jobs`, `fg`, `bg` | backend |
| `runtime.command_builtin` | the rules of `command` (T15.5, decision 114) | `through(argv, builtins, locate) -> (argv, missing)`, `kind_of(name, builtins, aliases, locate)`, `answer(args, kind) -> (out, err, status)`: bash's `-v`/`-V` words; stdlib only, tested without xonsh | – |
| `runtime.xonsh_builtins` | **the commands xoxo defines itself** (T15.5, decision 115) | `Builtins()`: installs them in xonsh's alias table once (`cd` wrapped, `jobs`, `fg`, `bg`, `command`; `history` and decorator aliases removed; `source-xonsh`), `.names` (the builtins `command NAME` runs as themselves), `.define_source(name, run)` (`source`, `source-xoxo`), `.define_builtin(name, run)` (`shopt`), `.through_command(argv)`; `wrap_cd`. The module docstring lists them and says how to add one | `runtime.command_builtin`, `runtime.jobs`, `runtime.xonsh_jobtable`, xonsh |
| `runtime.xonsh_jobtable` | xonsh's job table (T15.5) | `SILENT`, `install_silent_job_print`, `install_locked_waitpid`, `status`, `job_number`, `live_jobs`, `job_mark`, `job_command`, `job_state`: what the backend and the job builtins read and change | xonsh |
| `runtime.aliases` | aliases as xoxo sees them (T21.3, §10.8, decisions 135, 137) | `TextAlias(name, text, kind, build, takes_args)` (`kind`: `"command"`, `"pipeline"`, `"list"`; `build(args)` gives the commands or runs the list), `Group(name, run(stdin_redirected), redirects, env)`, `FunctionAlias(name, call(args, stdin_redirected))`, `resolve(cmds, joins, lookup, *, running, whole) -> (cmds, joins) \| Group`; stdlib only, tested with a fake lookup | types |
| `runtime.xonsh_aliases` | xonsh's alias table (T21.3, §10.8) | `XoxoAliases` (a subclass of xonsh's `Aliases`, given to `XSH.load(aliases=…)`): `__setitem__` compiles a `str` through the hook; `get` answers None for a name marked `Unaliased` and hands xonsh a guarded copy of a user's function (T21.6); `set_hooks(compile, report)`; `mark_system(name)`; `view(name)` for `Backend.alias` | aliases, types, xonsh |
| `runtime.notfound` | the not-found message (M8, T8.0a) | `not_found_message(name, namespace) -> str`: decision 70's line and decision 73's hint | – |
| `runtime.ops` | ABI of generated code | `Ops` (§10.1); one instance per session, bound to `__xoxo__` in each exec namespace; T8.0a: writes the not-found message where the command's stderr goes (decision 73) | expand, convert, streams, subshell, types, notfound |
| `runtime.expand` | §5.3 word expansion | `expand_word(parts, env, *, glob=True) -> list[str]` (the "exactly one string" checks live in `Ops.redir` and `Ops.cmd`, which receive expanded lists); matching through `wcmatch.glob` (§10.2) | convert, **wcmatch** (lazily) |
| `runtime.convert` | §8 conversions | `to_args(value) -> list[str]` (§8.1), `to_scalar(value) -> str`, `decode(bytes) -> str`, `strip_text(str) -> str` (§8.2), `to_stdin_bytes(value) -> bytes` (§8.3), `exit_status(SystemExit) -> int` (M6, the one copy) | – |
| `runtime.streams` | temp files and fds | `TempDir` (`.temp_path() -> Path`, `.cleanup()`; created on first use), `TempFiles(temp)` (the files of one pipeline, `.new()`/`.text()`/`.discard()`), `destination(redirects: Sequence[Redirect]) -> ContextManager` (fd swap; M5 took `{fd: path}`, M6 takes modes `r`/`w`/`a`/`dup` for groups), `flush_std()` | types |
| `runtime.subshell` | fork-less subshell | `subshell(backend) -> ContextManager` (cwd, env, dirstack, umask; `SystemExit` passes through: `Ops` turns it into a status) | backend |
| `runtime.xonsh_backend` | xonsh adapter | `XonshBackend` (§10.6) | backend, types, jobs (T8.0b), **xonsh** |
| `completion` (`__init__`) | facade | `complete(text, cursor, sources) -> Completions` (sync; used by CLI and tests) | engine |
| `completion.contexts` | typed contexts | dataclasses of §13.1 | syntax.source |
| `completion.analyze` | text → context | `analyze(text: str, cursor: int) -> Context`; `Analyzer().analyze(text, cursor)`, the same over a `ScanCache` (M4) | syntax.scanner, analyze_u, analyze_p |
| `completion.analyze_u`, `analyze_p` | the two halves of analysis | `read_command(tokens, frame) -> CommandView`; `python_context(text, cursor, result) -> Context` | syntax.tokens, contexts |
| `completion.braces` | brace alternative (M15, §13.10) | `alternative(text, tokens, cursor) -> Alternative \| Closed \| None`: the open `{` levels of the word at the cursor, the text they keep and where the current alternative starts | syntax.tokens |
| `completion.results` | provider output | `Candidate(…, nospace, caseless)` (`caseless`: an ordered provider lets smart case match it), `ProviderResult(candidates, marker, ordered, prefix)` (`prefix`: the part of the word the names continue, None = all of it), `Completion(text, start, end, display, meta)`, `Completions(items, markers)` | – |
| `completion.sources` | runtime data for completion | `Sources` protocol (§13.2) | – |
| `completion.routes` | routing table | `ROUTES: dict[type[Context], Provider \| None]`, `route(ctx, sources) -> Provider \| None` (at most one provider per context, §13.3); an alias is routed as typed (`Sources` cannot expand one) | providers |
| `completion.providers.*` | candidate producers | each: `provide(ctx, sources) -> ProviderResult` | sources, contexts |
| `completion.providers.flags` | capture flags (M6) | `provide(ctx: CaptureFlags, sources)`: the letters `o`, `e`, `O`, `E` that change something, given the opener and the letters typed (T7.9), with a description | contexts, results |
| `completion.rank` | ordering | `rank(cands, prefix) -> list[Candidate]` | – |
| `completion.quoting` | insertion text | `insertion(cand, ctx) -> (text, start)` (§13.6) | contexts |
| `completion.shadow` | shadow Python (M8) | `shadow_of(text, cursor, tokens, dot) -> Shadow \| Nothing`: the expression before a `.` as plain Python with typed placeholders, and the free names it reads (§13.9); `header_names(text, tokens) -> frozenset[str]`: the names that the line's headers bind (M9) | syntax.tokens, contexts |
| `completion.providers.jedi` | inference (M8) | `provide(ctx: Py, sources)` for an `Expr` base: jedi on the shadow source, in one worker thread, with a timeout marker (§13.9); `warm_up()` | shadow, results, config, **jedi** |
| `completion.engine` | orchestration | `Engine(sources, cache=None).complete(text, cursor, *, all_names=True) -> Completions` (never raises: a failure is a marker), `.context(text, cursor)`, `.empty_name_count(text, cursor)` (T7.4), `.warm_up()` (synchronous; the caller picks the thread, §13.7); M8: `cache` is the REPL's `ScanCache` (§12.1) | all above |
| `interpreter.startup` | build a session | `start_session(*, interactive: bool, rc: bool) -> Session`; `install_exit_signals(session, *, hang_up_jobs)` (T7.8) | runtime, xonsh_backend |
| `interpreter.sources` | completion data (M4) | `SessionSources(session)`: `completion.sources.Sources` over the session and its backend | runtime, completion.sources |
| `repl.completer` | the REPL's completer (M4) | `LazyCompleter(factory)`: builds `XoxoCompleter` on first use; `XoxoCompleter(engine, on_markers=None)` (`prompt_toolkit.completion.Completer`, formerly in `completion`, T19.1): markers go to `on_markers`, not into the menu (T7.9); `empty_name_count`, `list_all_names_once` for the Tab question (T7.4); `.start()` (from the prompt's `pre_run`) builds it and warms it up in one daemon thread (F5) | completion (imported lazily) |
| `interpreter.complete` | `--complete` (M4) | `complete_json(text, cursor) -> str` over a fresh session | sources, startup, completion (lazily) |
| `interpreter.execute` | run source | `run_source(session, src: SourceFile, *, interactive) -> int`, `run_file(session, path, argv) -> int`, `run_stdin(session) -> int` (T7.6; all let `SystemExit` from `exit` propagate), `guarded(session, run) -> int` (a script's `exit` and ^C, decision 68), `open_script(path) -> SourceFile \| None` | compiler, errors |
| `repl.loop` | input loop | `Repl(session).run() -> int`; `make_history(path) -> History` (T7.3) | keys, prompt, execute, completer, lexer (M8) |
| `repl.keys` | key bindings | `make_bindings(completer) -> KeyBindings` (Enter, Alt+Enter, Shift+Enter (T17.2), Tab and its question, T7.4) | syntax.status |
| `repl.lexer` | highlighting (M8) | `XoxoLexer(cache)` (a ptk `Lexer` over `syntax.highlight`), `make_style(overrides) -> Style` (§12.1) | syntax, config |
| `repl.prompt` | prompt text | `prompt_text(session) -> AnyFormattedText`, which keeps `$?` across the callable (§12) | config, runtime |
| `repl.hooks` | command hooks (M13, M18) | `CommandHooks(session)`: `.before(text)`, `.after(text, status, seconds, started)`, which run `config.before_command` then `on_precommand`, and `on_postcommand` then `config.after_command`, with `$?` kept and a failing hook reported in one line (§12.2) | config, runtime |
| `interpreter.dump` | debug views | `dump(src, stage: Literal["tokens", "ast", "python"]) -> str` (`--dump`) | syntax, compiler |
| `interpreter.aliases` | aliases on the interpreter's side (T21.3, T21.5, §10.8) | `AliasHooks(session)`: `.compile(name, text) -> TextAlias` (`compiler.compile_alias` on `SourceFile(f"<alias {name}>", text)`, executed in the session's namespace), `.report(exc, file)` (`errors.report`'s rendering, for xonsh's thread); `alias_builtin(backend, args)`, `unalias_builtin(backend, args)` (`(out, err, status)` runners; `start_session` binds the backend with `partial` and gives them to `Backend.define_builtin`) | compiler, runtime, errors |
| `interpreter.errors` | user-facing errors | `report(exc, *, interactive) -> None` (trimmed tracebacks, syntax errors, one-line `CommandError`; carets through `syntax.diagnostics.location_lines`, §11) | syntax.diagnostics, compiler |
| `lsp.__main__` | `xoxo-lsp` (M20, §21, T20.2) | `run() -> None`: `--version`; `--stdio` accepted; starts the server on stdio | server (lazily) |
| `lsp.server` | the pygls glue | `XoxoLanguageServer` (`initialize`, sync, `semanticTokens/full`, `publishDiagnostics`, `completion`, the warm-up), `server`, `start()` (logging, stdio) | documents, tokens, diagnostics, items, sources, positions, **pygls**, **lsprotocol** |
| `lsp.documents` | open documents | `Document(uri, name, text, version)`, `document_name(uri)`: `.src`, `.scan()` (its own `ScanCache`, once per version), `.engine(root)` (an `Engine` over `EditorSources(root)`, with a second cache; `completion` imported on first use) | syntax, completion.engine (lazily), lsp.sources |
| `lsp.positions` | positions | `Encoding` (`UTF8`, `UTF16`, `UTF32`), `to_position(src, offset, enc) -> (line, character)` (0-based line), `to_offset(src, line, character, enc) -> int` (clamped), `units(text, enc)` | syntax.source |
| `lsp.tokens` | semantic tokens | `TOKEN_TYPES`, `TOKEN_MODIFIERS`, `CLASSES` (class → type and modifiers, decision 125), `UNMAPPED`; `encode(src, styled, enc) -> list[int]` (per line, delta-encoded) | positions, syntax.highlight |
| `lsp.diagnostics` | diagnostics | `scanner_diagnostics(result)`, `merged(scanner, compiled) -> list[Diagnostic]`, `CheckScheduler` (the debounced check; asyncio, no pygls; `CHECK_DELAY`) (decision 126) | syntax, compiler, lsp.documents |
| `lsp.sources` | completion data without a session | `EditorSources(root, environ=os.environ)` (decision 127), `SESSION_COMMANDS`, `PathIndex`, `root_for(uri, folders)` | completion.sources |
| `lsp.items` | completion items | `to_items(completions, src, cursor, enc) -> list[CompletionItem]` | positions, completion.results, **lsprotocol** |


## 6. Core data structures

All are frozen `dataclass(slots=True)` unless stated. `Token` is not declared frozen because a frozen dataclass costs four times as much to build and a scan builds hundreds; it is never changed once appended (a re-tag replaces the list element, §7.5).

### 6.1 Tokens and frames (`syntax.tokens`)

```python
class Mode(Enum): U; P            # mode of the text a token belongs to

class Tok(Enum):
    # statement structure
    STMT_U, STMT_P                 # zero-width markers at each statement start (§7.3)
    NEWLINE, SEMI, AMP, COMMENT, CONT   # CONT: backslash-newline or continuation newline
    HEADER_COLON                   # `:` ending a compound header (P) or a U region in it
    INDENT                         # leading whitespace of a logical line (width in .value)
    # open forms and sigils
    OPEN_U, OPEN_P                 # `$ `, `@ ` (sigil + whitespace)
    DECORATOR_AT                   # `@` directly followed by a name at statement start
    SESSION                        # the `@` of `@.name` where a Python operand starts (T16.1)
    FILE_DEFAULT_P                 # `@@` as first statement of a file
    # U operators
    PIPE, PIPE_AMP, AND_AND, OR_OR, BANG
    REDIR                          # `<`, `<<<`, `>`, `>>`, `2>`, `2>>`, `&>`, `&>>`, `2>&1`, `1>&2`, `>&2`
    ENV_ASSIGN                     # `NAME=` at command position; value is the next word
    GROUP_OPEN, CLOSE              # `(` at command position; `)` or (for `![`) `]`
    BRACE_OPEN                     # `{` + whitespace at command position, closed by its matching `}` (2026-11-22)
                                   # closing a U frame
    # value pipes (both modes)
    VPIPE                          # `|>`
    LPIPE                          # `<|`
    UPIPE                          # `|$ `
    # U word parts
    W_TEXT                         # unquoted literal text (glob/tilde/brace active)
    W_ESC                          # `\c`
    W_SQ, W_TSQ                    # '…', '''…''' (whole string, may be unclosed at EOF)
    DQ_OPEN, DQ_TEXT, DQ_ESC, DQ_CLOSE   # "…", """…"""
    VAR, VAR_BRACED, VAR_DEFAULT, STATUS # $NAME, ${NAME}, ${NAME:-x}, $?
    SUBST_OPEN                     # `$(`
    CSUBST_OPEN                    # `${` + whitespace, closed by its matching `}` (2026-11-22)
    PSUBST_OPEN                    # `@(`
    RESULT_OPEN                    # `![` (P only; decision 57)
    JOB_OPEN                       # `!(` (P only)
    CAPTURE_FLAGS                  # `-oe…` right after `$(`, `![`, `!(`; letters in .value
    # P
    PY                             # an opaque chunk of Python source (identifiers, ops, numbers)
    PY_STR                         # a complete Python string literal (f-string fields as sub-tokens)
    PY_OPEN, PY_CLOSE              # ( [ { and their closers inside P
    ERROR                          # unexpected input; a Diagnostic is attached

class Token:
    kind: Tok; start: int; end: int
    mode: Mode
    space_before: bool             # whitespace (or start of line) precedes it; decides word
                                   # boundaries and `|$ `, `$ `, `@ `
    value: str | int | None = None # e.g. variable name, redirect op, indent width
    diagnostic: Diagnostic | None = None  # set on ERROR tokens (same object as in
                                   # ScanResult.diagnostics)

class FrameKind(Enum):
    MODULE       # the root: always stack[0], never popped; holds the file's stmt_default
    U_LIST       # a U list: statement, `$ `, `$(`, `![`, `!(`, group; or a pipeline
                 # after `|$ `
    U_DQ         # inside "…" / """…"""
    U_SQ         # inside an unclosed '…' (only seen when the text ends there)
    P_REGION     # P text: statement, `@ ` rest, `@(`, stage after a value pipe
    P_BRACKET    # ( [ { opened in P
    P_STR        # unclosed Python string
    P_FFIELD     # `{…}` field of an f-string

# Frames are mutable (the scanner updates the top one) and come in one class per
# state shape (M2 review: one record with every kind's fields hid which kind uses what).
class Frame:          kind: FrameKind; start: int; opener: Tok | None   # the base
class ModuleFrame(Frame):          # MODULE
    stmt_default: Mode             # U, or P after `@@`
class UListFrame(Frame):           # U_LIST
    in_header: bool = False        # inside a compound-statement header
    cmd_pos: bool = True           # the next word is a command name
    redir_pending: bool = False    # the next word is a redirect target
    assigns: bool = False          # `NAME=v` seen, no command word yet
    assign_start: int = 0          # offset of the first of them
    after: Tok | None = None       # previous significant token
    brackets: list[tuple[str, int, bool]]  # `[`/`{` of the command still open: char, offset, `{` that began a command word (§7.5, 2026-11-22)
    # properties of the opener: list_ctx (`&&`/`||` legal: STMT_U, OPEN_U, `$(`, `![`,
    # `!(`, group; review C1), pipeline_only (UPIPE), delimited (closed by `)`, or `]`
    # for `![`)
class QuoteFrame(Frame):           # U_DQ, U_SQ
    closer: str                    # the quote that closes it
class PFrame(Frame):               # base of the P frames that hold P text
    after: Tok | None = None       # previous significant token, and its text when a
    after_text: str = ""           # keyword or operator (for `$ ` legality)
class PRegionFrame(PFrame):        # P_REGION
    in_header: bool = False; header: str = ""   # the compound keyword of the statement
    assign_seen: bool = False      # `=`, `:=`, augmented assignment at depth 0
    lambdas: int = 0               # `lambda`s waiting for their colon
class PBracketFrame(PFrame):  closer: str            # P_BRACKET
class PFieldFrame(PFrame):    replacement: Field     # P_FFIELD (pylex)
class PStringFrame(Frame):         # P_STR
    string: StringScan; next_field: int = 0

class ScanResult:
    tokens: list[Token]
    stack: list[Frame]             # frames still open at the end (or at `stop`);
                                   # stack[0] is the MODULE frame
    diagnostics: list[Diagnostic]
    next_default: Mode             # the mode of a statement that would start at the end
                                   # (indentation and header colons applied)
    checkpoints: list[Checkpoint]  # M4: resumable line starts (§7.1)
```

The mode of statements outside the `MODULE` default (indented lines, text after a header colon) is scanner state (`line_default`), not a frame field: Python blocks are not frames.

### 6.2 xoxo AST (`syntax.nodes`)

Every node has `span: Span`. U nodes are structured; P text stays text with holes.

```python
# --- P side --------------------------------------------------------------------------
class PRegion:                     # Python source with holes for xoxo forms
    pieces: tuple[Text | Hole | Pipe | Guard | Nest | Reindent | Session, ...]  # Nest: M9,
                                   # Reindent: T12.3 (built); in a `module` region only
    kind: Literal["module", "expr"]
    ends_in_u: bool = True         # (M6) a list operand: its value is a command's, not
                                   # Python's (`ls |> len` is False); set by the parser
class Text:                        # (M5) an exact source slice: `span` and its `text`;
                                   # dropped text (`@ `, `@@`) lies between two pieces
                                   # (a bare `str` lost where each piece came from)
class Hole:
    node: UList | UPipeline | Capture | ResultForm | JobForm | EnvRef | StatusRef | UPipeRHS
    # UPipeline: the first stage of a list operand (below)
class Pipe:                        # (M6) a value pipe operator: `span`, `op`
    op: Literal["|>", "<|", "|$"]  # `|$` is followed by Hole(UPipeRHS); a Pipe that
                                   # ends a line spans the newline and the next indent
class Session:                     # (T16.1) the `@` of `@.name`: `span` is the `@`;
    span: Span                     # prewrite: `abi.SESSION`; the `.name` is Text
class Guard:                       # (M6) a P `(` whose bracket holds a Pipe at its own
    span: Span                     # depth (`(x |> f) | y`); prewrite: `__xoxo_paren__(`
class Nest:                        # (M9) the blanks (and a backslash-newline) between a
    span: Span                     # header colon and the compound statement after it on
    indent: str                    # its line, or (T12.3, built) before a same-line
                                   # clause (§8.1); prewrite: a newline, then `indent`
                                   # (M9: a `depth` of tabs before it; T12.3 dropped it)
class Reindent:                    # (T12.3, built; replaced M9's `Shift`) the
    span: Span                     # indentation of a clause line bound to a `@ ` header
    indent: str                    # (§8.1); prewrite: `indent` instead of the span

class Module:                      # a whole input (file or REPL entry)
    body: PRegion                  # kind="module"; U statements are Holes holding UList
    default: Mode                  # U, or P after a leading `@@`

# --- U side --------------------------------------------------------------------------
class UList:
    operands: tuple[PRegion, ...]  # each kind="expr"; starts with a Hole(UPipeline)…
    ops: tuple[Literal["&&", "||"], ...]
    tail: PRegion | None           # `@ X` as last operand (review O-IJ)
    background: bool               # trailing `&`
    context: Literal["stmt", "open", "capture", "result", "job", "group"]
class UPipeline:
    bang: bool
    elements: tuple[UCommand | Group, ...]
    joins: tuple[Literal["|", "|&"], ...]
class UCommand:
    assigns: tuple[EnvAssign, ...]
    words: tuple[Word, ...]        # words[0] is the command (may be @(list))
    redirects: tuple[Redir, ...]
class EnvAssign: name: str; value: Word
class Group:                       # ( L ; L … ); { L ; L … } when not subshell
    body: tuple[UList, ...]
    redirects: tuple[Redir, ...]
    subshell: bool = True
class Redir:
    fd: int                        # 0, 1, 2
    op: Literal["<", "<<<", ">", ">>", "&>", "&>>", "dup"]
    target: Word | int             # int for dup (2>&1 → fd=2, target=1)
class Word: parts: tuple[WordPart, ...]
WordPart = (Lit(text, quoted: bool, in_dq: bool)   # quoted=False: glob/tilde active
          | Var(name, default: str | None, in_dq)  # $NAME, ${NAME}, ${NAME:-x}
          | Status(in_dq)                          # $?
          | Capture(in_dq)                         # $(L), see below
          | PySubst(region: PRegion, in_dq))       # @(X)
Streams = frozenset[Literal["out", "err"]]       # resolved from the flags (spec §4.3)
class Capture:    body: tuple[UList, ...]; streams: Streams; subshell: bool  # $(L), $(-e L), ${ L } (not subshell); default {out}
class ResultForm: body: tuple[UList, ...]; streams: Streams    # ![L], ![A; B], ![-oe L]; default {}
class JobForm:    pipeline: UPipeline; streams: Streams   # !(p), !(-o p)
class EnvRef:    name: str                         # $NAME in P
class StatusRef: pass                              # $? in P
class UPipeRHS:  pipeline: UPipeline               # the U side after `|$ `
```

Operands are `PRegion(kind="expr")` because by the grammar (§3.1) an operand is "a Python expression with one more level, chain", whose first stage is U: `ls |> len > 3` is `Compare(chain(ls, len), 3)`. A plain pipeline operand is a `PRegion` with a single `Hole(UPipeline)` and takes a fast path (no `ast.parse`).

Value pipe operators and guards are pieces of their own (M5 review), not text: the parser has their tokens, and `prewrite` would otherwise have to lex the text again to find them (a string may hold `|>`). Text pieces stay exact source slices.

### 6.3 Completion contexts

See §13.1.

### 6.4 Runtime values (`runtime.types`)

```python
class Redirect:                    # after expansion; what the backend receives
    fd: int                        # 0, 1, 2
    mode: Literal["r", "w", "a", "dup", "here"]
    target: str | int              # path; fd for "dup"; for "here" (`<<< word`) the
                                   # string, which Ops.run writes to a temp file and
                                   # turns into an "r" redirect: the backend never sees it

class Command:                     # §12 Command(words, redirects, env), expanded
    argv: tuple[str, ...]          # non-empty
    redirects: tuple[Redirect, ...]
    env: Mapping[str, str]         # NAME=v prefixes (detyped strings)

class Result:                      # field names: decision 54
    returncode: int                # last command (pipefail later); signals → 128+n
    pipestatus: tuple[int, ...]    # every command
    out: str                       # captured stdout, decoded, NOT stripped; a property:
    err: str                       # reading a stream that was not captured raises
                                   # NotCapturedError (an AttributeError) with the hint
                                   # `![-o …]` / `![-e …]` (decision 57); stored as None
    cmd: str                       # display form of the pipeline, for messages
    def __bool__(self) -> bool: return self.returncode == 0
    def inverted(self) -> Result   # `! p`
    def __eq__(self, other)        # by value; Result vs int/str raises TypeError (§6.1 of the spec)
    def __hash__(self) -> int      # by value, consistent with __eq__ (all fields are immutable)
    def __repr__(self) -> str      # <returncode=0>, <returncode=1 err='…'> (truncated)

class Job:                         # background pipeline: `p &`, `!(p)` (decision 57)
    cmd: str
    def wait(self) -> Result       # idempotent; deletes temp files; sets $?
    @property
    def done(self) -> bool
    # __bool__ raises TypeError, and `Result` attribute names (`returncode`, `out`, …)
    # raise AttributeError, both with the hint `.wait()` / `![…]`: no hidden wait

class CommandError(subprocess.CalledProcessError):     # decision 51
    result: Result                 # message: "make -j8: exit status 2"
                                   # returncode=result.returncode, cmd=result.cmd,
                                   # output=result.out, stderr=result.err
class ExpansionError(Exception):   pass                # unset var, no glob match, bad value
class RedirectError(ExpansionError): pass              # target cannot be opened
```

No `.outerr` (decision 57: `![-oe …]` keeps the streams apart, `$(-e …)` merges them). No awaitable `Job` (§17).

`Result` is a hand-written frozen class with `__slots__` (not a dataclass: `out`/`err` are properties over stored `None`-able texts), accepted in the M6 review. The stored texts are named `_stdout`/`_stderr`, not `_out`/`_err`: `NotCapturedError` is an `AttributeError`, and Python appends "Did you mean: '_out'?" to it when a slot's name is close to the attribute read. `Ops` builds every `Result`, including the one with captured streams (§10.3). `CommandError` reads the stored texts (`None` when not captured), never the raising properties. `Job(cmd, finish, is_done)` takes the continuation that `Ops.start` builds (step (4) of §10.1) and a `done` probe.


## 7. Scanner (`syntax.scanner`)

### 7.1 Shape

A hand-written pushdown lexer. One function per frame kind; each reads one token at `pos` and may push or pop frames. Regexes compiled per frame kind do the bulk matching (word text, Python identifiers and operators), with explicit code for the context-sensitive rules below. It never raises: unexpected input becomes an `ERROR` token plus a `Diagnostic`, and scanning continues. With `stop=n` it scans `text[:n]` and returns the open frames, which is all completion needs.

Code shape: `scanner.scan` runs a loop that calls the handler of the top frame's class. The handlers are plain functions over a `ScanState` (text, position, tokens, stack, `emit`/`error`), one module per concern (§5.1). Handlers talk to each other only through the stack: a frame that meets something it does not own pops itself and leaves it to the frame below. (M2 built them as mixins of one class, which needed `_u_`/`_p_`/`_pf_` prefixes against name collisions and duplicated helpers; T3.2 made them modules. The dispatch table `scanner._HANDLERS` pairs each frame kind with the handler of its frame class; the module imports form a DAG: `scan_ops` → `scan_u`, `scan_p` → `scan_pforms`, all → `scan_state`.)

**A prefix is not a whole text.** With `stop`, the end of the text is not a line end: where a rule looks at the next character (`|$` + space, `$` + space, `:` + space, `&` + end of line, OPEN-1's ` = `, a keyword before end of line), an unknown next character keeps the reading that more typing can still extend (`$` alone is a variable being typed). A whole text ends with a line end (`finish_u` closes open commands).

**Checkpoints (M4, decision 44).** A line start reached through a `NEWLINE` token with only `MODULE` on the stack is a checkpoint: the whole scanner state there is the offset, `MODULE.stmt_default`, whether a statement was seen (for `@@`), and the token and diagnostic counts. Look-aheads stop at the line end and rule 1 holds, so (no classification look-ahead crossing a newline) the tokens before a checkpoint depend only on the text before it, and scanning `text[k:]` from that state gives the remaining tokens shifted by `k` (checked on 72k checkpoints of random programs). Not a checkpoint: a line start after a backslash-newline (`CONT`), inside brackets, strings or a continued pipeline. Indented block lines are checkpoints (blocks are not frames). `ScanCache` keeps the last result and resumes from the last checkpoint at or before the first changed character.

Every rule in §7.3–§7.6 has a row in the scanner tests (§15.1), and the property "modes of `scan(t[:n])` equal the modes of `scan(t)` restricted to `[0, n)`, except for the declared OPEN-1 look-ahead" is a hypothesis test (completion study §4.8, review "Is rule 1 achievable?").

### 7.2 Frames

| Frame | Pushed by | Popped by |
|---|---|---|
| `MODULE` (`stmt_default` U, or P after `@@`) | the scanner, before the first token | never |
| `U_LIST` (`list_ctx=True`) | U statement start; `$ ` (open form); `$(`; `![`; `!(`; `(` at command position | statement end (`NEWLINE`, `SEMI`, `AMP`) for statement and `$ ` frames; `)` for the others (`]` at `square == 0` for `![`); `HEADER_COLON` when `in_header`; for `$ ` also the `)` of an enclosing delimited form |
| `U_LIST` (`pipeline_only=True`, `list_ctx=False`) | `\|$ ` | the end of the pipeline: a value pipe, `&&`/`\|\|` (error: not in a list), and the enders of the enclosing frame |
| `U_DQ` | `"`, `"""` in U | matching quote |
| `U_SQ` | `'`, `'''` (only remains on the stack when unclosed) | matching quote |
| `P_REGION` | P statement start; `@ ` (rest of text); `@(`; a value pipe `\|>`, `<\|` inside a U list | `@(`: its `)`; stage: next value pipe at depth 0 that switches mode (`\|$ `), `&&`, `\|\|`, `;`, `&` not followed by an operand, end of line (unless continued), the `)` of the enclosing U frame, `HEADER_COLON` |
| `P_BRACKET` | `(` `[` `{` in P | matching closer (mismatch: ERROR) |
| `P_STR`, `P_FFIELD` | via `pylex` (PEP 701) | end quote / matching `}` |

`stmt_default`: the `MODULE` frame has U (or P after `@@`); between statements the stack is `[MODULE]`, never empty, so `scan(stop=n)` (and `analyze`) always know the default. Any statement inside an indented line or after a `HEADER_COLON` on the same line has default P (decision 94, the PO's choice). That statement may itself be a compound statement (M9, decision 91). A statement after `;` takes the mode the previous statement started in (decision 53). Nested lines add no frame and no scanner state that crosses a line: the binding of clauses is the parser's (§8.1).

### 7.3 Statement start (spec §2, review P1/P2)

At each statement start (start of a logical line not inside brackets or a continuation, after `;`, after a `HEADER_COLON`), the scanner emits `STMT_U` or `STMT_P` and pushes the matching frame. Rules, tried in order:

1. `$` + whitespace → U (`OPEN_U`). `@` + whitespace → P (`OPEN_P`).
2. `@@` alone as the first statement of a file → `FILE_DEFAULT_P`; anywhere else, ERROR (§17 OPEN-F). 2b. `@.` + a name → P, no sigil (`@.env['X'] = 'c-t'`; S§6.5): a row before the assignment rule. `@@.` + a name → a decorator line (rule 3) whose expression starts with `@.`; `@@` alone stays rule 2. `@.` that ends the text is P as well, so a name may follow it while typing (`@.⇥`; the M16 review: T16.1 read it as a command name in completion and highlighting, the scanner's `eof_is_eol` test was inverted).
3. `@` + identifier → decorator line, P. After the decorator expression (a dotted name, then optionally one balanced `(…)`), anything but end of line or a comment is an ERROR whose hint gives the xoxo form (decision 58: `@thread cmd` → `cmd`, `@json curl …` → `curl … |> json.loads`). An identifier that is a hard keyword (`@if a:`, `@for …`, `@import os`) is never a decorator: the ERROR says "`@ ` needs a space before `if`" with the hint "`@ if …`"; soft keywords (`@match`) stay decorator names. The same message after a header colon or a `;` (`for x in y: @if x: f(x)`), where any other decorator is "a decorator starts its own line" (M11 review).
4. **Assignment (OPEN-1).** Lex the first word with U word rules (quotes respected); if the next token after whitespace is a standalone assignment operator (`=`, `+=`, `-=`, `*=`, `/=`, `//=`, `%=`, `**=`, `@=`, `&=`, `|=`, `^=`, `>>=`, `<<=`) followed by whitespace, the statement is P. If the first word ends in `,` or `:`, or contains an unbalanced `[`, and an assignment operator follows, it is an ERROR with hint `@ ` (review P2). This is the one bounded look-ahead. The P2 error does not apply when the first word is a statement keyword: `else: x = 1` is rule 5 (M5 fix), nor when rule 6's call condition holds (decision 71: `print(1, sep = "-")`, `d[f(a), b] = 1`). A quoted string in the first word ends the look-ahead at the end of its line (rule 1). So does a `$(` or `@(` in the first word: its look-ahead stops at the line end, closed or not (T6.10a, decision 62: before, `_skip_parens` crossed newlines, and `ScanCache` resumed from a checkpoint whose earlier tokens depended on later text).
5. **Keyword.** A word from `STATEMENT_KEYWORDS` followed by whitespace, `:`, `(`, `;` or end of line → P. `import-im6`, `in.telnetd` stay commands.
6. **Call (decision 41).** The first word, lexed with U word rules (the same look-ahead as rule 4), contains an unquoted `(` not opening `$(` or `@(`, or starts with `![` (decision 57) → P. A statement starting with `(` (group) or `@(` (command) is not concerned.
7. Otherwise the statement default: after `;`, the mode the previous statement started in (decision 53); elsewhere the frame's `stmt_default`.

The `![`/`!(` half of rule 6 is tried right after rule 3, before rule 4 (`classify_statement`): both rules give P, and testing the two-character prefix first keeps the brackets of `![…]` out of the first-word look-ahead. The `(` half comes after rule 5 (`_has_call_paren`: it walks the first word, skipping quotes, escapes and `$(…)`/`@(…)`), so `?(ls)` at a statement start is Python's "invalid syntax" now (it is the `(` error of a U word anywhere else). Rule 3's error is the `alias` field of `Start`, which `scan_module` turns into an ERROR over the text after the decorator expression. Rule 7's "after `;`" is `ScanState.statement_mode`: set when a statement starts, reset to the line's default at a line start and at a newline (so it is not part of a checkpoint); a `;` read by `scan_module` copies it to `line_default`.

**After a colon or a `;` (M9, decision 91).** `ScanState.after_stmt` is the token that ended the previous statement of the line (`HEADER_COLON` or `SEMI`; anything after a statement-ending `&` is an error already, review P5) and, for a colon, the header it ended (`match`); a line start resets it (so it is not part of a checkpoint, like `statement_mode`). Errors, with the keyword (or the `@`) as span:

- at the `HEADER_COLON` of a statement that started after a colon or a `;`, whose header is a clause (`elif`, `else`, `except`, `finally`) or `case`: "`else` starts its own line", hint "put it at the start of the next line, at the indentation of its header" (`case`: "`case` starts its own line, in the block of its `match`");
- at the `HEADER_COLON` of any header statement that started after a `;`: "a compound statement cannot follow `;`", hint "start it on its own line";
- a decorator (`DECORATOR_AT`) after a colon or a `;`: "a decorator starts its own line";
- any statement after the colon of a `match`: "the cases of `match` go on the next lines", hint "end the line after `match …:`".

The first two are decided at the colon, not at the keyword: `match` and `case` are soft keywords, and `if a: case(x)` or `x = 1; match(y)` are calls (rule 5 makes the statement P with a header; only a `HEADER_COLON` makes it one). Each of these texts was Python's "invalid syntax" before M9; the scanner's message is shown while typing (§12.1) and makes `status()` `INVALID`. A backslash-newline after a header colon (or a `;`) is skipped like blanks before the statement is classified (T9.2: before, `if a: \⏎ if b: x()` classified the backslash and read `if b:` as plain Python).

**A clause after a statement (T12.2, built; decision 102).** `ScanState.line_colon` says that the logical line has had a `HEADER_COLON` (set where it is emitted, reset at a line start like `after_stmt`, so not part of a checkpoint). While it holds, a P statement's name at bracket depth 0 of its own region (not in a header before its colon, not in brackets, not in a form) that is `elif`, `except`, `finally`, or `else` followed by blanks and a `:`, ends the statement there: the scanner closes the statement's frames and starts a statement at the keyword, with no separator token, and rule 5 gives it its header. `else` without its colon stays the conditional expression's (`x if c else y`). `after_stmt` is then `(Tok.STMT_P, "")`, so decision 91's errors (a clause right after a colon or a `;`) are unchanged; their hint for a clause after `;` becomes "drop the `;`, or start a new line". The nesting plan binds the clause (§8.1).

**Python words in a nested command (T12.2, T17.1, built; decision 105).** An unquoted word of a U list that runs to the end of its statement (a `STMT_U` statement, a `$ ` open form, a `|$` stage; not inside `$(…)`, `![…]`, `!(…)`, `@(…)` or a group) is an ERROR when its literal start, the bare text before the first quote, `$`, escape or `@(` (`scan_u._bare`'s run, without a header's closing colon, with or without a trailing `:`), is one of `CONTINUATION_WORDS` (`keywords.py`: `and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`; not `keyword.kwlist`), and Python code comes first on the line: `state.line_colon` holds (after a header colon, also after a `;` that follows one), or the list's `after_python` is set (`UListFrame`: a `$ ` open form whose region had a token before it, as in `if $ …:`, `return $ …`, `not $ …`; a `|$` stage inherits it, and one that follows a P stage has it). A command at a statement start (`$ echo and`, after a `;` with no header colon on the line) is unchanged, as is `$ echo android`, `-and`, `"and"`. The message is "`and` cannot be used unquoted in a `$ ` command that follows Python code on its line" (the word without its colon), the hint "quote it, or write the command as `![…]`", plus ", or put the clause on the next line" for `else`, `elif`, `except`, `except*`, `finally`. `scan_u._python_word`. Accepted by the M17 review: after a `;` on a line that has had a header colon (`if a: x(); $ echo or`) the whole list is refused, not only the clause words: the `$ ` command follows Python code on its line, as decision 105 reads, and a clause word there must stay an error (T12.2). Without a header colon, a `;` closes the Python (`x = 1; $ echo and` runs).

**`@ ` before a compound header (M9 review, T10.0a).** S§2 says that `$ ` and `@ ` are valid everywhere (so that marked code moves in and out of blocks unchanged). Until T10.0a rule 1 returned before rule 5, so `@ if a:` had no header (`@ if True: $ echo hi` was "`$ ` is not allowed here", `@ if True:` `COMPLETE`, `if a: @ if b: x()` no nest point). Now, after `@ ` and its blanks, rule 5's keyword gives the statement its header, as without the sigil; the spans of the errors above start at the keyword, not at the `@`; `syntax.nesting`, the parser and the shadow's headers (§13.9) skip the `OPEN_P`, and highlighting reads the word after `@ ` as a statement's first (§12.1). `$ ` gives no header (a U statement has none).

**A `match` or `case` needs a subject (M10 review).** `match` and `case` directly followed by `:` (after blanks) give no header: `match: int = 1` and `if a: case: int = 1` annotate a name, as in Python (M9 had made them "the cases of `match` go on the next lines" and "`case` starts its own line"). `starts._header` decides it for rules 1 and 5.

`STATEMENT_KEYWORDS` = the spec's list minus `and`, `as`, `in`, `is`, `or`, which cannot start a Python statement (review P1; §17). `type` and `match` stay P (settled in the spec).

### 7.4 P text

- Strings: `pylex` lexes every Python string form with PEP 701 rules, which every supported Python's `ast.parse` follows (decision 6). Inside f-string fields, xoxo forms `$NAME` are recognized; the MVP rejects `$(` and `$ ` inside fields ("not implemented yet"). `![` and `!(` there are left to Python, whose own error is "f-string: valid expression required before '!'" (`!` starts a conversion in a field): accepted in the M6 review, since the text was never legal Python and the caret is on the `!`.
- `$NAME` → `VAR`; `$?` → `STATUS`; `$(`, `![` (`RESULT_OPEN`), `!(` (`JOB_OPEN`) → push `U_LIST`, then a `-` followed by letters and whitespace right after the opener is `CAPTURE_FLAGS` (letters checked by the parser); `$` + whitespace → open form, legal only when (a) `P_BRACKET` depth in this region is 0, (b) `assign_seen` is false, and (c) `after` is a statement start or one of `OPEN_FORM_AFTER` = `return`, `if`, `elif`, `while`, `in` (inside a `for` header), `with`, `not`, `and`, `or`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `is`. Otherwise ERROR with hint `![…]`/`$(…)` (spec §7). `$` + anything else: ERROR.
- `|>`, `<|` → value-pipe tokens (stay in P). `|$ ` (followed by whitespace) → `UPIPE` and push `U_LIST(pipeline_only)`.
- `&&`, `||`: if the innermost non-P frame is a `U_LIST` with `list_ctx`, they end the P stage (pop `P_REGION`); otherwise ERROR with hint `and`/`or` (spec §3.1, review C1).
- `;`, newline at bracket depth 0 (without trailing continuation operator or backslash) end the statement. A trailing `|>`, `<|`, `|$` continues the line (§10); the rewriter later turns that newline into a space.
- `&` at depth 0 in a statement: followed by an operand on the same line → Python `&`; else it ends the statement (spec §7). Inside a U list, `&` followed by anything but a comment or `)` is ERROR (review P5).
- Header colon: in a statement that started with a `HEADER_KEYWORDS` word (`if elif else while for with def class try except finally match case async`), the first `:` at bracket depth 0 that is not the `:` of a pending `lambda` and not part of `:=` is `HEADER_COLON`. The text after it on the same line is a new statement (default P). That statement may itself be a compound statement (S§2 one-line blocks, M9); its header colon is found the same way.
- `@` after an operand is Python's matrix multiplication. `@(` in P is not special.
- `@.` + a name (or the end of the text, for completion) where a Python operand starts is one `SESSION` token for the `@`; the `.` and the name stay `PY` text (T16.1, S§6.5). "Where an operand starts" is read from the token before (`PFrame.after`): none (the start of a region or a bracket), `@ `, a decorator's `@`, `(`, `[`, `{`, a value pipe, a Python operator, a keyword other than `True`, `False`, `None`, or `match`/`case` (soft keywords, taken by their text; not `_` or `type`). After a name, a number, a string, a closing bracket, `...`, a `$NAME` or another form, `@` stays the matrix product (`a @.5`). `$NAME` and `@.` in an f-string field are scanned as forms. `match @.env.get('X'):` is an object (T17.0a); `match @.5` and `match @ x` stay Python's.
- `=>`: recognized and reported "arrow lambdas: not implemented yet" (§18).

### 7.5 U text

- Word boundaries: unquoted space/tab. A word is a run of part tokens with `space_before=False` after the first.
- `#` at word start → `COMMENT` to end of line (also after `;`, unlike xonsh).
- Escapes (spec §5.1 plus review G6, §17): `\` before a U-special character (whitespace, `' " \ $ @ ; & | < > ( ) * ? [ ] { } ~ # !`) escapes it; before anything else the backslash is kept literally (`rg \bfoo\b`). Backslash-newline → `CONT`.
- `'…'`, `'''…'''` literal. `"…"`, `"""…"""` push `U_DQ`: inside, `$NAME`, `${NAME}`, `$?`, `$(`, `@(` are parts; `\\ \" \$ \@` and backslash-newline are escapes; any other backslash and a `$` not followed by a name, `{`, `(` or `?` are literal (review G5).
- `$NAME`, `${NAME}`, `${NAME:-default}` (default: literal text without whitespace or `}` in the MVP), `$?`, `$(` (push `U_LIST`; flags as in P text), `@(` (push `P_REGION`). `$` followed by anything else outside quotes: ERROR (spec §5.1).
- A word made only of `f`, `r`, `b`, `u`, `rb`, `br`, `fr`, `rf` directly followed by a quote: ERROR with hint `@(f"…")` (review G7).
- Command position (`cmd_pos`): `NAME=` → `ENV_ASSIGN` (stays at command position); `(` → `GROUP_OPEN` (push `U_LIST`, context group); a bare `{` followed by whitespace → `BRACE_OPEN` (the same; a `{` before anything else is an ERROR, 2026-11-22); `!` + whitespace → `BANG`. A statement made only of `NAME=value` is ERROR (spec §3.2).
- `(` elsewhere in a word (not `$(`, `@(`, a glob class): ERROR (spec §5.1). `[ ] { }` are word characters that match (below).
- Reserved xonsh forms (spec §5.1, decision 52): a word starting with `$[` or `@$(`, and a command whose first word starts with `$NAME=`: ERROR with the xoxo form as hint. `@$(` after other text in a word stays `@` + `$(`. A word starting with `![` or `!(` (not the first word of a statement, which §7.3 rule 6 makes P): ERROR, their values are not arguments (decision 57).
- Brackets match (S§5.1, decision 134, 2026-11-22). `_bare` reads bare text with `_PLAIN` (`_BARE` without `[]{}`); only text that stops at a bracket goes through `_brackets`, which pushes `[`/`{` on the frame's `brackets`, pops a matching `]`/`}`, reads a glob class whole (`_GLOB_CLASS`, wcmatch's reading (decision 138, T21.2): `!` or `^` after the `[`, a first `]` as a member, `[:NAME:]` of the 14 POSIX names as one member, no `/`; `nodes.GLOB` and `runtime.expand._GLOB` read the same, and a table row per pattern checks the scanner's class against `wcmatch.glob.translate`; `_check_class` refuses one starting with `]` where a `]` could also end something) and stops before a closer that matches nothing open. In `scan_u_list` such a closer ends the form when `ScanState.closes_form` says so (`]` for `![`, `}` for `{ L }`/`${ L }`, and a pipeline inside one: the frame's stack empty); else `_bad_closer` makes it an ERROR ("unmatched", or "unexpected" with the expected closer, which clears the stack). `_ends_command` turns brackets still open into ERRORs at their openers ("unclosed `[`"; for a `{` that began a command word the hint is the group's space), except at the end of a whole text, where the frame keeps them: `status` says INCOMPLETE and `parse` reports them (`_unclosed_brackets`). A newline with a bracket open is a `CONT`. A malformed `${…}` without its `}` pushes a `{`, so that the `}` further on is no second error. The parser drops a `COMMENT` followed by a `CONT` (`ls | # c`).
- xonsh's named redirections (decision 61): a word that is exactly `o`, `e`, `a`, `out`, `err` or `all` directly followed by `>` or `>>`, and a word made of two of these names around `>` or `>&` (`e>o`, `err>out`, `o>&e`): ERROR with the bash spelling as hint.
- Operators, longest match first: `|&`, `||`, `|>`, `|$ ` (only before whitespace; `|$NAME` is `|` then `$NAME`), `|`, `&&`, `&>>`, `&>`, `&` (statement end), `<<<`, `<|`, `<`, `2>&1`, `1>&2`, `>&2`, `2>>`, `2>`, `>>`, `>`, `;`, `)`. `?` is only a glob character (decision 57 removed `?>`). A digit directly before `>` is part of the redirect only for `2`; `1>&2` is accepted.
- A redirection with no target word is an ERROR (decision 57 removed target-less captures; review C3's rule is gone).
- `in_header` (U inside `if $ …:` etc.): `:` followed by whitespace or end of line, outside groups, is `HEADER_COLON`. `host:` with no whitespace after stays text.
- Newline inside a group, `$(`, `![` or `!(` is `;` (review G1), except after a trailing operator or backslash. Elsewhere a newline ends the statement unless the line ends with `|`, `|&`, `|>`, `|$`, `<|`, `&&`, `||`, or backslash (§10).
- Braces (`{a,b}`, `{1..5}`, `{}`) are plain `W_TEXT`: no token and no error. The parser reads them (`syntax.braces`, decision 109); a `{` alone at a command start, before whitespace, opens `{ L }` (2026-11-22). `UListFrame.paren_closed` says which lists a `)` closes; a `)` that does not close the top frame is an ERROR at the `)` when the form that owns the list (the frame if delimited, else `ScanState.form_below()`) is `![` (hint "`![…]` ends at `]`", decision 140, T21.1) or `{ L }`/`${ L }` (hint "`{ … }` and `${ … }` end at `}`"), and only otherwise goes to a frame below (`paren_closes_below`): `f(![a )])` does not give the `)` to `f(`; a `}` closes `{ L }` or `${ L }` when no bracket is open in it (above); a pipeline inside one (`{ x |$ cat }`) and a P stage (`{ ls |> f}`) end there and leave the `}` to the form.

### 7.6 Diagnostics produced by the scanner

ERROR tokens carry `Diagnostic(span, message, hint)`. Most are emitted in place; a few are found only when the construct ends (`NAME=value` alone, a redirection with no target) and are appended then, overlapping tokens already emitted. So tokens are in order of emission, not strictly of position: the parser raises the diagnostic with the smallest start, not the first in the list. Completion ignores errors outside the word at the cursor; a word that holds one gives `Nothing(message)` rather than a prefix with the bad characters dropped. M9 adds the errors of §7.3's "After a colon or a `;`" (decision 91).


## 8. Parser (`syntax.parser`)

Recursive descent over the token list. Input: `ScanResult`. Output: `Module`.

- The module-level `PRegion` is built by copying source text for P tokens and inserting a `Hole` for each U statement (from `STMT_U` to the statement end, excluding the terminating `NEWLINE`/`SEMI`), for each `$ L` open form, `$(…)`, `![…]`, `!(…)`, `$NAME`, `$?` and `|$ ` right-hand side found in P text. `@ ` and `@@` are dropped from the text.
- One reader (`_region`) collects P pieces for the module, for `@(…)` and (M6) for list operands that continue with a value pipe and for `@ X` tails; it stops at a set of ender tokens. One reader of list sequences serves `$(…)`, `![…]`, `!(…)` and groups: lists are separated by `;` or newlines, comments may stand between them (M5 review).
- U grammar (spec §3.1, with review O-IJ):

  ```
  list     := operand ( ('&&' | '||') operand )* [ ('&&' | '||') '@ ' p_expr ] [ '&' ]
  operand  := chain                       # starts with a U pipeline
  chain    := pipeline ( vpipe stage )*   # collected as a PRegion(kind="expr")
  pipeline := [ '!' ] element ( ('|' | '|&') element )*
  element  := command | group
  group    := '(' list ( (';' | NEWLINE) list )* ')' redirect*
            | '{' list ( (';' | NEWLINE) list )* '}' redirect*    # `Group(subshell=False)`
  command  := env_assign* word ( word | redirect )*
  ```

- Static checks done here (each with a test row):
  - An operand followed by `&&`/`||` must end in a U stage (pipeline, `x |$ p`, `p <| x`); else ERROR, hint `if`/`and` (review O-IJ).
  - Capture flags (decision 57): letters `o`, `e`, `O`, `E` only; resolved against the form's default (`$(` {out}, `![`/`!(` {}) into `streams`; a letter that changes nothing, or `$(…)` left with no stream, is an ERROR.
  - `$(…)`, `![…]`, `!(…)` must end in a U stage: a last operand ending in P or an `@ X` tail is an ERROR whose hint moves the P part out (`$(ls) |> .splitlines()`).
  - `!(…)` holds one pipeline of commands (no `&&`/`||`, group, value pipe, `|$`, `<|`); else ERROR, hint `![…]` (decision 8).
  - `&`: only after a list that is a single pipeline of commands (no groups, no value pipes, no `&&`/`||`, no `!`), at statement level. Inside `$(…)`, `![…]`, `!(…)` or a group: ERROR (hint `!(p)` for a job value). Else ERROR (review R1, §17). A statement that starts with `&` is "missing command before `&`" (M6); one that starts with `&&` says `&` too, with a one-character caret, until T7.0a makes it "missing command before `&&`" over both characters, as `||` already is.
  - A pipeline that receives stdin twice (`x |$ a <| y`, `x |$ a < f`) is an ERROR.
  - A group as a non-only element of a pipeline (`(a; b) | c`) is an ERROR (spec §3.2).
  - Chained `<|` (`f <| g <| x`) is an ERROR, hint `x |> g |> f` (review O-G).
  - `@(x)` alone as a top-level U statement is an ERROR with hints `$ @(x)` / `@ x` (review P6).
  - A command needs a word: a statement or pipeline element made only of redirections (`> f`, `2>&1`) is an ERROR "missing command".
  - (2026-11-22) `![…]` holds lists separated by `;` or newlines, as `$(…)` does; it was one list until then. `!(…)` stays one pipeline (decision 8).
  - Redirections the xonsh backend cannot run (decision 46): stdout redirected on a command followed by `|`/`|&`, stdin redirected on a command after one, one fd redirected twice in a command. ERROR "not implemented yet".
  - A `;` with no statement before it (at a statement start, after another `;`) is an ERROR "empty statement", as in Python and bash; a trailing `;` is fine (M5).
  - `@()` holding no expression is an ERROR: the rewriting wraps the region in parentheses (§9.2), which would read it as an empty tuple (M5 review).
  - `! ( … )` is "not implemented yet" (M6: the inverted `Result` and `$?` would disagree).
  - Every "not implemented yet" form. After M6 the parser's `_NOT_IMPLEMENTED` table holds only `OPEN_U` (`$ ` where §7.4 allows it but the parser does not, none known); any other token the parser does not expect is "unexpected `…`" with the token's text. (M6 left a fallback that printed the token kind, e.g. "W_TEXT: not implemented yet", found by fuzzing: T7.0a.)

A group is an `element`, so it may be the first stage of a chain or the right side of `|$`: `(a; b) |> f`, `(cat) <| x`, `x |$ (cat; echo z)` parse. M6 lowers only a group alone or as a list operand (T7.0a: §9.4).

Guards (§6.2) are found by bracket depth over the region's tokens (`_guard_indices`): the openers that count are every token closed by `PY_CLOSE` or `CLOSE`, that is `PY_OPEN` and `tokens.PAREN_OPENERS` (`$(`, `![`, `!(`, a group's `(`, `@(`). The `(` of a call (after a name that is not a keyword, a closing bracket or a string) is never a guard: `f(x |> g)` keeps Python's call (M6, accepted). M6 spelled the set again in `parser._OPENERS` and forgot `JOB_OPEN`, so in `(!(true) |> f) | g` the `(` is not a guard and Python's `|` applies to the folded chain (T7.0a).

### 8.1 Nested lines (`syntax.nesting`, M9; columns T12.3, built)

S§2's one-line blocks are lowered by giving Python an indented text (§9.2, decision 95): each compound statement that follows a header colon on its line goes on a line of its own, **at the column where it starts** (T12.3; M9 put it one tab deeper per header). Python then reads the blocks, binds the clauses of later lines by their columns and reports indentation errors, exactly as for the same text written out (decision 92). xoxo decides only what Python cannot see: where a same-line clause goes (decision 102), and the columns that `@ ` hides (decision 104). `plan(text, tokens) -> NestPlan` is a pure function of the parser's tokens (no `CONT`); the parser calls it once per module and turns its answer into `Nest` and `Reindent` pieces (§6.2). It never decides a mode.

- **Lines.** Logical lines are the token runs between `NEWLINE` tokens (the scanner emits them at module level only). Blank and comment-only lines are skipped. A line's width is that of its `INDENT`'s text, tabs to the next multiple of 8 (Python's rule), 0 without one. Its statements are its `STMT_U`/`STMT_P` markers; each follows the line start, a `SEMI`, a `HEADER_COLON` or (decision 102) another statement's last token: a same-line clause. A statement is a header when it has a `HEADER_COLON`; its kind is its first word (`async` and the next); its **column** is that of its keyword, after an `OPEN_P` and its blanks, counted on the keyword's physical line from its start (tabs to the next multiple of 8).
- **The stack** mirrors Python's indentation stack over the rewritten text. An entry: `width` (the rewritten width), `column` (the source column of the keyword of the statement that last started there), `indent` (the rewritten indentation text), `statement` (its kind and last clause, for the accept table; none for a simple statement), `line` (for messages). For a nested header, width = column; for a line, width is its own and column is the keyword's (they differ only after `@ `).
- **Per line.** Its head statement:
  - after a line that ended with a header colon (a comment aside): the block of that line's innermost header. Its width must be past that header's column, else error E3 (decision 103 (b)). Push an entry.
  - a clause (`elif`, `else`, `except`, `except*`, `finally`): the entry, from the top, whose `column` is the clause keyword's column. None: error E1. One that does not accept the clause (table): E2. Else pop the entries above it, update its last clause, and record a `Reindent` to its `indent` when the line's own indentation differs (a clause bound to a `@ ` header: `@ if a: x()` ⏎ `  else:` → no indentation).
  - any other line: pop the entries wider than it; replace the top's statement if the widths are equal, else push (Python reports "unexpected indent" or "unindent does not match").

  Then each later statement of the line, in order:
  - after a header colon, a header (a *nest point*): its indentation is the line's rewritten indentation plus spaces up to its column; record a `Nest` at the colon; push an entry (width = column).
  - a same-line clause: the innermost entry pushed by this line that accepts it (the head's included); none: E4. Pop the entries above it, update its last clause, record a `Nest` before the clause with the entry's `indent`.
  - anything else (a simple statement after a colon or a `;`): nothing.
- **Accept table** (a statement's kind and last clause → the clauses it takes):

  | Statement so far | Takes |
  |---|---|
  | `if`, `if … elif` | `elif`, `else` |
  | `for`, `async for`, `while` | `else` |
  | `try` | `except`, `except*`, `finally` |
  | `try … except` | `except`, `except*`, `else`, `finally` (Python checks the `*`) |
  | `try … else` | `finally` |
  | `with`, `async with`, `def`, `async def`, `class`, `match`, `case`, and a statement after its `else` or `finally` | nothing |

- **Errors** (`Diagnostic`s, span at the clause keyword or at the block line's first token). The plan reports only about headers whose column Python cannot see: nested ones, those written after `@ `, and those of a line that has a nest point or a same-line clause (`special` on the stack entry); a text with none keeps Python's own messages.
  - E1 "this `else` lines up with no header", hint "the `if` of line N starts at column C" (the nearest entry that accepts it), or "write it at the column of its header";
  - E2 "the `with` of line N takes no `else`" / "the `if` of line N has its `else` already";
  - E3 "the block of `for` (line N) must be indented past its column C", hint "indent it to column C + 4" (decision 103 (b)); checked when the header is nested, after `@ ` or has a nest point or clause on its line (Python reports the plain ones);
  - E4 "no header of this line takes `else`".
- **Output.** `NestPlan(nests: Mapping[int, str], reindents: Mapping[int, str], diagnostics)`: `nests` maps the token index of a nest point's header colon, or of a same-line clause's statement marker, to the indentation of the new line; `reindents` maps the index of a clause line's first token (its `INDENT`, else its marker) to its new indentation. A text with no nest point, no same-line clause and no `@ ` header followed by a clause line has an empty plan, and lowering is then exactly as before M9.
- **Errors in text order (M9 review, T10.0c).** The parser reads the module, then raises whichever of its first error and the plan's first diagnostic starts first. The scanner's errors still come before both (§7.6).
- **Limits.** A block indented with tabs under a nested header is Python's `TabError` (`if a: for f in fs:` ⏎ `\t\tg(f)`: the column is made of spaces; §19 risk 11). A nested header on a continuation line of a bracketed header takes its column on its own physical line; Python reports it when that is not past the logical line's indentation.
- **M9, until T12.3.** Each line got a *depth* (virtual levels as leading tabs), levels per width held the line's headers as *slots*, and a clause line at a line's width bound to the innermost slot that accepted it (the climb of decision 92 as M9 wrote it), with decision 93's error for an `else` given to a loop or a `try` while an outer slot took it too. T12.3 removed the depths, the slots, the `Shift` piece and that error.

Example (`·` is a space the rewriting adds):

```
if a: for f in fs: g(f)        if a:
else: y()                      ······for f in fs: g(f)
                               else: y()

if a: if b: x() else: y()      if a:
                               ······if b: x()
                               ······else: y()

@ if a: x()                    if a: x()
  else: y()                    else: y()
```


## 9. Lowering (`compiler`)

### 9.1 Entry point

`compile_xoxo(src, interactive)`: `parse` → `lower_module` → `ast.fix_missing_locations` → `compile(tree, src.name, "exec")`. The source is registered with `linecache.cache[src.name] = (len(text), None, lines, src.name)` (an `mtime` of `None` keeps the entry), and its `SourceFile` in the compiler's registry (`source_of(name)`), which `interpreter.errors` uses to draw carets from `co_positions()` (§11). REPL entries are named `<xoxo-N>`; files use their path.

Python's own `SyntaxError`s come from two places: `ast.parse` of a rewritten region (positions in rewritten text, mapped through the region's `PosMap`, §9.2) and `compile()` of the lowered tree (symbol-table errors such as `return` outside a function or `nonlocal` at module level; positions already in source coordinates). Both become `XoxoSyntaxError`.

M9 (T9.3): `ast.parse` runs under `warnings.catch_warnings(record=True)`; each warning (a `SyntaxWarning` such as `"\d" is an invalid escape sequence`) is issued again with `warnings.warn_explicit` at the source name and the source line of its rewritten line, so the user's filters apply and the place is right. Before, it named `<unknown>` and a rewritten line (a value pipe that joins two lines shifted it, since M6).

### 9.2 P regions: rewrite, parse, substitute (`compiler.prewrite`)

For each `PRegion`, build Python text from its pieces:

| Source | Rewritten to |
|---|---|
| a `Hole` | placeholder name `__xh{n}__` (`n` unique per compilation) |
| `\|>` | `\| __xoxo_vp__ \|` |
| `<\|` | `\| __xoxo_lp__ \|` |
| `\|$ ` + hole | `\| __xoxo_up__ \| __xh{n}__` |
| a function side starting with `.name` (after a value pipe) | `__xoxo_it__.name` |
| a P bracket `(` whose contents hold a value pipe at depth 0 | `__xoxo_paren__(` (so the AST keeps the grouping; unwrapped in lowering) |
| a newline continued by a trailing value pipe | a space |
| `Nest(span, indent)` (M9; T12.3 dropped M9's `depth`) | `"\n" + indent` (M9: `"\n" + "\t" * depth + indent`) |
| `Reindent(span, indent)` (T12.3; M9's `Shift(span, depth)` gave `"\t" * depth`) | `indent` |
| `Session(span)` (T16.1: the `@` of `@.`) | `abi.SESSION` (`__xoxo_at__`), the `.name` after it is copied |

Every emitted piece records a segment `(new_offset, src_offset, src_len, new_len)` in a `PosMap`. Then `ast.parse(text, mode="exec" | "eval")`. A `SyntaxError` is mapped back with `PosMap` and re-raised as `XoxoSyntaxError`, with sentinel names removed from the message. Every node of the parsed tree has its `lineno`, `col_offset`, `end_lineno` and `end_col_offset` mapped (columns are UTF-8 byte offsets; E5) before the holes are substituted: the lowered hole nodes already carry their source spans. Positions inside a rewritten token snap to its source start or end.

Details fixed for M5: `@ ` (statement start) and a leading `@@` are dropped from the text, not blanked (blanking would indent the statement). An `expr` region (`@(…)`) is parsed as `(` + text + `)` in `eval` mode, so the newlines and leading blanks that are legal inside `@(…)` stay legal. A placeholder is replaced where it is a `Name`; `EnvRef` takes the `Name`'s context (`O.env["X"]` as a load, store or `del` target), every other hole is load-only (`$? = 1` is an ERROR at the hole). A placeholder left anywhere else after substitution (a keyword argument `f($X=1)`, a parameter, an attribute or import name, a `match` capture) is an ERROR "a xoxo form cannot be used here" at the hole. The check skips string constants (the user's own text). The names `__xh{n}__` and `__xoxo_{vp,lp,up,it,paren}__` are reserved: the parser (`syntax.keywords.RESERVED_NAME`) refuses a `PY` token that holds one, with the error "`__xh0__` is a name reserved by xoxo" at the name; strings and comments are text (T7.10), except the debug text of an f-string: `f"{$X=}"` gets the hole's source text (`$X=`), as Python copies the source of `{x=}` into a constant (M5 review). The wrapping parentheses make `@(a, b)` a tuple (two arguments) and would make `@()` an empty one, which the parser refuses (§8).

Value pipes (M6): the parser gives `Pipe` and `Guard` pieces (§6.2); prewrite emits the rows of the table above for them, and a `Pipe` spanning a line end becomes one line. The parenthesis of a call is never a `Guard` (§8): in `f(x |> g)` the chain is the argument and `f(…)` stays Python's call. Whether a list operand's chain ends in U (`ls |$ wc`, `cat <| x`) is known to the parser, which records it in `PRegion.ends_in_u` (§6.2) for the "ends in U" checks of §8; lowering learns it again from `vpipes.fold` (§9.3), which is what decides `O.check` and display (§9.5).

Because value pipes are rewritten to `|` and sit exactly one level above `|`, Python's own precedence gives the spec's grouping (review Appendix A): `x |> len > 3` is `Compare(chain, 3)`, `not x |> f` is `Not(chain)`, `x |> f if c else g` is `IfExp(chain, …)`.

Nested lines (M9, decision 95; columns T12.3, built). A nest point is written as a newline, the line's rewritten indentation and spaces up to the nested keyword's column (§8.1), so Python sees each header where the user sees it: a clause or a statement on a later line lines up with it by Python's own rule, and Python's indentation errors ("unindent does not match any outer indentation level", "expected an indented block", `TabError`) are about columns the user typed. A same-line clause gets a newline and its header's indentation; a clause line bound to a `@ ` header gets that header's indentation instead of its own (`Reindent`). Both pieces are `PosMap.replace` entries. Python's messages name rewritten lines (`expected an indented block after 'for' statement on line 2`): `map_syntax_error` replaces each `on line N` by the source line of the start of rewritten line N (T9.3; the value-pipe join of lines had the same bug since M6). Building the blocks in the parser instead (statement nodes, each header parsed alone, the AST assembled by xoxo) was rejected: it would read Python's block structure in xoxo (principle 2) and replace Python's indentation errors with xoxo's.

Until T12.3 (M9): the nest point's newline was followed by one tab per virtual level and every line of its block was prefixed with the same tabs. A tab at column 0 adds 8 to a width under Python's tab rule and 1 under its consistency check, so prefixing `d` tabs shifted every width uniformly and a block could be indented less than its header's column (decision 92 as M9 wrote it). Decision 103 (b), the PO's choice, takes Python's norm instead, so the columns are Python's own; T12.3b (the tabs back for shallow blocks) is dropped.

### 9.3 Value pipe chains (`compiler.vpipes`)

Flatten the left spine of each `BinOp(BitOr)`; split at sentinel names; fold left (the substitution pass calls `vpipes` on a `BitOr` after its children, so inner chains are folded first; a `__xoxo_paren__(…)` call ends a spine and is unwrapped):

| Stage form (spec §6.2, §12) | Lowered |
|---|---|
| U pipeline `p` as first stage, followed by `\|>` or `\|$ ` | `__xoxo__.text(__xoxo__.run(P, capture="out"))` (raises on failure, strips; spec §8.3) |
| `v \|> f` (no free `it`, not `.attr`) | `F(V)` (§12 literally; see §17 C5) |
| `v \|> .m(…)` | `V.m(…)` (the `__xoxo_it__` placeholder replaced by `V`) |
| `v \|> g(it)` (free `it`) | `(lambda it: G)(V)` |
| `f <\| x` (P left) | `F(X)` |
| `p <\| x` (U left) | `__xoxo__.run(P, stdin=X)` |
| `v \|$ p` | `__xoxo__.feed(V, P)` (V first, then the words of `p`) |

Free `it` (`checks.free_it`): occurrences not bound by a lambda parameter, a comprehension target or a nested value pipe (inner pipes are lowered first, so they already bind it). `await`, `yield`, `yield from` and `:=` inside a function side or a `$(…)` body are compile errors ("not supported inside a value pipe yet", review G4).

### 9.4 U nodes

| xoxo | Python (`O` = `__xoxo__`) |
|---|---|
| pipeline `p` | `O.run([O.cmd(…), …], joins=("\|", "\|&"…), capture=…, bang=…)` → `Result` |
| `p &` (statement) | `O.start([…])` → `Job` |
| `!(p)`, `!(-o p)` | `O.start([…], capture=…)` → `Job` (`"" \| "out" \| "err" \| "both"`) |
| `![L]`, `![-oe L]` | `O.result(lambda: L, capture=…)` → `Result`; `![A; B]` is `O.result(lambda: A, lambda: B)` (value of the last) |
| command | `O.cmd(argv, redirects=[…], env=[(name, word), …])`; an env value that expands is `O.word(…, glob=False)` |
| word, all literal | `'text'` (constant) |
| word with expansion | `O.word(("bare", "*.py"), ("env", "HOME"), ("value", X), …)` → `list[str]` |
| `@(X)` / `$(L)` part | `("value", X)` / `("value", O.capture(lambda: L))`; in `"…"`: `("scalar", …)` |
| redirect | `O.redir(fd, op, word)` (target expands to exactly one string); a `<<<` word that expands is `O.word(…, glob=False)` (decision 47) |
| `a && b`, `a \|\| b` | `BoolOp(And/Or)`, folded left (bash precedence: `a \|\| b && c` = `(a or b) and c`) |
| `@ X` last operand | `X` |
| `( L ; M )` with redirects | `O.subshell(lambda: L, lambda: M, redirects=[…])` (value of the last; the lists are checked as §9.5 says) |
| `{ L ; M }` with redirects | `O.block(…)`, the same arguments as `O.subshell`; no subshell, `exit` not caught |
| `${ L }` | `O.capture(lambda: L, subshell=False)` |
| group as a chain stage: `(L) \|> f`, `(L) <\| x`, `x \|$ (L)` | `O.subshell(lambda: L, stdin=X, redirects=[…], capture="out")` (`stdin=` before `redirects=`, so that `X` is evaluated before the group's redirect targets, as `O.feed` does); with `capture`, wrapped in `O.text(…)` like a pipeline stage (§9.3). M6 lowered only a group alone or as a list operand: T7.0a |
| `$(L)`, `$(-e L)` | `O.capture(lambda: L, streams=…)` (subshell + destination + check + strip; spec §12); `streams` is `"out"`, `"err"` or `"both"` (merged); `$(A; B)` is `O.capture(lambda: A, lambda: B)` (value of the last) |
| `$ L` as value | `L` |
| `$NAME` (P) | `O.env["NAME"]` (a `Subscript`, so `=`, `+=`, `del` work natively) |
| `$?` (P) | `O.last()` |

Word part kinds: `lit` (quoted literal), `bare` (unquoted source text: tilde if at word start, glob characters active), `env`, `env_default`, `status`, `value` (§8.1, lists allowed), `scalar` (§8.1 scalars only, used inside double quotes), and the brace parts (decision 109, S§5.3):

| xoxo | part |
|---|---|
| `{a,b{c,d}}`, `{1..3}` | `("brace", alt, alt, …)`: one `alt` (a tuple of parts) per word that `bracex` gives for the whole word, so there is no nesting and no sequence part: `f{,.bak}` is `("brace", (("bare", "f"),), (("bare", "f.bak"),))`; with no alternative the word expands to no word |

A word with such a part is never a constant. The parser puts this part only in words where braces count: not in a `NAME=value` prefix, and a command name or a redirection target that holds one is an error.

What counts as a glob in a `bare` part (`*`, `?`, a balanced `[…]`) is one pattern, `syntax.nodes.GLOB`: the parser uses it for "a glob cannot be a command name" and the lowering to decide that a word is constant. `runtime.expand` cannot import `syntax` and keeps a copy; a test keeps the two equal.

Holes become Python expressions inside the region's tree, so their scoping is Python's: a `$(…)` body is a lambda and, inside a class body, does not see the class's own names (like any lambda there). Accepted.

### 9.5 Statement wrapping (failure rules, OPEN-8 as decided in §17)

| Statement | Interactive top level | Elsewhere (scripts, blocks, functions) |
|---|---|---|
| U statement (list) | the expression, unchecked; `$?` is set by `run` | last operand wrapped: `A and O.check(B)`, single pipeline `O.check(P)` |
| U statement whose root is a value pipe ending in P | `O.display(expr)` | unchecked expression (its pipelines already raise per §9.3) |
| P expression statement | `O.display(expr)` | effect rule (below) |
| P expression statement that is a chain ending in U (`@ rows \|> json.dumps \|$ jq .`) | the expression, not displayed | `O.check(expr)` (decision 63; M6 left it unchecked: T7.0a) |
| `p &` | `O.start(…)` | same |

`O.check(v)` returns `v`, or raises `CommandError` when `v` is a failed `Result`. Never wrapped: `$ L` as a value, `![…]`, `!(…)`, non-last operands, a last operand that is `! p` (bash's `set -e` does not abort on an inverted status, whatever its place in the list), a tail `@ X`, the lists of `$(…)` (only its value counts, decision 18). The lists of a group are checked when the group is in the last operand of a checked statement, and only then (bash: a subshell inherits `set -e`, and `-e` is ignored in every operand of `&&`/`||` but the last, down into compound commands). M6 passed `checked` to every operand (`ULowering.ulist`), so `(false; echo in) || echo x` raised in a script: T7.0a. "Interactive top level" is the module body of a REPL entry; a block typed at the prompt is "elsewhere", and so is everything after a header colon, on its line or nested (M9 changes nothing here). `xoxo -c` and `xoxo FILE` are scripts. A script stopped by a `CommandError` exits with the failed command's status (decision 49); any other error gives 1.

Effect rule (spec §2): outside the interactive top level, an expression statement must be a call, `await`, `yield`, a U form (`$ L`, `![…]`, `!(…)`), a value pipe, a string or `...`. Anything else is a compile error with hint "prefix with `$ ` to run it as a command" (this catches `make`, `ls -la`, `wc -l @(f)` in a block). A bare `$(…)` statement is an error too (review C6); with its own message, "the output of `$(…)` is not used", and hint "run it with `$ cmd`, or keep it: `x = $(cmd)`" (the generic hint would make `$ $(cmd)`). A command in a block that is not a Python expression (`for i in range(2): echo hi`, `grep -r foo .`) is Python's "invalid syntax": `compiler.bash_forms.explain` (§11 "Bash forms") gives it the same hint when the statement is a command-like word followed by shell words up to the error, keeping Python's message; error path only, no SPEC change.

### 9.6 Lowering examples (seed of the golden table, §15.2)

```
ls -la | grep py                         (interactive)
  O.run([O.cmd(['ls', '-la']), O.cmd(['grep', 'py'])], joins=('|',))

test -d build || mkdir build && cd build (script)
  (O.run([O.cmd(['test', '-d', 'build'])]) or O.run([O.cmd(['mkdir', 'build'])])) \
      and O.check(O.run([O.cmd(['cd', 'build'])]))

echo "Hello $USER, you have @(len(todo)) items"
  O.run([O.cmd(['echo', O.word(('lit', 'Hello '), ('env', 'USER'), ('lit', ', you have '),
                               ('scalar', len(todo)), ('lit', ' items'))])])

n = $(git rev-list --count HEAD) |> int
  n = int(O.capture(lambda: O.run([O.cmd(['git', 'rev-list', '--count', 'HEAD'])])))

for f in Path("src").rglob("*.py"): $ wc -l @(f)
  for f in Path('src').rglob('*.py'):
      O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))

if $ git diff --quiet: print("clean")
  if O.run([O.cmd(['git', 'diff', '--quiet'])]):
      print('clean')

r = ![-oe make -j8]
  r = O.result(lambda: O.run([O.cmd(['make', '-j8'])]), capture='both')

j = !(make -j8)
  j = O.start([O.cmd(['make', '-j8'])])

ls -la |> .splitlines() |> len           (interactive)
  O.display(len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines()))

@ rows |> json.dumps |$ jq '.[] | .name'
  O.feed(json.dumps(rows), [O.cmd(['jq', '.[] | .name'])])

(cd src && make)
  O.subshell(lambda: O.run([O.cmd(['cd', 'src'])]) and O.run([O.cmd(['make'])]))

with open(p) as fh: for line in fh: print(line.rstrip())        (M9)
  with open(p) as fh:
      for line in fh:
          print(line.rstrip())

if a: if b: x()                                                 (M9)
else: y()
  if a:
      if b:
          x()
      else:
          y()

for f in fs: if f.is_file(): $ wc -l @(f)                       (M9, script)
  for f in fs:
      if f.is_file():
          O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))
```


## 10. Runtime

### 10.1 `Ops`: the ABI of generated code (`runtime.ops`)

One `Ops` instance per `Session`, injected as `__xoxo__` into every namespace the shell executes in. Signatures:

```python
class Ops:
    env: MutableMapping[str, object]               # the backend's typed environment
    def cmd(self, argv: list[str | list[str]], *, redirects: list[list[Redirect]] = (),
            env: list[tuple[str, str | list[str]]] = ()) -> Command
    def word(self, *parts: tuple[object, ...], glob: bool = True) -> list[str]
    # glob=False: the value of `NAME=value` (decision 45)
    def redir(self, fd: int, op: str, target: str | list[str] | int) -> list[Redirect]
    def run(self, cmds: list[Command], *, joins: tuple[str, ...] = (),
            capture: Literal["", "out", "err", "both"] = "",
            stdin: object = NO_STDIN, bang: bool = False) -> Result
    def feed(self, value: object, cmds: list[Command], **kw) -> Result   # x |$ p
    def start(self, cmds: list[Command], *, joins=(), capture="") -> Job   # p &, !(p)
    def text(self, result: Result) -> str          # check, then strip (§8.2)
    def check(self, value: T) -> T                 # raise CommandError on failed Result
    def capture(self, *thunks: Callable[[], Result],
                streams: Literal["out", "err", "both"] = "out",
                subshell: bool = True) -> str  # $(L), $(A; B); ${ L } without subshell
    def result(self, *thunks: Callable[[], Result],
               capture: Literal["", "out", "err", "both"] = "") -> Result  # ![L], ![A; B]
    def subshell(self, *thunks: Callable[[], object], stdin: object = NO_STDIN,
                 redirects=(), capture: Literal["", "out", "err", "both"] = ""
                 ) -> object                       # ( L; M ); stdin, capture: T7.0a
    def block(self, *thunks, stdin=NO_STDIN, redirects=(), capture="") -> object  # { L; M }
    def last(self) -> Result                       # $?
    def display(self, value: object) -> None       # REPL display rule: sys.displayhook
                                                   # (skips None, binds `_`, replaceable)
```

`run` does, in order: (1) build the backend command list: each `here` redirect (`<<< word`) is written to a temp file (the word and a newline) and becomes `Redirect(0, "r", tmp)`; then the wiring is added, to a command only for an fd that neither its own redirections nor a `|&` already route (spec §3.3: written redirections override the wiring): `|&` → `Redirect(2, "dup", 1)` on the left command; `capture="out"` → `Redirect(1, "w", tmp)` on the last command; `"err"` → `Redirect(2, "a", tmp)` on every command; a `stdin` value is written to a temp file (§8.3) and becomes `Redirect(0, "r", tmp)` on the first command. (2) `flush_std()`. (3) `backend.start(commands, background=False).wait()`. (4) read and delete temp files (in a `finally`, so also on `RedirectError` and ^C); build `Result`; apply `bang`; set `session.last_result`. (5) if `backend.take_exit()` is not `None` (the pipeline ran `exit`), raise `SystemExit(status)`; else return. `start` (M6) does (1)–(3) and leaves (4) to `Job.wait` (through the `finish` closure it gives the `Job`). Steps (1)–(2) and the building of the `Result` are one private class, `_Plan(session, cmds, joins, capture, stdin)` (its `files`, `wired` commands and `result(statuses)`), that `run` and `start` both use (T7.0b). The `capture` argument of `run` is used by value pipes (`capture="out"`, §9.3) and, through `start`, by `!(…)`; `![…]` and `$(…)` capture with `destination` instead (§10.3), so that the capture covers every command of the list.

Aliases (T21.3–T21.6, §10.8): before step (1), `run`, `start` and `feed` pass the expanded commands to `runtime.aliases.resolve` with the backend's lookup (`Backend.alias`). Command and pipeline aliases come back replaced and spliced, so the rest of the plan sees ordinary commands; a list alias or a function alias that is the whole pipeline of `run`/`feed` comes back as a `Group`, which `Ops` runs with `block` (its stdin, its redirections, its capture, `bang`, `$?`) instead of the backend; for `start`, or inside a larger pipeline, a list alias is an error and a function alias is left to the backend.

Every temp file of a pipeline is made inside `run`/`start`, never while words are expanded: an expansion error in a later word then leaves nothing behind, and a nested `$(…)` that runs during the expansion cannot remove the outer pipeline's files.

Words are expanded when `cmd`/`word`/`redir` are evaluated, which Python does left to right before `run` is called: all words of a pipeline are expanded before any command starts (review G12).

### 10.2 Expansion and conversions (`runtime.expand`, `runtime.convert`)

`expand_word(parts, env)`: first the brace product (the `brace` part; a nested one is handled too), giving part lists in which neighbouring `bare` (and `lit`) parts are merged, so that tilde sees `{~,/tmp}/x` and `--prefix={~/a,b}`; each list then goes through the steps below on its own, and is globbed only if it holds a glob. Then: tilde on a leading `bare` part and after an unquoted `=` in a `bare` part (decision 59: `--prefix=~/x`); substitute `env`, `env_default`, `status`, `value`, `scalar`; a list value multiplies the word like a brace expansion (spec §5.3); then glob if any `bare` part has `*`, `?` or a balanced `[…]`. Globbing is (decision 138) `wcmatch.glob.glob(pattern, flags=…)` (imported on the first glob), sorted, non-`bare` parts escaped by `wcmatch.glob.escape` (a backslash is an escape in its patterns; `bare` parts never hold one, since `\c` is a `lit` part); flags `GLOBSTAR`, plus `FOLLOW`, `DOTGLOB`, `IGNORECASE` from `config.globfollow`, `dotglob`, `nocaseglob`, read through `ExpandEnv.glob_options()` as `failglob` is. Never `BRACE` (braces are xoxo's, on the source parts), `GLOBTILDE` (tilde is xoxo's), `SPLIT`, `NEGATE`, `EXTGLOB` (decision 139), `MARK`, `MATCHBASE`, `NOUNIQUE`, `REALPATH`. A compat file (`tests/runtime/test_wcmatch_compat.py`) checks the class spans of the scanner, `nodes.GLOB` and `expand._GLOB` against `wcmatch.glob.translate`; the stdlib's rows of `tests/runtime/test_expand.py` pass unchanged. No match: an `ExpansionError`. A word containing `://` is not globbed (§17). Unset `$NAME`: `ExpansionError`. A glob in command position is an error (spec §5.1). A `NAME=value` value and a `<<<` word get tilde expansion at their start and substitutions, but no globbing (`glob=False`), and must give exactly one string, like a redirect target (decisions 45, 47). U uses the detyped string a child would see (`ls $PATH` is one argument; review G9). `convert.to_args` implements §8.1 (`bool`, `None` and `Result` are errors); `to_stdin_bytes` §8.3; `decode` uses UTF-8 with `surrogateescape`.

### 10.3 Destination, captures and subshells (`runtime.streams`, `runtime.subshell`)

`destination(redirects)` is a context manager: `flush_std()`, then for each `Redirect` in the written order `saved = os.dup(fd)` and `os.dup2` of the opened target (`r` read-only on fd 0, `w` truncating, `a` appending) or, for `dup`, of the fd it merges into; on exit flush and restore in reverse. (M5 took `{fd: path}`, which is all `$(…)` needs; groups need the modes, M6.) Group redirections are applied by xoxo, so their dups follow bash's order (`( … ) 2>&1 > f` leaves stderr on the terminal), while a command's follow xonsh's (decision 28, decision 50). Child processes inherit the swapped descriptor at start (E4), so a background job keeps the destination it started with (spec §3.3). Python's `print`, callable aliases and `os.system` follow it.

- `capture(*thunks, streams)`: the thunks in a subshell under `destination(…)` (each in turn, the value of the last, a `Result`: the parser guarantees `L` ends in U): `"out"` → `[Redirect(1, "w", tmp)]`; `"both"` → that plus `Redirect(2, "dup", 1)` (one file, so the order is exact); `"err"` → `[Redirect(2, "w", tmp)]`. Then raise `CommandError` when the value failed, else return the stripped text of `tmp` (spec §4.1, §4.3, §12). M5's pass-through of a non-`Result` value goes (decision 57).
- `Ops.result(*thunks, capture)`: the thunks run in turn (`![A; B]`), the value is the last one's; no subshell (a `cd` inside `![…]` stays); with `capture=""` it returns `thunk()`. Otherwise the thunk runs under `destination` with fd 1 and/or fd 2 to their own temp files (`"w"` each, so `![-oe …]` keeps them apart), and the value is a new `Result` with the list's statuses and `cmd` and the decoded texts as `.out`/`.err`, built by `Ops`. Never raises on failure (decision 18); `$?` stays the last pipeline's `Result`, so `$?.out` is not captured even right after `![-o …]`.
- `Ops.subshell(*thunks, stdin, redirects, capture)` (M6; `stdin` and `capture` T7.0a): the thunks in turn under `subshell(backend)` and `destination(redirects)`, returning the value of the last thunk. `stdin` is written to a temp file (§8.3 bytes) and becomes `Redirect(0, "r", tmp)` ahead of the group's own redirections; `capture` wraps the whole as `Ops.result` does (one private helper shared by both, so the two never differ). `Ops.capture` and `Ops.subshell` both use `_in_subshell`, which turns a `SystemExit` from `exit` (raised by `run`, which already cleared the backend's pending exit) into a `Result` with that status: `$(exit 3)` fails, `(exit 3)` is `<returncode=3>`.
- `runtime.subshell.subshell(backend)`: snapshot cwd, the environment, dirstack and umask; restore all on exit, also on an exception. The environment is restored in place (xonsh holds references to the mapping): added names deleted, changed ones set back. Snapshot values are kept by reference, except mutable containers (`$PATH` is an `EnvPath`), which are deep-copied so that `$PATH.append(…)` is undone (`copy.copy` is not enough: `EnvPath` shares its list with its copy); a container that cannot be copied is kept by reference. Most of the cost that remains (6.9 ms per `$(…)` on xonsh's 168 variables, M6 review) is xonsh's `EnvPath.__eq__`, which expands every path, in the comparison that decides what to restore. Accepted (execution speed is not a goal); if it ever matters, the remedy is a backend `env_snapshot()` / `env_restore(snapshot)` pair over xonsh's raw stored values, which never builds an `EnvPath`. (M5 deep-copied every value: 9.3 ms per `$(…)` on xonsh's 277 variables, and `PROMPT_FIELDS` cannot be deep-copied; M5 review.)

Redirections of a group may be `<`, `<<<`, `>`, `>>`, `2>`, `2>>`, `&>`, `&>>`, `2>&1`, `1>&2` (review G2: the destination is a triple of fds; a `<<<` string is written to a temp file first, as in `run`).

Temp files live in one private directory per session (`streams.TempDir`: `tempfile.mkdtemp(prefix="xoxo-")` on first use, so a session that needs none makes none; removed by `Session.close`, which `interpreter.startup` registers with `atexit`). Each pipeline tracks its own files in a `TempFiles` and removes them when it ends. `atexit` does not run when the process dies of a signal: a script killed by SIGTERM or SIGHUP leaves its directory today (M6 review); T7.8 installs handlers. The unit tests make sessions without `Session.close` and leave about 47 empty `/tmp/xoxo-*` directories per run, e2e about 3 (T7.0b points `tempfile.tempdir` at pytest's own temp dir).

### 10.4 Session state (`runtime.session`)

`Session(backend, namespace)` holds `last_result: Result` (initially `<returncode=0>`), the `Ops` instance and the temp directory. There is one session per process. `last_result` is written in four places (`Ops.run`, `Job.wait` through `Ops.start`, `Ops.reset`, and the REPL on ^C); it is a property whose setter also sets `$LAST_RETURN_CODE` (decision 55; set once at creation too), so they stay one. `$LAST_RETURN_CODE` is excluded from the subshell's restore (§10.3): `$(false)` must leave it at 1, as it leaves `$?`.

### 10.5 The seam: `Backend` (`runtime.backend`)

```python
class Proc(Protocol):
    pids: tuple[int, ...]
    job_number: int | None                  # M7: the runtime's number of a background
                                            # start (`jobs`, `fg %N`), else None
    not_found: int | None                   # M8 (T8.0a): index of the command the
                                            # runtime could not find; nothing started
    not_found_name: str | None              # T15.4: the name looked for when it is not
                                            # that command's first word (`command NAME`)
    def wait(self) -> tuple[int, ...]       # per-command statuses, normalized:
                                            # signal n → 128+n; not started → 127;
                                            # stopped (^Z) → 148
    @property
    def done(self) -> bool

class Backend(Protocol):
    def start(self, commands: Sequence[Command], *, background: bool) -> Proc
        # commands joined by `|`, redirects "r"/"w"/"a"/"dup" only; raises
        # RedirectError when a target cannot be opened or the redirections cannot run
    @property
    def env(self) -> MutableMapping[str, object]     # typed values ($PATH is a list)
    def env_str(self, name: str) -> str | None       # the string a child process sees
    @property
    def dirstack(self) -> list[str]                  # mutable, for subshell()
    def chdir(self, path: str) -> None               # os.chdir + $PWD/$OLDPWD
    def sync_pwd(self) -> None                       # $PWD = os.getcwd() unless it names the same directory (T21.10)
    def take_exit(self) -> int | None                # pending `exit` status, cleared
    def setup_interactive(self) -> None              # terminal ownership, job control
    def command_names(self) -> Mapping[str, Literal["alias", "executable"]]
        # called from the completion and warm-up threads (§13.7): must be thread-safe
    def env_doc(self, name: str) -> str | None       # M4: description of a variable
    def job_mark(self, number: int) -> str           # M7: `+`, `-` or a space (`jobs`)
    def stopped_jobs(self) -> int                    # M7: ^D asks first when > 0
    def hangup_jobs(self) -> None                    # M7: SIGHUP to every job (T7.8)
    def define_source(self, name: str, run: Callable[[Sequence[str]], int]) -> None
        # M11 (T11.5): `NAME ARGS…` calls run(ARGS) on the main thread and
        # gives its status; the runner (shell) says what is wrong (decision 100).
        # NAME is `source` or `source-xoxo` (decision 118); it joins `command`'s builtins
    def define_builtin(self, name: str,
                       run: Callable[[Sequence[str]], tuple[str | None, str | None, int]]) -> None
        # T15.7: `NAME ARGS…` returns run(ARGS) (out, err, status; None for an
        # empty stream); NAME joins the builtins of `command` (`shopt`, decision 117)
    def runtime_builtins(self) -> frozenset[str]     # M11 (T11.3): names the
        # runtime put in `builtins` for itself (xonsh's `events`, `printx`, …), which
        # completion leaves out; `aliases` is not one of them
    def alias(self, name: str) -> TextAlias | FunctionAlias | None
        # T21.3 (§10.8): what `runtime.aliases.resolve` needs: a string or list alias,
        # a user's function alias, or None (no alias, a builtin, another callable)
    def set_alias_hooks(self, compile: Callable[[str, str], TextAlias],
                        report: Callable[[BaseException, TextIO], None]) -> None
        # T21.3: how the table compiles a string alias and reports an exception
        # raised in xonsh's thread; set by `start_session` before the rc file runs
    def alias_entries(self) -> dict[str, TextAlias | str]
    def set_alias(self, name: str, text: str) -> None   # `aliases[name] = text`
    def remove_alias(self, name: str) -> Literal["removed", "missing", "builtin"]
        # T21.5: what `alias` and `unalias` need (the aliases that are not builtins;
        # a non-text one is the words that say what it is: `a Python function`)
```

`start` (T21.3): every command's first word that names a text alias is passed to xonsh as not an alias (`Ops` resolved text aliases before; a name left is one already expanded, `alias ls='ls --color'`); a function alias is not marked (xonsh runs it in its thread when it is not alone, T21.6).

This is the only interface between xoxo and a process runtime. It is data-only and path/fd-based (Oils study §7): no xonsh object reaches generated code or users.

M7 wrote the not-found line inside `XonshBackend.start` (T7.7). The M7 review moves it to `Ops` (T8.0a, decision 73): the backend says which command it could not find (`Proc.not_found`, and `Proc.not_found_name` for `command NAME`) and starts nothing; `Ops` writes the message, with its hint, where that command's stderr goes. User-facing text then comes from one layer, and a second backend cannot word it differently.

### 10.6 `XonshBackend` (`runtime.xonsh_backend`)

| Method | xonsh internals used |
|---|---|
| `__init__(namespace)` | `xonsh.built_ins.XSH.load(ctx=namespace, execer=xonsh.execer.Execer(filename="<xonsh>"))`; then pins `XONSH_SUBPROC_CMD_RAISE_ERROR=False`, `XONSH_CAPTURE_ALWAYS=False` (these change what `hiddenobject` does) and `XONSH_INTERACTIVE=False` until `setup_interactive` (M6: xonsh printed a job-information dict for every background job of a script otherwise). T7.0d also removed the 13 decorator aliases (`@thread`, `@json`, `@error_raise`, … : every alias whose name starts with `@`) from `XSH.aliases` (decision 64), and T7.1 adds `source-xonsh` as a second name for xonsh's `source` (decision 56); T11.5 then replaces `source` by xoxo's (`define_source`, §12 "`source`"). xonsh's `Execer` stays `XSH.execer` for xonsh's own needs (string aliases, `source`), so xonsh code is never parsed as xoxo (review R5). No `.xonshrc`, no xontribs. |
| `start` | build `cmds`: each `Command` → `[*argv, *redir_tuples]`, joined by `"\|"`, plus `"&"` when background; `Redirect` → `("<", p)`, `(">", p)`, `(">>", p)`, `("2>", p)`, `("2>>", p)`, `("2>&1",)`, `("1>&2",)`; `envs` parallel to `cmds` (xonsh indexes it by position in `cmds`, so `"\|"` and `"&"` entries get `None`; each command gets `dict(c.env) or None`); `xonsh.procs.specs.run_subproc(cmds, captured="hiddenobject", envs=envs)`. `XonshError` from opening a target → `RedirectError` (message without xonsh's `xonsh: ` prefix). xonsh also raises `XonshError` ("Multiple redirections for stdout", "Multiple inputs for stdin") for a stdout redirect on a command before `\|`, a stdin redirect after one, and one fd redirected twice; the parser rejects those first (decision 46), so this path is a fallback. Dups as xonsh runs them: `2>&1` → stderr follows stdout's final target; `1>&2` → stdout goes to the stderr the command started with, whatever the order (decision 28). `run_subproc` raises `SystemExit` after `exit` (leaving `XSH.exit` set): caught, `start` returns a finished proc with that status, and `take_exit` reports it. Returns `XonshProc(cp)`. |
| `XonshProc.wait` | joins the drain thread (below), then `cp.end()`; `cp.proc is None` (xonsh started nothing, e.g. a command not found anywhere in the pipeline) → `(127,) * len(commands)`; else `cp.pipestatus` with negative `-n` → `128+n`, `None` (stopped) → 148. M11 review: in a pipeline of two or more commands xonsh reaps the last process twice, so under load its status can read 0. The main thread's `xonsh.procs.jobs.wait_for_active_job` reaps it with a raw `os.waitpid` (`proc_untraced_waitpid`) and then sets `proc.returncode`. Meanwhile `PrevProcCloser`'s thread calls `proc.poll()`, whose `waitpid` gets ECHILD, and CPython's `Popen` then sets `returncode = 0` (its fallback for an unknown status). The review measured `sh -c 'exit 2' \| cat \| sh -c 'exit 5'` 400 times with 12 busy loops on 8 cores: `(2, 0, 0)` 10 times, never unloaded. (T12.0a, built) `_install_locked_waitpid` (once per process, in `XonshBackend.__init__`) wraps `proc_untraced_waitpid`; it holds that `Popen`'s `_waitpid_lock` across the `waitpid` and the assignment, so a concurrent `poll()` returns `None` and tries again. |
| `XonshProc.drain_in_background` (T22.0e) | a background pipeline whose last command is a callable alias (`ProcProxyThread`, `spec.captured_stdout` set) has its output in a pipe that only `cp.end()` reads (`tee_stdout`), and a background job reaches `end()` at `wait`: until then nothing reached the terminal (`f &` then `sleep 1` printed nothing). `start` runs `for _ in cp.tee_stdout()` in a daemon thread for such a job; `wait` joins it before `end()`. A redirected alias (`f > out &`) has no `captured_stdout` and a pipeline ending in another command (`f \| cat &`) was never affected. |
| `env`, `env_str` | `XSH.env`, `XSH.env.get_detyped(name)` |
| `dirstack` | `xonsh.dirstack.DIRSTACK` |
| `chdir` | `os.chdir(path)`; `XSH.env["OLDPWD"]` = previous cwd, `XSH.env["PWD"] = os.getcwd()` |
| `sync_pwd` (T21.10) | if `$PWD` is not an absolute path with `os.path.samefile($PWD, os.getcwd())` (an `OSError`, e.g. a removed cwd, keeps `$PWD`), `XSH.env["PWD"] = os.getcwd()`; `$OLDPWD` untouched, no `on_chdir` (interim, decision 143). Run before each prompt (`Repl.run`), by the `cd`, `pushd`, `popd` and `dirs` wrappers, and (T23.0b) by `Ops`: when a word reads `$PWD` (`_ExpansionEnv.env_str`), when Python code reads or writes `$NAME` (`Ops.env`, for every name; the sync runs before an assignment to `$PWD`, so it is stored, but the next read syncs again: `$PWD = "/x"` then `print($PWD)` prints the real directory), and before a pipeline starts (`run`, which `feed` calls, and `start`), so a script sees a bare `os.chdir` at once. `@.env["PWD"]` reads the backend directly and is not synced. The subshell restore keeps the logical `$PWD` through `_restore_env`. |
| `take_exit` | read `XSH.exit`, set it to `None` |
| `setup_interactive` | `xonsh.main._setup_controlling_terminal()` (private), `xonsh.procs.jobs.ignore_sigtstp()`, `XSH.env["XONSH_INTERACTIVE"] = True` (E8) |
| `command_names` | `XSH.commands_cache.all_commands` (keys) and `XSH.aliases`, under a lock: `CommandsCache.update_cache` is check-then-rebuild with no lock (it records the new `$PATH` mtimes and alias checksum before the new dict is built), so a second caller meanwhile gets the old, possibly empty, dict. xoxo's own calls are the only concurrent ones: its execution path never reaches the cache (`captured="hiddenobject"` short-circuits `predict_threadable`), and the cache only replaces its dict whole, so the GIL keeps every read consistent. |
| `env_doc` | `XSH.env.get_docs(name).doc` when the variable is documented, else `None` (M4) |
| not found (T7.7) | before `run_subproc`, each command's first word: an alias (`XSH.aliases`), else `xonsh.procs.executables.locate_executable(name)` (the function xonsh launches with: the file itself for a name with `/`, else a stat per `$PATH` entry; not the commands cache, so the two cannot disagree), else `AUTO_CD` on a lone directory. A path that exists but cannot run is left to xonsh ("permission denied"). `$SUGGEST_COMMANDS` and `$XONSH_SHOW_TRACEBACK` are pinned False (xonsh's suggestions and its "For full traceback" line). Until T8.0a the backend writes the line itself; then it returns `_ExitedProc(127, …, not_found=i)`. |
| job notices (T7.5) | `xonsh.procs.jobs.print_one_job` wrapped once, silent while `start` runs a background pipeline (`add_job` prints a job dict when interactive); `job_number`: the key of `get_jobs()` whose `pipeline` is the started one; `job_mark`: `format_job_string("posix")`'s rule over `get_tasks()`; `stopped_jobs`: jobs whose status is "stopped" or "suspended"; `hangup_jobs`: `hup_all_jobs()` |
| builtins (M8, T8.0; moved by T15.5 to `runtime.xonsh_builtins`) | `XSH.aliases["history"]` deleted (decision 72); `cd` wrapped to print the new directory after `cd -` (decision 75); `jobs`, `fg`, `bg` replaced by xoxo functions over xonsh's job table that print bash's lines, accept `%N`, and `fg` returns the job's status (decision 74). Each pinned by a compat row. |
| `command` (T15.4, decision 114) | `XSH.aliases["command"]` is a method answering `-v` and `-V` (it returns `None` for an empty stream: an empty string writes a line break). `start` asks `Builtins.through_command` (`command_builtin.through`) to rewrite each `command [--] NAME ARGS…` before the not-found check: NAME alone when it is a builtin (an alias that was a function when `__init__` ended: `cd`, `source`, `jobs`, `which`, …), else the path `locate_executable` finds, else the command is not found and `not_found_name` is NAME. xonsh's own string aliases (`ls`, `grep`) are therefore skipped. An alias text that holds `command NAME …` is expanded by xonsh after `start`, so it reaches the method, which says it cannot run it. |

| aliases (T21.3, §10.8) | `XSH.load(…, aliases=XoxoAliases(make_default_aliases()))` (xonsh's `CommandsCache` takes the given table; `builtins.aliases` is then the same object); `alias(name)` is `XoxoAliases.view(name)`; in `start`, a first word that names a text alias becomes `Unaliased(word)` (a `str` subclass) before `run_subproc`, and the not-found check (T7.7) treats it as no alias. Compat rows: `XSH.load` keeps the given table, `resolve_alias` calls `XSH.aliases.get(cmd, None, decorators=…)`, `FuncAlias.func`, `run_alias_by_params`, `parse_proxy_return`, the default table holds no `str`. |

`cd`, `exit`, `jobs`, `fg`, `bg`, `pushd`, `popd`, … are xonsh aliases, resolved by `run_subproc` like any command (E7); `alias` and `unalias` are xoxo's (T21.5, §10.8). The ones xoxo wrote or wrapped (`cd`, `jobs`, `fg`, `bg`, `source`, `command`, `shopt`) live in `runtime.xonsh_builtins` (decision 115), with their pure rules in `runtime.jobs` and `runtime.command_builtin`; `XonshBackend` keeps starting processes, the environment and the notices. xonsh's decorator aliases are not part of xoxo (decision 58): `Builtins.__init__` deletes every alias whose name starts with `@` (decision 64), so `$ @thread echo hi` is a command not found and completion does not offer them.

`tests/backend/test_xonsh_compat.py` fails loudly when any of these change: xonsh version, the `run_subproc` signature, `CommandPipeline.end/proc/pipestatus/returncode`, `locate_executable`, `print_one_job`, `get_jobs`/`get_tasks`, `hup_all_jobs`, each redirect tuple form above, `XSH.exit`, `DIRSTACK`, `_setup_controlling_terminal`, `ignore_sigtstp`, `commands_cache.all_commands`, the behaviour "uncaptured last command of a `hiddenobject` pipeline inherits fd 1", the dup orders of decision 28 and the refusals of decision 46 (when xonsh starts accepting one, the parser check can go).


### 10.7 `@.` (`runtime.at_session`, T16.1, decision 119)

`start_session` binds `AtSession(backend, lambda: session.last_result)` as `__xoxo_at__` next to `__xoxo__`; the scanner reads `@.name` (§7.4), the parser makes the `@` a `Session` piece and `prewrite` writes `__xoxo_at__` for it (§9.2), so the generated code is plain attribute access. The module imports `Backend` and `Result` only: no xonsh object is reachable from `@.` (the `xreset` row, principle 3). `lastcmd` is the same object as `$?` (`Ops.last()`). `EnvView` is a `MutableMapping` over `Backend.env`; `swap` records the previous values (or their absence) and restores them in a `finally`. `InlineImporter` returns a module proxy (`__getattr__`, `__setattr__`, `__delattr__` and a `__class__` property forwarded to the module, so `isinstance(…, ModuleType)` and `inspect.getsource` hold) so that `@.imp.xml.etree.ElementTree` works without a prior `import xml.etree`; attributes that are modules stay proxied. The proxy is not `sys.modules[name]`: `importlib.reload` takes that. Completion (§13.5) knows these classes statically.

Accepted by the M16 review (deviations of T16.1): `completion` imports `runtime.at_session` (§5.2; it imports the `Backend` protocol and `runtime.types` only, so the completion process loads no runtime); `swap` takes keywords only (xonsh's also takes a mapping); `@.` in an f-string field (`f"{@.env['X']}"`), which the task did not list. Left by M16 (planned): the proxy is not seen as a module (T17.0b: fixed, `@.imp.sys.x = 1`, `isinstance`, `inspect.getsource`); `@.env["NOPE"]` is a plain `KeyError(name)` (T17.0c: fixed); `env` and `imp` were slots, so completion showed them as `member_descriptor` (T17.0d: fixed, read-only properties as `lastcmd`).

### 10.8 Aliases (`runtime.aliases`, decisions 135–137; designed 2026-11-22, `notes/2026-11-22_aliases-globs-design.md`; T21.3–T21.6 built)

S§13.1 is the language; this is where each part lives. xonsh keeps the table (one object) and runs builtins and other callables; xoxo compiles string aliases and resolves every text alias itself, before the backend, so that xonsh's `eval_alias` (and its `expand_path` over a list's words) never sees one.

**The table** (`runtime.xonsh_aliases.XoxoAliases`, a subclass of xonsh's `Aliases`): given to `XSH.load(aliases=…)` with xonsh's default entries, so `aliases`, `XSH.aliases`, `source-xonsh` files and `source-bash` write through it. `__setitem__`: a `str` (also the `"alias"` of xonsh's dict form) goes to the compile hook and the `TextAlias` it returns is stored; a list or tuple of strings is stored as xonsh does and seen by `view` as a command alias with literal words; a Python function becomes xonsh's `FuncAlias` as before. `get` hands xonsh a guarded copy (`_Guarded`, same signature as `FuncAlias.__call__`) of a user's function, so that in xonsh's thread an exception goes to the report hook (`report`'s rendering on the stage's stderr: a traceback, a `CommandError`'s lines; status 1, or the `CommandError`'s status) instead of xonsh's `Exception in thread {…}` line. A function is the user's unless it is the object that was stored when the backend installed its builtins or when `define_source`/`define_builtin` ran (`mark_system`, by name and identity): `aliases["cd"] = f` is the user's, xonsh's own `which` is not. Before `set_alias_hooks` (only xonsh's defaults are set then) a `str` is refused (`TypeError`), which the default table never holds (compat row). `get(key)` answers `default` for an `Unaliased` name; otherwise xonsh's. A stored `TextAlias` reached from xonsh's own code (a `source-xonsh` file running `ll`) gets, from `get`, a runner that says "an alias of xoxo cannot be run from xonsh code yet" (status 1); T21.4 did not change that (the group runs only through `Ops`); 137's limits apply there. `__or__`/`__ror__` return the subclass. `view(name)` answers `Backend.alias`: the `TextAlias`; a `TextAlias(kind="command")` built from a list; a `FunctionAlias(name, call)` for a `FuncAlias` not in `Builtins.names` (its `call(args, stdin_redirected) -> int` runs `run_alias_by_params(func, {"args": args, "stdin": sys.stdin if stdin_redirected else None, "stdout": sys.stdout, "stderr": sys.stderr, "spec": None, "stack": None, "alias_name": name, …})` and reads the return with `parse_proxy_return`'s rules, on `sys.stdout` and `sys.stderr`); None for everything else (builtins, `ExecAlias`, `ForeignShellExecAlias`, argparse aliases, other callables).

**Compiling** (`interpreter.aliases.AliasHooks.compile` → `compiler.compile_alias`): `SourceFile(f"<alias {name}>", text)`, registered like an input (`linecache`, `_SOURCES`), parsed with default U; refused (`XoxoSyntaxError` at the offending span): a P statement (hint: a function alias), `&` (hint: `NAME &` when it runs), `@@`/`$$`, nothing but blanks and comments, a list ending in P. The kind: `command` (one statement, one list, one operand, one stage, one element, a `UCommand`, no `!`), `pipeline` (the same with two or more `UCommand` elements), `list` otherwise. The module defines `__xoxo_alias__(__xoxo_args__)`: for `command` and `pipeline` it returns `(cmds, joins)` built by `O.cmd` with `__xoxo_args__` as the last command's last argv item (`O.cmd` takes `list[str]` items as already expanded); for `list` it runs the lists as `O.block` would, with `__xoxo_args__` appended to the last command of the last list, and returns the last `Result`; `takes_args` is False when that last element is a group. The code runs in the session's namespace (`exec` once, the function kept): `@(x)` reads the top level's `x` when the alias runs.

**Resolving** (`runtime.aliases.resolve(cmds, joins, lookup, *, running, whole)`), pure: for each command, while its first word names a text alias not yet expanded in this chain and not in `running`: `command` → its `Command` with the user's words appended, redirections and env after the alias's; `pipeline` → its commands spliced in (the user's words and redirections on the last, the user's env on each), the joins merged; `list` → if `whole` and the pipeline is this one command, a `Group(run=lambda: build(args), redirects, env, name)`, else an error (`AliasError`, a `CommandError`-like report with status 2: "`NAME` is an alias of several commands (`TEXT`): it is a whole pipeline, like a group", hint "capture it: `$(NAME) |$ …`"). A `FunctionAlias` with `whole` and alone → a `Group` too; else left to the backend. More than 100 expansions in one chain (only possible with that many aliases, since a name is expanded once): an error naming the first and the last. `a → b → a` stops at the second `a`, which runs as a program (bash). A name left unexpanded because it is in the chain or in `running` comes out as `Unaliased`, whatever its kind (without that mark a function alias that runs its own name would be called again through xonsh's table); an `Unaliased` name whose builtin the user replaced (`aliases["cd"] = mycd`, `alias cd='cd /tmp && pwd'`) runs that builtin, the entry `mark_system` kept, and so does `command NAME` (decision 142, T22.0a: `XoxoAliases.get` answers `eval_alias` of the `_system` entry; `command NAME` marks NAME of a builtin the same way; `_not_found` counts such a name as found). The guarded copy that xonsh's thread runs adds its name to `running` for the call (a `ContextVar` starts empty in a new thread). `running` is a `ContextVar` of the names whose body or function is running (set by `Ops` around a `Group`), so a body's own name is no alias inside it. `whole` is True for `run` and `feed`, False for `start` (`&`, `!(…)`). `NAME=v` before a `Group`: `Ops` sets the variables for its duration and restores them (`at_session`'s swap rule). A `Group` from a list alias given words when `takes_args` is False: an error naming the alias.

**Builtins** (T21.5, decision 136): `alias` and `unalias` are `define_builtin` runners in `interpreter.aliases` (S§13.1), joining `Builtins.names`; the not-found hint for `alias` goes; `command -v NAME` prints `alias NAME='TEXT'` from `TextAlias.text` (a `'` as bash writes it); the LSP's `SESSION_COMMANDS` gains the two (35). Alone in a whole pipeline, a `define_builtin` builtin, a `define_source` source or one of xonsh's `MAIN_THREAD_BUILTINS` (`cd`, `which`, `source-bash`, …) runs as a `Group` on the main thread, like a function alias (decision 145): `XonshBackend.alias` gives it as a `FunctionAlias` while the table holds xoxo's entry.

**What does not change**: completion lists aliases as commands and completes an alias's arguments as typed (§13.3; expanding a command alias for carapace is a later improvement); highlighting; `which` (xonsh's) shows the table's value (for a text alias its text, through `TextAlias.__iter__`: xonsh joins the items of an entry that is not callable, and a `TextAlias` made it raise `TypeError`; T22.0b, planned). `aliases | {…}` gives a `XoxoAliases` whose new strings are compiled (T22.0d, planned: today xonsh's `Aliases(new_dict)` splits them into list aliases).

## 11. Errors and source positions

| Error | Where it is raised | What the user sees |
|---|---|---|
| Scanner/parser diagnostic | `XoxoSyntaxError` | `File "<xoxo-3>", line 1` + source line + carets under the span + `xoxo: <message>` + `hint: …` |
| Python syntax error in a P region | `ast.parse`, mapped by `PosMap` | same format; sentinel names stripped from the message; M9 (T9.3): `on line N` in the message mapped to the source line |
| Nesting plan (M9; T12.3: the column errors E1–E4 of §8.1, decision 93's error removed) | `syntax.nesting`, raised by the parser | same format as a scanner diagnostic |
| Static check (effect, `it`, captures, `&`, …) | `compiler.checks` / parser | same format |
| `CommandError` | `Ops.check`, `Ops.text`, `Ops.capture` | top level: one line `xoxo: make -j8: exit status 2`; in a block, plus the innermost xoxo frame's source line and carets |
| `ExpansionError` / `RedirectError` | `runtime.expand`, backend | one line + the command's source line and carets |
| any other exception | user code | traceback with frames inside `xoxo/` removed; xoxo source lines from `linecache`; columns already in source coordinates (E5) |
| `KeyboardInterrupt` during a statement | | `^C`; `$?` = 130 |

`interpreter.errors.report(exc, *, interactive)` finds the innermost frame whose filename is a registered xoxo source and uses its `co_positions()` entry at `tb_lasti // 2` (one entry per 2-byte code unit since 3.11; columns in UTF-8 bytes) for the carets; when `tb_lasti` is negative or the entry has no line, the frame's `tb_lineno` and its whole line. One renderer, `syntax.diagnostics.location_lines`, draws the carets of syntax and run-time errors. "One line at the interactive top level" means: the innermost xoxo frame is the module's code (`co_name == "<module>"`); a failure inside a nested `$(…)` or a group (a lambda) at the prompt gets carets too, which is accepted (M5 review). Checked on Python 3.12, 3.13 and 3.14 (M5 review): the same reports, and Python's own carets in tracebacks land on the xoxo source.


### Bash forms (M14; built: compile errors T14.1, not-found line T14.2)

What a bash or zsh user types out of habit is already an error in xoxo, or (`$((…))`) a command that fails. M14 makes the report say so, in one message and one hint, without changing what runs. Two places, both on an error path, so valid input and the per-keystroke paths (scanner, `status()`, highlighting, completion) are untouched:

- **Compile errors** (`compiler.bash_forms.explain(error) -> XoxoSyntaxError`, T14.1): `compile_xoxo` passes every `XoxoSyntaxError` of parsing and lowering through it. It reads the source line that holds the diagnostic's start (and the text at the span) and returns a new error at the same span with the row's message and hint, or the error unchanged. Pure, standard library only; a row matches only the shape in its first column, so a valid line never reaches it and an unrelated error keeps Python's or the scanner's message.
- **The not-found line** (`runtime.notfound`, decision 73, T14.2): more names in its table, and two shapes of name.

| Input (example) | Today | Message | Hint |
|---|---|---|---|
| `for f in *; do echo $f; done` (line starts with `for`, `; do` follows, or `do` starts the next non-blank line) | "invalid syntax" | bash's `for … do … done` is not xoxo | `for f in …: $ echo @(f)` (the user's loop name and first command) |
| `while true; do …; done` (line starts with `while`, `; do` follows, or `do` starts the next non-blank line; `while [ … ]` alone) | "invalid syntax" | bash's `while … do … done` is not xoxo | `while $ true: …` (the user's condition) |
| `if [ -f x ]; then echo y; fi`, `if cmd; then …` (`if`/`elif`, `; then` or `then` starting the next non-blank line; `if [ … ]` alone) | "invalid syntax. Perhaps you forgot a comma?" | bash's `if … then … fi` is not xoxo | `if $ test -f x: …` (`[ … ]` and `[[ … ]]` become `test …`; another condition `$ cmd`) |
| `case $x in a) …;; esac` (line starts with `case`), or `case $x in` then a pattern line `  a) …` (a `case WORD in` line within 50 lines above, no `esac` between) | "unmatched `)`" | bash's `case … esac` is not xoxo | `match x:` then `case "a": …` on the next lines |
| `function g { …; }`, `function g() {`, `g() { …; }` | "`(` inside a word", "invalid syntax", or `function` not found | bash's function definition is not xoxo | `def g(): $ …` |
| ``echo `date` `` | "backquotes: not implemented yet" | backquotes are reserved | `$(date)` |
| `cat <<EOF` (`<<` glued to a word, or `<<-`) | "`<` needs a target" | no heredocs | `cat <<< """…"""` (a triple-quoted string may span lines) |
| `echo ${#HOME}` | "malformed `${…}`", or "`$` must be followed by …" | `${#NAME}` is bash's length | `@(len($HOME))` |
| `type ls` (`type` and words, no `=`: Python's soft keyword) | "invalid syntax" | `type` starts a Python type alias | `which ls` says what a name runs |
| `for (( i=0; i<3; i++ )); do …; done` (`for ((`, then `; do` or `do` on the next line) | "Maybe you meant '=='" | bash's `for … do … done` is not xoxo | `for i in range(…): …` (the name from `(( NAME=`) |
| `select x in a b; do …; done` | `select` not found | (the not-found line) | no `select`: print the choices, then `input()` |
| `until false; do …; done` | `until` not found | (the not-found line) | `while not $ false: …` |
| `function g { … }` reaching the backend | `function` not found | (the not-found line) | `def g(): $ …` |
| `[[ -f x ]]` | `[[` not found | (the not-found line) | `test -f x` or `[ -f x ]` |
| `local a=1`, `declare`, `typeset` | not found | (the not-found line) | a variable is Python's: `a = 1`; `$NAME = …` for the environment |
| `set -e` | not found | (the not-found line) | a script already stops at a failed command (SPEC §9.2) |
| `$ 1+2` (a name that Python reads as arithmetic with a number) | `1+2` not found | (the not-found line) | arithmetic is Python's: `@(1+2)` |
| `d["a"]`, `d.x` at the prompt (a name bound in the namespace, then `[` or `.`) | `d[a]` not found | (the not-found line) | `d` is a Python name: `@ ` before the line for its value |

`do`, `done`, `then`, `fi`, `esac` and `}` get no hint: at the prompt a bash line runs statement by statement, and the hint is on the line of its first word. The arithmetic shape is a name that `ast.parse(name, mode="eval")` reads as a tree of `BinOp`/`UnaryOp` over numbers and names with at least one number, so `docker-compose` or `git-lfs` (a `-` between two names) get none. Wording is the implementer's within one line each; examples in hints use the user's own words when they are at hand (the loop name, the function name, the test's words), else the table's.

Built by T15.0a (M14 review): bash's other layout. `explain` also reads the next non-blank line: a `for NAME in …`, `while …`, `if …` or `elif …` header with no header colon and no `; do`/`; then`, whose next line is `do`/`then` (alone, or followed by a blank or `;`), gets the one-line row's message and hint (`for` takes its first command from the rest of the `do` line, else `…`). A header whose condition is `[ … ]` or `[[ … ]]` and has no colon gets it with no `then`/`do` at all (the prompt's case; `[ a ] and [ b ]` and `[a, b]` are not that shape). A line that starts with a pattern (`a)`, `(a)`, `*)`) under a `case WORD in` line (at most 50 lines up, no `esac` between) gets the `case` row at its own span. Built by T15.0c: `for (( … ))` (the `for` row) and `select` (a not-found hint). `$(( 1 + 2 ))` (blanks): T15.0b, dropped: T15.4 makes `$((` a scanner error, decision 111. Accepted as built: the spans (the error's own, but the bash word for heredocs, `${#NAME}` and `type`), `function g { … }` through the not-found line, the hints' wording.

Built by T16.0c (M15 review): a `for NAME in REST` or `while REST` header that is the last non-blank line of the source, with no header colon and no `; do`, gets the one-line row (body `…`) when REST is bash's shape (two or more blank-separated words, or an unquoted `*` or `?`) and does not parse as a Python expression (`_bash_rest`). `for f in fs`, `range(3)`, `$(ls)`, `while true`, `while not done` keep Python's report.

Two bash forms from the OSH comparison (T15.4):

- `$((`, in a word and inside `"…"`: the scanner (`scan_u._dollar`) reads `$(` as always and adds an ERROR token over `$((` ("`$((…))` is bash's arithmetic", hint: Python's `@(n + 1)`, and `$( (…) )` for a group). The structure stays balanced, so nothing cascades; the check is one `startswith` at a `$(`, off the budgeted paths' constants.
- Extended globs (`echo *.@(py|md)`): valid Python (`py | md`), so a NameError at run time. `interpreter.errors.report` adds a `hint:` line after the traceback when the error is a NameError and `compiler.bash_forms.extglob_hint(line, name)` finds an `@(a|b)` whose word also holds a glob character and whose alternatives include the missing name.


## 12. Interpreter and REPL (`interpreter`, `repl`)

Everything below is built (M1–M7; the M7 tasks are named per bullet). The M7 review adds the T8.0 changes, marked "(T8.0…)", and highlighting (§12.1, M8).

- **Startup** (`interpreter.startup.start_session`): create the namespace `{"__name__": "__main__", "__builtins__": builtins}`, `XonshBackend(namespace)`, `Session`, `namespace["__xoxo__"] = session.ops`; if interactive, `backend.setup_interactive()` and run the rc file unless `--no-rc`. Nothing related to completion is imported before the first prompt (budget F5).
- **rc file** (T7.1, decisions 36, 65): `$XDG_CONFIG_HOME/xoxo/rc.xo` (default `~/.config/xoxo/rc.xo`), read only by the interactive shell (bash's `.bashrc` rule: `xoxo FILE`, `xoxo -c` and stdin scripts never read it). A missing file is fine. It is run as a script (`run_source(…, interactive=False)`, so the failure rules of scripts apply) in the user namespace, so its imports and definitions are visible at the prompt, before the `PromptSession` is built (so it can change `config.history_path`). An error in it is reported as in a script and the shell starts anyway; `exit` in it ends the shell with that status, as in bash. Settings are set with `from xoxo.config import config` then `config.prompt = …` (the `config` object, not the module).
- **Input loop** (`repl.loop.Repl`): one `PromptSession(multiline=True, key_bindings=…, completer=LazyCompleter(…), complete_in_thread=True, complete_while_typing=False, history=…, auto_suggest=AutoSuggestFromHistory())`. Each accepted input is compiled with `interactive=True` as `<xoxo-N>` and executed (`interpreter.execute.run_source`). ^C at the prompt clears the buffer; ^D on an empty buffer exits with `$?`'s status; `exit` (xonsh alias) raises `SystemExit` and ends the loop. Before each prompt: job notices (below), then the prompt text. `config.prompt_toolkit` (a dict) is passed on to `PromptSession` over these arguments, except `key_bindings`, merged after xoxo's, and `input`/`output`. With `complete_style=READLINE_LIKE`, Tab calls ptk's `display_completions_like_readline` (blocking, on the main thread) instead of opening the menu; on an empty command name it lists every name without xoxo's question, since ptk asks its own when the list is longer than a screen.
- **Continuation** (`repl.keys`): Enter at the end of the buffer calls `syntax.status(text)`: `COMPLETE` or `INVALID` → accept (an invalid input is accepted so its error is shown); `INCOMPLETE` → insert a newline and indentation (the current line's, plus four spaces after a `HEADER_COLON` at end of line). Alt+Enter always accepts the buffer (`validate_and_handle`, xonsh's "execute block now", also on `escape c-j`); Shift+Enter always inserts a newline that keeps the indentation (T17.2, decision 97). prompt_toolkit reads xterm's Shift+Enter as Enter and does not know the kitty form, so `repl.keys` maps `\x1b[27;2;13~` and `\x1b[13;2u` to a spare key slot (`\x80`), as xonsh does; Shift+Space and Shift+Backspace in both forms (slots `\x81`, `\x82`; tmux with `extended-keys on` sends them) re-feed a space and a backspace. The REPL writes `\x1b[>4;1m` (modifyOtherKeys level 1) before each prompt and `\x1b[>4;0m` after it (`finally`), only when the output is a terminal; commands run without it. Enter while the completion menu is open accepts the candidate. Alt+Enter while ^R's search is active runs the match (the M17 review, by hand). While ^R's search is active, Enter is ptk's own (it ends the search; the cursor stays at the match, so a second Enter inserts a newline until End). T8.0c (decision 76): Enter during the search ends it, moves the cursor to the end and acts as Enter there, so the line found runs, as in bash. (T11.1, built; the PO's note 2, decision 97) Enter runs a whole input (`COMPLETE` or `INVALID`) wherever the cursor is on its last line with text (only blanks after the cursor's line); with text below the cursor (editing a recalled block) it inserts a newline at the cursor, as xonsh and IPython do; an `INCOMPLETE` input is continued as before. `continuation_indent` adds its step only when the last line is not already indented past the header's own line, so Enter on the still-empty first line of a block keeps four spaces (eight before). (T11.3, built) A menu that holds one candidate (already in the text: ptk leaves it open when the candidate rewrites the text before the cursor, `echo my⇥` → `echo 'my file.txt' `) does not hold Enter back: it closes and Enter goes on, so `echo my⇥⏎` runs. Until T12.0b not for a directory whose name needs quoting (M11 review): `cd my⇥` gives `cd 'my dir/` with the quote open (§13.6), so Enter continues the string on a new line. (T12.0b, built) Tab closes a quote it opened, also after a directory (decision 101), and `cd my⇥⏎` runs.
- **`status(text)`** (spec §10, review "Incomplete input"): `INCOMPLETE` when, at the end of the text, the scanner's stack holds an unclosed quote, bracket, `$(`, `![`, `!(`, `@(` or group; or the last token is a trailing continuation operator or backslash; or the last logical line is a compound header with an empty suite; or the input started a multi-line block and the last line is not empty. A one-line compound statement (`if a: b()`) is `COMPLETE` (review P9). A trailing `&` is `COMPLETE`. Any scanner diagnostic → `INVALID`, including a redirection with no target at the end (`ls >⏎` shows "`>` needs a target", M6). An unclosed one-quote Python string is `INVALID` too: unlike U quotes, it cannot go on over a newline (Python's REPL answers the same); an unclosed triple-quoted one is `INCOMPLETE`. `continuation_indent(text)` gives the new line's indentation. A line of nested headers follows the same rules (M9): `if a: for b in c:` is `INCOMPLETE` (until T12.4 the next line got four spaces more than the line; now see below); `if a: if b: x()` is `COMPLETE` (P9: a clause on the next line needs Alt+Enter, Shift+Enter from T17.2, as after `if a: x()`). The errors of decision 91 make it `INVALID`: `if a: else: b()` (before: `COMPLETE`, then Python's error) and `if a: @dec` (before: `INCOMPLETE`, waiting for a `def`). (T12.4, built; decision 103 (b)) After a line that ends with a header colon, `continuation_indent` gives the column of that colon's header plus four, unless the last line is already past that column: `with open(p) as fh: for line in fh:` → 24 spaces, `@ if a:` → 6, `if a: for f in fs: g(f) else:` → 10 (the `else` is the loop's, §8.1). The column comes from `syntax.nesting.open_header_column` (the plan's own binding, run on the scanner's tokens). `if a: x() else:` is `INCOMPLETE`; a clause word in a nested command (decision 105) is a scanner error, so `INVALID` while typing; the column errors of §8.1 come at Enter, from the parser. Alt+Enter (Shift+Enter from T17.2) after a complete line keeps that line's indentation (`@ if a: x()` ⏎ gives column 0; the user types `  else:`).
- **History** (M7, T7.3; PO, decision 5): what prompt_toolkit does by default, nothing more (the PO uses atuin): `FileHistory(config.history_path)` (`$XDG_STATE_HOME/xoxo/history`, default `~/.local/state/xoxo/history`; its directory is created, mode 0700, on first use; if it cannot be, an `InMemoryHistory` and one warning line), `AutoSuggestFromHistory()`, ptk's own history search (^R, and Up/Down over whole multi-line entries). Blank inputs are not stored (ptk default). An input that starts with a space or a tab is not stored either (bash's `ignorespace`: the history classes skip it in `append_string`; xonsh's events still get it, atuin skips it itself), and its margin, the indentation common to its lines (`syntax.split_margin`), is dropped before Enter judges it and before it is compiled: it is no block. xonsh's history backends are not used; no `history` command (T8.0a removes xonsh's alias, which only said its backend was not ready: decision 72). A file that becomes unwritable during the session (its directory deleted) gives the warning line once and the session goes on in memory (T8.0c; ptk raised at the next save). atuin: §12.2 (M13). (T11.2, built; the PO's note 4, decision 98) xonsh's keys on top of ptk's: `enable_history_search=True`, so Up and Down with text before the cursor walk the entries that start with it; Alt+Right and Ctrl+Right take the suggestion's next word (ptk's Alt+F piece), and move a word when no suggestion shows; Right, Ctrl+F, Ctrl+E (the whole suggestion) and Alt+F stay ptk's.
- **Tab on an empty command name** (T7.4; PO, decision 48): when the context is `CmdName` with an empty prefix (an empty prompt, after `|`, `&&`, `;`), Tab first prints, above the prompt like bash, "Display all N possibilities? (y or n)" with `N` = the number of command names (a dict size, no ranking), and reads one key: `y`, `Y` or space opens the menu of every name; anything else leaves the line as it was. The candidates (and the F2 cost, §13.8) are built only after "y". Keywords at a statement start are part of the list. The answer is read by a binding active only while the question is pending (`repl.keys`); ^C there is "any other key": the question closes and the line stays (bash would drop the line; accepted, M7 review).
- **Prompt** (`repl.prompt`; M7, T7.2): `config.prompt`, a string or a callable returning text with ANSI escapes (wrapped in ptk `ANSI`). Default `"xoxo$ "` (decision 60). The callable runs with `$?` (and `$LAST_RETURN_CODE`) saved and put back afterwards, so commands it runs do not change what the user sees (bash keeps `$?` across `PS1`'s substitutions); an exception in it is reported once as one line (`xoxo: prompt: …`) and the default prompt is used for that prompt. Starship, from `rc.xo`: `config.prompt = lambda: $(starship prompt --status=@($?.returncode))`. Nothing else (no xonsh prompt fields), as asked in `notes`.
- **Job control** (E8): xonsh's job table, `jobs`, `fg`, `bg`, ^Z (a stopped pipeline ends `run` with status 148, §10.5), through `setup_interactive`. Notices (T7.5, decision 66): only for `p &` at the interactive shell, bash's format: `[N] PID` (the last process's pid) when it starts, and `[N]+  Done                    cmd` (`Exit 2`, `Killed`, … for other ends) printed before the next prompt once it ended. `N` is xonsh's job number, so `jobs` and `fg %N` agree. xonsh's own line (a `repr` of its job dict, printed by `xonsh.procs.jobs.add_job` for every background start when `$XONSH_INTERACTIVE` is true) is suppressed by wrapping `xonsh.procs.jobs. print_one_job` for the duration of the start (T7.5): making xonsh non-interactive there would also skip the process group and terminal handling. `p &` lowers to `O.start(…, announce=True)`; `Ops.start` prints `[N] PID` on stderr and records the job in `Session.background` (`runtime.jobs`); before each prompt the REPL prints the notices of the ended ones (`Backend.job_mark` gives `+`/`-`, by xonsh's rule; a job already cleared from xonsh's queue counts as the newest). A `!(p)` job is a value and gets no notice. A finished `p &` does not set `$?` (nothing waited for it; decision 30). ^D with stopped jobs (`Backend.stopped_jobs`, xonsh's "stopped" or "suspended") prints "There are stopped jobs." once and stays; a second ^D, with no command between, leaves. xonsh's `clean_jobs` is not used: it needs `XSH.history` to tell the second ^D, which xoxo does not have, and prints xonsh's wording. Running background jobs do not stop a ^D (as bash). T8.0b (decision 74): `jobs`, `fg` and `bg` print bash's lines too (`[1]+  Stopped                 sleep 30`; `fg` prints the command; `bg` `[1]+ sleep 30 &`), take bash's `%N`, `%+`, `%-` as well as xonsh's `N`, `+`, `-`, and `fg` gives the job's status (so `$?` is 130 after `fg` then ^C). xonsh's own "Stopped" after ^Z (a signal message of its pipeline) stays.
- **Errors at the prompt** (T7.7): a reported error sets `$?` as decision 67 says (interim: `<returncode=1>` after a run-time error other than `CommandError`, whose failed `Result` is already `$?`; a syntax error leaves `$?` alone). A command that is not found prints one line, `xoxo: NAME: command not found`, and gives status 127 (decision 70), in the REPL and in scripts; xonsh's own lines (its message, "For full traceback set …", suggestions, Debian's `command-not-found`) are not shown. `XonshBackend.start` decides "not found" before `run_subproc`, with the function xonsh itself launches with (`xonsh.procs.executables.locate_executable`: an alias, else the file for a name with `/`, else `$PATH`; a stat per `$PATH` entry, not the commands cache, so the two cannot disagree; pinned by a compat row). A path that exists but cannot run (a directory, no exec bit) is left to xonsh's "permission denied". The line is written to fd 2 as it is then (the swapped one inside `![-e …]`), not to a per-command `2>`. `$SUGGEST_COMMANDS` and `$XONSH_SHOW_TRACEBACK` are pinned False. T8.0a (decision 73): `Ops` writes the line (§10.5), into the command's own stderr file when it has one (`nosuch 2>/dev/null` prints nothing, as bash), followed by one `hint:` line for a name bound in the user namespace (`x` → `@ x`; this is how `x |> len` at a statement start explains itself) or a bash builtin that xoxo spells otherwise (`export`, `unset`, `alias`, `history`, `type`). In a script the failure rule then reports the statement as before.
- **Scripts** (T7.6): `xoxo FILE`, `xoxo -c CODE`, and `xoxo` with a standard input that is not a terminal, which reads it to the end and runs it as a script named `<stdin>` (decision 69; `sys.stdin.isatty()` is the test, so `xoxo < /dev/null` is an empty script; before T7.6 ptk warned "Input is not a terminal"). ^C in a script: no traceback; the session is closed (temp dir removed) and the process kills itself with SIGINT after restoring the default handler, so the caller sees a death by SIGINT (bash's convention; status 130 in a shell). Before the session exists, `cli.main` catches the `KeyboardInterrupt` (T9.0c, T9.4c). Its imports run before that guard: the M9 review saw, under load, a ^C 50–100 ms after the start print a traceback from `import argparse` or `typing` in `cli.py`, and once lose the signal altogether (CPython ignores a `KeyboardInterrupt` raised in an import lock's weakref callback: "Exception ignored", then `sleep 5` ran and the status was 0). T10.0b: the entry module's first statement sets SIGINT to `SIG_DFL` through the built-in `_signal` (no import of `enum`), and `main` put Python's handler back as its first statement (T14.0a moved it) inside the guard, so a ^C before it is a silent death by SIGINT with nothing to clean; the console script is `xoxo.__main__:run`, so it takes the same first line. Python's own start (site, `.pth` files, `runpy`, the console script's wrapper) stays outside any xoxo code: the M10 review measured 29 of 96 runs dying there with a traceback at 0.05 s, 4 of 96 at 0.1 s, with 16 starts at once on 8 cores (none with 8 at once); in 528 runs at 0.05–0.5 s every failure was there (one a lost ^C: status 0, in the console script's wrapper). The e2e row tries again after a death whose traceback names no file of the package (never after a status 0). Left after T10.0b: inside `main`'s guard a ^C during `_run`'s imports (xonsh's, a few hundred ms) was still lost when CPython ignored a `KeyboardInterrupt` raised in an import lock's weakref callback (T14.0a measured 1 in 150 runs at 0.2 s under load, `xoxo.cli` imported: status 0 and `Exception ignored … KeyboardInterrupt`). T14.0a closes it: `main` no longer restores Python's handler first; `SIG_DFL` stays through the imports and `start_session` of a script (the session creates its temp dir lazily, so there is nothing to clean), and `cli._catch_sigint` restores it just before `guarded` (before `start_session` for the REPL, whose rc file may create the directory).
- **Signals** (T7.8): SIGTERM and SIGHUP close the session (temp dir) and re-raise with the default handler, in scripts and in the REPL; SIGHUP at the REPL also sends SIGHUP to xonsh's jobs first (`Backend.hangup_jobs`), as bash does. The handlers (`interpreter.startup.install_exit_signals`) replace the ones xonsh installs at load (`SystemExit(sig)`, which left the directory); SIGINT, SIGTSTP (ignored by `setup_interactive`), SIGTTIN and SIGTTOU stay xonsh's.
- **`cd -`** (T8.0c, decision 75): prints the directory it went to, as bash; xonsh's `cd -` prints nothing.
- **`source`** (T11.5; S§13, decisions 56, 100, 118): `source FILE…` (`interpreter.execute.source_file`) reads the first 256 bytes of each FILE (status 1 and `xoxo: FILE: reason` when one cannot be read, nothing run) and asks `interpreter.source_language.language_of` (pure) for its language: the extension or dot-file name, else the `#!` line (`env [-S] [VAR=v…] NAME` names NAME; a trailing version is dropped), `.sh` and `.profile` sh without one, any other file xoxo, flagged as guessed. Files in different languages: status 2, nothing run. Foreign files are the command `source-xonsh -e FILE…` (`-e`: xonsh's `source` alone refuses an extension it does not know), `source-bash`, `source-zsh` or `source-sh` with `--show-output` (a name that starts with `-` gets `./`), started through `session.backend.start` from inside the alias (as a xoxo file's commands are); its last status is `source`'s. xoxo files run in order until one fails, as with `source_xoxo` (`source-xoxo`): both are given to the backend by `start_session` through `Backend.define_source(name, run)`, since `runtime` imports neither `shell` nor `compiler`. xonsh's alias is `unthreadable`, so the file runs on the main thread. A failed command stops the file (decision 18); its status is `source`'s; no arguments for the files (`sys.argv` is untouched); no `$PATH` search; a syntax error in a file taken as xoxo for lack of a clue gets a hint toward `source-bash` and `source-xonsh` (the forms for `.venv/bin/activate`, which has no `#!`). `source` inside a capture or a pipeline is not covered (the file's commands write to the shell's own descriptors). Limits, as built: `source f.xo | cat` is refused by xonsh ("Callable alias 'source' is explicitly marked as unthreadable and is not supported in pipelines"); `x = $(source f.xo)` runs the file and gives its output.
- **Highlighting**: §12.1 (M8).

### 12.1 Highlighting (M8)

The scanner already knows, for every character, its mode and token kind; highlighting shows that, so the user sees as they type whether a line is read as Unix or Python (the "need" of `notes`: a syntax without ambiguity, for the user too). It is lexical only: no runtime state (a command that does not exist is not shown red; §20), no parser (a parser error shows on Enter, as today).

- **Shared scan.** The REPL owns one `ScanCache` and gives it to the lexer and, through `Engine(sources, cache=…)`, to the completion `Analyzer`. The lexer scans the whole buffer as a complete text (`cache.scan(text)`: what Enter would run); `analyze` scans `text[:cursor]` with `stop`. Both resume from the last checkpoint before the first changed character (§7.1), so a keystroke rescans the current statement, not the buffer. The cache holds one snapshot replaced whole, so the UI thread (lexer) and the completion thread may use it at once: the last writer wins and both results are right (the cache only saves time).
- **Classes** (`syntax.highlight.spans(text, result)`): a pure function from the scan to `Styled(start, end, cls)` spans that cover the text in order (gaps are plain). `cls` is a dotted name; its first part is the mode (`u.` or `p.`), so a style can tint every Python character. U: `u.command` (the first word of a command: after a statement start, `|`, `|&`, `&&`, `||`, `;`, `!`, `(`, `$(`, `![`, `!(` and their flags, `$ `, `|$ `, skipping `NAME=value` words and redirections with their targets), `u.word`, `u.string` (`'…'`, `"…"` and triple forms), `u.escape`, `u.variable` (`$NAME`, `${…}`, `$?`), `u.operator` (`|`, `|&`, `&&`, `||`, `;`, `&`, `!`), `u.redirect`, `u.assign` (`NAME=`); a group's `(` and `)` are `u.operator`. P: `p.keyword` (`keyword.kwlist`, and `match`, `case`, `type` where they start a statement), `p.builtin` (`True`, `False`, `None` and the names of `builtins`), `p.number`, `p.string` (`PY_STR`), `p.operator`, `p.name`, `p.variable` (`$NAME`, `$?` in Python text; T8.1). Both: `sigil` (`$ `, `@ `, `@@`, the decorator `@`), `form` (`$(`, `@(`, `![`, `!(`, their `)`/`]`, `CAPTURE_FLAGS`), `pipe` (`|>`, `<|`, `|$ `), `comment`, `error` (an `ERROR` token: the scanner's diagnostics, the only errors shown while typing). A word made of several parts gets one class per part; the command class wins for every part of a command's first word. The rules are read from the token kinds (`syntax.tokens`) and the word boundaries (`Token.space_before`), never from text patterns that the scanner already decided. After a header colon (and in M9 after each one of a nested line) the reading restarts at the statement marker as at a line start: keywords, soft keywords (`for x in xs: match x:` gives `match` the keyword class, `if a: match = 3` a name), command position after `$ `. The word after `@ ` is a statement's first too (`@ match x:`, `@ type X = int`: keywords; M10 review). A nested line is one checkpoint window (decision 90); nesting adds no checkpoint and no frame.
- **ptk side** (`repl.lexer.XoxoLexer`): `lex_document(document)` scans once and returns `get_line(n)`, which builds the fragments of line `n` only (ptk asks for the visible lines). `spans(text, result, start, end)` reads only the statements around the window (from the last checkpoint at or before `start` to the first at or after `end`): reading the whole buffer's tokens took 7 ms at 10 kB, over F8 (T8.2, a deviation from "spans of the whole text, bisect per line", accepted by the M8 review). The window equals the whole reading because every checkpoint is a statement start, where the reading state is reset, and no scanner error overlaps a token across a line (property `test_the_spans_of_a_line_are_those_of_the_whole_text_that_touch_it`). Its cost is per *statement*, and a line inside a long bracketed statement (a pasted 10 kB dict literal has no checkpoint inside) re-read that statement for every visible line: 171 ms per keystroke (M8 review). So `lex_document` keeps the spans of each checkpoint window it has read (`syntax.highlight.window`, in a dict local to the call), and the lines of one statement share them (T9.0b, decision 90); `_fragments` finds the first span of a line by a bisect. A fragment's style is `class:xoxo.<mode> class:xoxo.<cls>` (both the mode and the full name, so `xoxo.p` tints Python). ptk caches the result per text. `PromptSession(lexer=…, style=make_style(config.style))`; the default style uses ANSI color names only (terminal themes apply) and no backgrounds; `config.style` maps class names to ptk style strings and overrides it; `config.highlight = False` makes the lexer return plain lines; it is read at each render and is part of the lexer's `invalidation_hash`, so `shopt -u highlight` applies at once (T15.7). The auto-suggestion and the completion menu keep ptk's styles. Default (T8.2): `u.command` bold green, `p.keyword` and sigils bold magenta, numbers magenta, strings yellow, variables, builtins, forms and `NAME=` cyan, operators and redirections blue, pipes bold blue, comments italic bright black, errors red underlined. Contrast with the common palettes (M8 review, WCAG ratio): on dark backgrounds the blue operators and pipes are faint with xterm's and Tango's palettes (2.1–2.2) and comments vanish on Solarized Dark (its bright black is the background, 1.0); on light backgrounds green, yellow and cyan are faint with xterm's palette (1.7–2.2) and yellow with Tango's (2.5). Every ANSI-named style has such cases; the choice is the PO's (decision 84).
- **Budget F8** (§13.8): a keystroke at the end of a 10 kB buffer (scan through the shared cache plus the fragments of 40 visible lines) ≤ 2 ms p99; a 300-character statement from scratch ≤ 1 ms p99; a keystroke in a 10 kB statement ≤ 20 ms p99 (T9.0b: the scan of that statement, 6–9 ms, one reading of its tokens, 5–7 ms, and the lines' fragments found by a bisect over the spans; measured 11 ms median). The lexer is imported with the REPL (it needs only `syntax`), so F5 is unchanged (M8 review: the first prompt in a pty in 240 ms with or without jedi).


### 12.2 Command hooks, xonsh's events and atuin (M13, M18, built)

The PO's first priority of 2026-11-19 ("hooks atuin"): atuin records nothing from xoxo unless something calls it before and after each command and binds its search on ^R. M13 built atuin into xoxo (`shell.atuin`, `config.atuin`, decision 106); the PO's decision of 2026-11-22 (120, T18.1) replaced it: no other shell has atuin built in, `atuin init <shell>` prints a script that uses the shell's ordinary hooks, and xonsh's script needs three events that xoxo's REPL now fires. xoxo has no atuin code.

- **Hooks** (`repl.hooks`, `config.before_command`, `config.after_command`: lists, empty by default, and the events below). Only the interactive REPL calls them, once per input it runs (a blank input runs nothing and calls nothing); the rc file, scripts, `xoxo -c` and `source` do not (bash's `PROMPT_COMMAND`/`preexec` rule). `Repl._execute` calls `before(text)` with the input as typed (its last newline removed, the lines and the margin kept), runs it, then calls `after(text, status, seconds, started)`: `status` is what `run_source` returned (the input's `$?`; 1 for a syntax error; 130 after ^C), `seconds` the wall time from just before the first hook's call to the input's end (`time.monotonic`), `started` the `time.time()` at the input's start. `exit` in the input still calls `after` (with the exit status) before the shell leaves. Each hook runs as the prompt callable does (§12 "Prompt"): `$?` is kept across it, an exception is one line (`xoxo: before_command: ValueError: …`), then nothing more from that hook until it succeeds once again; ^C in a hook stops the hooks of that call, the input still runs (before) or the prompt comes (after). Hooks run in list order, on the main thread, in the terminal's foreground.
- **xonsh's events** (T18.1, decision 120), fired through `Backend.fire_event(name, **kwargs)` (`XonshBackend`: `XSH.builtins.events.<name>.fire`; `repl` does not import xonsh):
  - `on_precommand(cmd=text + "\n")` right after `before_command`; `on_postcommand(cmd=text + "\n", rtn=status, out=None, ts=[t0, t1])` right before `after_command`, `t0` and `t1` being `time.time()` as in xonsh (`base_shell.py`). The text is the input as typed, a leading blank included: xonsh fires `on_precommand` before its history, and only the history backends apply `$HISTCONTROL`'s `ignorespace`; atuin skips such an input itself (`history start -- ' ls'` prints nothing, status 0; its `history end` with the empty id then fails, silently: the script runs it with stderr to devnull).
  - `on_ptk_create(prompter=…, history=…, completer=…, bindings=…)`, once, when the `Repl` is built: `bindings` is an empty `KeyBindings` merged after xoxo's own and before `config.prompt_toolkit["key_bindings"]` (the user's still win); the `PromptSession` is built, then the event fires. Keys a handler adds to `bindings` apply, since `merge_key_bindings` follows its parts.
  - No other event of xonsh's shell is fired (`on_pre_prompt`, `on_post_prompt`, `on_transform_command`, `on_command_not_found`, `on_post_init`, `on_exit`, …; `docs/differences_from_xonsh.toml`). xonsh's runtime still fires its own, in scripts too: `on_chdir`, `on_envvar_new`, `on_envvar_change`, `on_pre_spec_run`, `on_post_spec_run` (seen by the M18 review with a handler on each). Two accepted differences from xonsh's `default` (M18 review): `on_postcommand` gets the input as typed, where xonsh passes its `deindent`ed source, and it fires after `exit` too (xonsh skips it on `SystemExit`), so atuin records the end of `exit`. Handlers may already be on `events` from xonsh's own load or from the rc file; they run as in xonsh.
  - A handler's exception is xonsh's: `Event.fire` catches it and `print_exception` writes the error and "Exception raised in event handler; ignored." to stderr (no traceback: `XONSH_SHOW_TRACEBACK` is False); xoxo adds no second report. ^C in a handler is not caught by xonsh: it stops the rest of that call, as for `config.*_command`.
- **atuin** is loaded from the rc file as xonsh users do:

  ```python
  import shutil
  from xonsh.built_ins import XSH
  if shutil.which("atuin"):
      XSH.builtins.execx($(atuin init xonsh --disable-up-arrow))
  ```

  `execx` is not in `builtins` in xoxo (`xonsh_backend.py`, PROBATIONAL) but is on `XSH.builtins`. Its handlers stay registered on `events`; `${...}`, `aliases` and `events` resolve through xonsh's live objects. The script sets `$ATUIN_SESSION` (`atuin uuid`) unless `$ATUIN_SHLVL` equals `$SHLVL` (in xonsh `$SHLVL` is an int: only a session set by the script in the same process matches), starts `atuin history start` before each input and `history end` (a detached `Popen`) after it, binds ^R to `atuin search --interactive` (through `buffer.validate_and_handle()` for an accepted choice: an incomplete one is run and its compile error shows, the PO, 2026-11-22), and starts a background `prepare-search-index`. `--disable-up-arrow` leaves Up to xoxo (decision 98); without it atuin binds Up too. `tests/data/atuin_init_xonsh.xsh` is the script of atuin 18.24.8, run by `tests/repl/test_atuin.py` with a fake `atuin`; `test_pty.py` runs the real one.
- xoxo's own history file is still written: Up, the grey suggestion and ptk's ^R without atuin need it (decision 5).

Measured in T13.2, for the M13 built-in (atuin 18.24.6, temp HOME/XDG): the median of 20 `atuin history start --hook -- 'echo x'` is 12 ms (11.6 with no `ATUIN_SHELL`, 11.8 `xonsh`, 12.1 `xoxo`). `ATUIN_SHELL` `xonsh` and an unknown value are both accepted by `history start` and `search -i`, with no visible difference; `xonsh` is kept. `search -i` writes its choice to stderr as described (checked in agent-tui, inline and full screen not compared: the default config was used). Differences from the plan: `AtuinHooks. search_binding()` is a method (it needs the path and the environment); `install` marks its two hook functions so that a second call replaces them; `Backend.env_strings()` (the whole environment as a child sees it) was added for the environment.


## 13. Completion

### 13.1 Contexts (`completion.contexts`)

From the completion study §4.1, MVP subset:

```python
class Word:     raw: str; value: str | None        # value None when it has $X, $?, $(…), @(…)
                # tilde (property): raw starts with `~`, i.e. a `~` neither quoted nor
                # escaped: the home directory (`\~/`, `'~'/` are a directory named `~`)
class CmdName:  word: Word; prefix: str; quote: Quote; span: Span; stmt_start: bool
class CmdArg:   argv: tuple[Word, ...]; prefix: str; quote: Quote; span: Span
                # argv ends with the word being typed (`word` = argv[-1], property);
                # index = len(argv) - 1 (property); env assignments and redirections are
                # not in argv
class Redir:    word: Word; prefix: str; quote: Quote; span: Span
class EnvAssignVal: name: str; word: Word; prefix: str; quote: Quote; span: Span
                # on these four: `word` is the word typed so far (for EnvAssignVal, the
                # part after `=`); `raw` (property) = word.value is None: the prefix is
                # source text, not a value
class EnvVar:   prefix: str; braced: bool; in_dq: bool; span: Span   # span: the name only
class User:     prefix: str; span: Span                       # ~ro|; span: the name only
class Py:       base: PyBase; prefix: str; span: Span
                # PyBase = Names() | Attr(chain: tuple[str, ...]) | Typed(cls)
                #        | Module(dotted, members: bool)   # members: `from x import |`
                #        | Expr(shadow: Shadow)            # M8: any other base (§13.9)
class Shadow:   source: str; line: int; column: int; free_names: tuple[str, ...];
                env: tuple[tuple[str, str], ...]   # §13.9; the cursor is at the end of source
class PyStrPath: prefix: str; quote: str; span: Span          # inside a P string
class CaptureFlags: prefix: str; span: Span; opener: str; typed: str  # `$(-e|`: one more
                # letter; span empty at the cursor; `opener` (`$(`, `![`, `!(`) and the
                # letters typed, so that only letters that change something are offered (T7.9)
class Nothing:  reason: str
Quote = Literal["", "'", '"', "'''", '"""']                   # the open quote, as written
```

`analyze(text, cursor)` scans `text[:cursor]` with `stop=cursor` and reads the top frame plus the last partial token. It never looks at runtime state (criterion P1). `Typed` covers the statically known bases: `str` after a U stage and `|> .` or `it.`, and after `$(…).`; `Result` after `$?.` and `![…].`; `Job` after `!(…).`. Right after `$(-`, `![-`, `!(-` the candidates are the flag letters (`CaptureFlags` context, decision 57); after the flag word, command position. A base that needs inference (a call, a subscript, a literal, a parenthesized expression, a chain that starts with one) was `Nothing("needs inference")` in the MVP; M8 gives it an `Expr` base holding the shadow Python of §13.9, built from the tokens (still a function of the text alone). After each header colon of a line (M9) the analysis sees a statement start (§7.3): `Py(Names)` in P, `CmdName` after `$ `; checked at T9.1 on today's code, so M9 adds rows (T9.6), not code.

Spans are offsets in the analyzed buffer. `prefix` is the unquoted text typed so far; for a word with a substitution (`$HOME/fo`, `@(d)/x`) its value is unknown, so `prefix` is the raw source text and `Word.value` is `None`: providers then work on the raw text (§13.6) and never evaluate the substitution. `CmdArg.prefix` is the whole word; `CmdArg.value_start` (T7.9) says where the value of `--opt=value` / `a=b` starts in it (after the first unquoted `=` that is not the word's first character; 0 if none) and `value_tilde` whether it begins with a home-directory `~` (decision 59): the paths provider and the insertion use them, carapace is still asked about the whole word. The default of `${NAME:-…` is a `CmdArg` whose last word is the default alone (plain text). (M15, §13.10) `CmdArg.brace_head: int | None` (default None): the cursor is in a brace alternative (`cp src/{main.py,ut|`); `prefix` is then the path the alternative names (`src/ut`), `span` the alternative only, and the first `brace_head` characters of `prefix` (`src/`) were typed outside the span and are never rewritten. `argv[-1].raw` is the word as typed; its `value` is the path (None when the path has a substitution), so `raw` still says whether `prefix` is source text. `CmdArg.home` says whether the path starts with a home-directory `~` (the word's own, `value_tilde` for `--opt=~/…` and for a brace alternative).

### 13.2 Data sources (`completion.sources`)

```python
class Sources(Protocol):
    def commands(self) -> Mapping[str, str]          # name → "alias" | "executable" (xonsh builtins are aliases)
    def env_names(self) -> Iterable[str]
    def env_str(self, name: str) -> str | None       # for `$HOME/…` path prefixes (§13.6)
    def env_doc(self, name: str) -> str | None
    def env_is_sequence(self, name: str) -> bool    # M8: `$PATH` is list[str] for inference (§13.9)
    def namespace(self) -> Mapping[str, object]      # read from dicts only (§13.5)
    def cwd(self) -> str
    def child_env(self) -> Mapping[str, str]         # what a child sees (carapace, §13.4)
```

The interpreter implements it over the session and backend (`interpreter.sources`). Tests use a dict-backed fake, which is what makes the runtime-independence property testable (study §4.8).

### 13.3 Routing (`completion.routes`)

| Context | Providers |
|---|---|
| `CmdName` | `commands` (PATH index, aliases); at statement start also `STATEMENT_KEYWORDS`. A prefix with a `/` (`./run`, `~/bin/x`, `.venv/bin/py`): `executables` (paths: directories and executable files) |
| `CmdArg` | the first that applies: builtin spec by `argv[0]` as typed (`cd`, `pushd` → directories); paths for a word carapace cannot read as typed (a substitution, `ctx.raw`, a brace alternative, `ctx.brace_head is not None` (§13.10), or a literal leading `~`: `prefix` starts with `~` and not `word.tilde`); carapace (if `argv[0]` is in `carapace --list`); paths |
| `Redir`, `EnvAssignVal`, `PyStrPath` | `paths` |
| `EnvVar` | `env` (prefix match; doc as meta) |
| `User` | `users` (`pwd.getpwall()`, cached) |
| `Py` | `python` (static, §13.5) for `Names`, `Attr`, `Typed`, `Module`; `jedi` (§13.9, M8) for `Expr`. The split is by the shape of the text, never by time or by what the static path found (study §4.4, P4) |
| `CaptureFlags` | `flags` (`o`, `e`, `O`, `E` with a description, in that order; only those that change something: after `$(-` `e`, `O`; after `![-` `o`, `e`; T7.9) |
| `Nothing` | none; the reason goes to the status line |

At most one provider per context, so provider order never matters (study §4.2): the table maps a kind to `Provider | None`, and every choice above is read from the text (the carapace list aside, which only says whether carapace knows the command). The default of `${NAME:-…` is a `CmdArg` (§13.1), so for a command carapace knows, carapace is asked about the default text as an argument (T7.9; accepted in the M7 review: the default is an argument value). An alias is routed as typed (`ll` → paths, unless carapace lists `ll`): `Sources` does not expand aliases, and the route must not change when an alias does. A route declares whether paths are part of its answer (carapace answers files itself); paths are not merged blindly.

### 13.4 External provider: carapace

`carapace <cmd> export <cmd> <argv…> <prefix>` in a subprocess, run in the session's directory and environment (`Sources.child_env()`: xoxo never syncs `os.environ`, so the session's `$PATH`, `$GIT_DIR`, … reach carapace only this way; the binary is found on that `$PATH` too), with stdin from `/dev/null` (a bridged bash or zsh completer must not read the terminal) and `timeout=config.completion_timeout` (the child is killed and reaped when it expires). JSON `values[].value/display/description`, `nospace`, `messages` (E10). Measured with carapace-bin 1.8.2 (T4.9):

- Values are **whole words**, unquoted: `ls --color=a` gives `--color=always`, so a value replaces the whole typed word and `Word`s are passed decoded. The word being completed never has a substitution (§13.3 routes it to paths); an earlier one with one is not passed: marker, no call.
- `nospace` is a **string of characters** (`/`, `=`, `,./:=@`): a value that ends with one of them is not finished (no space after it; a quote stays open).
- Values come grouped by `tag` in the order carapace wants: ranked with `ordered=True`.
- carapace also answers files (`ls ./`), so a routed command is not given the paths provider as well. `carapace --list` is a JSON object keyed by command (bridged zsh, fish and bash completers included; each entry has a `group`).

(T11.3, decision 86) A prefix with no uppercase letter runs carapace with `CARAPACE_MATCH=1` (its case-insensitive matching, in the child's environment only); a value whose case differs from the prefix is kept only under a file tag (`files`, `directories`) and ranked after the exact-case ones, so `cat readme⇥` finds `README.md`; options and other values stay exact.

Empty result with messages → shown as a non-inserting marker. Timeout or failure → marker `carapace: timed out` / `carapace: failed` (criterion P4); a missing binary or `config.carapace = False` → `carapace: not available` and an empty command list. `carapace --list` is read once during warm-up (a failed read is asked again later).

### 13.5 Python completion, static only

- Names: namespace keys ∪ `builtins` ∪ Python keywords. (T11.3) Less the names the runtime linked into `builtins` for itself (`Sources.runtime_builtins()`: xonsh's `events`, `printx`, `print_color`, `default_aliases`, `XonshError`, `XonshCalledProcessError`), which stay usable. (`evalx`, `execx` and `compilex` are removed from `builtins`, on probation: `XonshBackend.__init__`.)
- Attributes: a chain of plain names walked from the namespace by reading dicts only: the module's or instance's `__dict__` (`object.__getattribute__`) and the class chain's, through `type.__dict__["__mro__"]` and `type.__dict__["__dict__"]`. `inspect.getattr_static` is not used: it reads `cls.__dict__` through the metaclass, which may be user code (M4 trap test). The same holds for every test on a found object: whether it is a data descriptor (`__set__`/`__delete__`) is read from its class chain's dicts, never with `hasattr`. A data descriptor in the chain stops the walk with a marker. `Typed(cls)` bases use the class.
- `import x` / `from x import`: `pkgutil.iter_modules` (cached at warm-up); attributes only of modules already in `sys.modules`.
- Calls, subscripts, `it[0].x` and other expressions: no candidates in the MVP; M8 hands them to jedi (§13.9). Never call user code (criterion P2). Insert names only, never an automatic `(` or `[`.
- A chain whose first name is not defined (`x = os.pa⇥` without `import os`) gives the marker "python: `os` is not defined, so its attributes are unknown" (T7.9).
- `@.` (T16.1): after `@.` the base is `Typed(AtSession)` (`env`, `imp`, `lastcmd`); `@.env.` is `Typed(EnvView)`, `@.lastcmd.` is `Typed(Result)`, `@.imp.` and `@.imp.os.` are `Module` bases (module names; the members of an imported module). In the string of `@.env['` and `@.env.get('` the context is `EnvVar`: the variable names, as after `$`. Any longer chain (`@.lastcmd.out.`, `@.env.get(…).`) is the shadow of its expression (§13.9): the `@` is a placeholder declared `AtSession`.

### 13.6 Ranking and insertion (`completion.rank`, `completion.quoting`)

- Prefix match, smart case (T8.7, decision 86; `rank.tier`). No silent fuzzy tier. Smart case for in-process kinds: a prefix with no uppercase letter also matches case-insensitively (`readme⇥` finds `README.md`), as a second tier after the exact-case matches; a prefix with an uppercase letter matches exactly. Insertion replaces the typed word with the candidate's own spelling. Carapace keeps its own matching (it filters by prefix itself), except (T11.3) its file values, which follow smart case through `CARAPACE_MATCH` (§13.4): tier 1 within its ordered list (`Candidate.caseless` marks them).
- Sort key `(tier, hidden, provider_rank, name.casefold(), name)`, tier 0 exact case, 1 other case (carapace's values are matched exactly, tier 0); `hidden` = leading `_` or `.`, shown only when the prefix starts with it; `provider_rank` keeps carapace's order when it declares one. The sort is total.
- U insertion (study §4.7): no quote and no specials → as is; whitespace or many specials → open `'…`; a name with `'` → backslash escapes. In an open `'`: raw, `'` → `'\''`. In an open `"`: escape `\\ \" \$` and `\@` before `(`. Directories end with `/`; finished words get the closing quote and one space. Provider `nospace` honoured. (T12.0b, built; decision 101, M11 review) A quote that the insertion opened is closed after a directory or a `nospace` value too, with no space (`cd my⇥` → `cd 'my dir/'`, as xonsh writes it), so the word is whole and Enter runs it. A quote the user typed stays open after them (`cd 'my⇥` → `cd 'my dir/`, as zsh). The next Tab still goes on: a closed word is written again whole (`cd 'my dir/'⇥` → `'my dir/sub/'`). `${NAME` completes to `${NAME}`. Python strings use Python escaping. In an open `'''`/`"""`: as in the one-quote form, and a finished word is closed with the triple quote.
- Words with a substitution (`Word.value is None`): the paths provider resolves a leading `~`, `~user`, `$NAME` or `${NAME}` through `Sources` (never `$(…)`, `@(…)` or `$?`, which would run or depend on code; those give a marker) and inserts only the part after the last `/`, so the typed `$HOME/` stays as written. (`raw` on the context says which: a decoded prefix and a source prefix can be the same string, `\$HOME/` and `$HOME/`.) The source text is decoded by `paths._decode_source`, a small second reader of U words (quotes, `\c`, `$NAME`, `${NAME:-x}`); it takes the escapable characters from the scanner (`\b` stays `\b`, decision 14). A `~` is the home directory only when `word.tilde` says so: `\~/` and `'~'/` list a directory named `~`. A word whose prefix is a value is written again whole, with its directory and, if real (`word.tilde`), its leading `~…/` kept; so a name is quoted for the word it ends up in: `ls =` and `ls +=` get `'='` (the statement would be Python, §7.3 rule 4), a command name `a=b` gets `'a=b'` (an env assignment), a leading `@` at a command is escaped, and a command named like a statement keyword (`if`, `for:`) is quoted (`'if'`), since §7.3 rule 5 would read it as Python; a keyword candidate itself is inserted as is. The same name run in each quote context through the compiler yields exactly itself (`tests/completion/test_quoting.py`). Python strings keep the typed head up to the last `/`, escape the rest, and are never closed.

### 13.7 Engine and threading (`completion.engine`, `repl.completer`)

`XoxoCompleter.get_completions` runs on prompt_toolkit's completion thread (`complete_in_thread=True`, E6); ptk drops results for a document that changed, which is the "generation counter" of the study, and runs one completion at a time (`Buffer._only_one_at_a_time`), so two analyses never overlap. M8 shares the `Analyzer`'s `ScanCache` with the lexer on the UI thread (§12.1): it holds one snapshot replaced whole, so an overlap only costs a rescan. `Engine.complete` = `analyze` → route → provider → rank → insertion; any exception in it becomes the marker `completion failed: …` (completion never raises into the prompt). Complete-while-typing is off in the MVP.

Warm-up: `repl.completer.LazyCompleter.start()`, from the first prompt's `pre_run`, starts one daemon thread that imports the engine and calls `Engine.warm_up()` (synchronous): commands index, `carapace --list`, module list. A step that fails is skipped silently (an exception in a thread would print over the prompt); the first Tab that needs it does the work again. Threads that may overlap: the warm-up, ptk's completion thread, the main thread once the user runs a command, and (M8) the jedi worker (§13.9). Shared state: xonsh's `CommandsCache` (not thread-safe: `XonshBackend.command_names` holds a lock, §10.6), `XSH.env` and the namespace (read only), and `functools.cache` lists (computed twice at worst). Free-threaded Python is not supported.

Markers are not menu rows (ptk applies a lone completion and closes the menu): the completer hands them to `on_markers`, and the REPL shows them in ptk's bottom toolbar (`Repl._show_markers`), cleared by the next change of the text or the cursor, and shown only while the buffer is the one asked about (T7.9). A terminal that does not answer cursor-position requests (the agent-tui harness) does not draw the toolbar at all.

### 13.8 Latency budgets and how they are tested

Python 3.12 is no longer supported (T12.0c): the 3.12 measurements below are history.

| Budget (study §1.2) | MVP target | Test |
|---|---|---|
| F1 `analyze` | ≤ 1 ms p99 per keystroke, whatever the buffer size (decision 44): cold on a 300-char statement; through `Analyzer` after a one-character edit on the last line of a 10 kB buffer. Guard on full scans: 2 kB ≤ 3 ms p99 | `tests/completion/test_analyze_perf.py`, `tests/syntax/test_scanner_perf.py` (mixed SPEC text, `tests.programs.mixed_text`) |
| F2 in-process kinds (commands, paths ≤ 1k entries, env, Py static) | p95 ≤ 30 ms warm | engine with real `Sources` over a temp dir and a synthetic 5k-command index |
| F3 external provider | p95 ≤ 100 ms warm; hard timeout 2 s with a marker | fake carapace script with delays (10 ms, 3 s) |
| F5 startup | no completion import before the first prompt; first Tab ≤ 200 ms | import-time check (`python -X importtime`) and a timed first `complete` |
| F6 never block typing | completion off the UI thread; no key lost while jedi's warm-up runs (keystroke p95 21–29 ms on a first session, ≤ 16 ms with a populated cache; T8.3) | REPL test with ptk pipe input: keys typed while a slow fake provider runs are not lost |
| F7 no wasted work | only routed providers run | fake providers count calls per context table row |
| F4 jedi inference (M8) | p95 ≤ 150 ms warm per shape of §13.9's measured list (measured 20–137 ms, T8.3); the first Tab after warm-up ≤ 300 ms for the warmed shapes (measured ≤ 149 ms); hard timeout `config.completion_timeout` with a marker | `tests/completion/test_jedi_perf.py` (marker perf), real jedi on stdlib shapes |
| F8 highlighting (M8) | a keystroke at the end of a 10 kB buffer (shared-cache scan + fragments of 40 lines) ≤ 2 ms p99; a 300-character statement from scratch ≤ 1 ms p99; a keystroke in one 10 kB statement ≤ 20 ms p99 (T9.0b) | `tests/repl/test_lexer_perf.py` (marker perf), `tests.programs.mixed_text` |
| L1 semantic tokens (M20, §21) | 10 kB document, one-character edit at the end: scan through its cache, `spans`, encoding ≤ 20 ms p95 (parts measured at T20.1: 8.8 + 2.5 ms median); L1b a new 10 kB document ≤ 40 ms p95. Thresholds at 3× (60 and 120 ms, decision 133); measured at T20.3 on a loaded desktop: L1 median 11–13 ms (spans 8, encoding 2.2, cached scan 0.1), p95 about 18 ms alone and 24–30 ms in pytest, over the budget under load; L1b median 23–26 ms, p95 36–50 ms | `tests/lsp/test_lsp_perf.py` (T20.3) |
| L2 completion in the server (M20, §21) | in-process kinds through the completion handler, cursor at the end of a 10 kB document: p95 ≤ 30 ms (F2's budget) | `tests/lsp/test_lsp_perf.py` (T20.5); threshold 3× (90 ms, decision 133); measured at T20.5 with 5k commands on `$PATH`: median 11 ms, p95 14 ms |

Perf tests carry the `perf` marker; CI runs them in a separate step with thresholds at 3× the budgets (study §4.8). **`-m perf` after M8** (M8 review): 53 tests in 50 s, of which jedi's F4 rows take about 42 s (each of 29 shapes runs the whole warm-up, then 21 inferences). T9.0c measures one shape per module family after one shared warm-up and brings the run back near 20 s; the other shapes stay correctness rows in `test_jedi.py`. The 3× threshold of F4 (450 ms) is the project rule; the real p95 is 20–137 ms, and `Counter` (134–137 ms) sits near the 150 ms budget, which only a milestone's re-measurement sees. **After M9** (M9 review): 40 tests, 31 s on 3.14 and 34 s on 3.12, all green on both (T9.0c's 25 s target is missed by the cold first Tab's subprocess, about 4 s; accepted); F1, F4 (with T9.7's header shape) and F8 unchanged by nesting, which adds no checkpoint, no frame and no scan state that crosses a line.

**F6 during jedi's warm-up** (M8 review, measured with GC callbacks): the long stalls are not jedi's parsing but the cycle collector, which holds the GIL. On 3.12 a full (generation 2) collection during the warm-up takes 83–93 ms (the worst keystroke of T8.3, 117 ms, was on 3.12); 3.14's incremental collector stays under 26 ms. After the warm-up jedi holds about 400 k tracked objects and 56 MB, which every later full collection of the session walks. Thread priority, smaller warm-up steps or yielding do not touch a collection. The same heap slows every in-process completion afterwards: F2's 5k command names go from 24 to 108–140 ms p95 on 3.12 once jedi has warmed up in the process (18 → 50 ms on 3.14), so `-m perf` on 3.12 fails F2's `cmd-` and empty rows when they run after the jedi rows (they pass alone). `gc.freeze()` after jedi's import and after each warm-up shape moves those objects out of every later collection (measured: F2 back to 20–23 ms p95 on 3.12; the worst pause during the warm-up 77 → 29 ms on 3.12, 30 → 10 ms on 3.14). T9.0c does it (decision 88's interim); a helper process would remove the sharing altogether.

**F2 after M4 (review).** Measured on this machine, warm, real session (5.3k commands, 59 `$PATH` entries): every kind but one stays under 6 ms (paths in 1k entries 5–8 ms, `$` 1.4 ms for 266 variables, Python names 0.5 ms; `xonsh`'s cache refresh is 1.7 ms of it). The exception is a command name with an empty or one-letter prefix: all 5.3k names are ranked and quoted, 26–30 ms median and 33–38 ms p95, over the budget; quoting is 60 % of it (`quoting._bare` walks every character). A fast path for names with no special character brings it to 18 ms / 24 ms (T5.0). The cost is linear in the number of candidates, so a slower machine or a larger `$PATH` can still exceed 30 ms there; the next step, if measured, is to stream items to ptk with the insertion computed per yielded item (time to menu = analysis + provider + rank, ≈ 10 ms). F3: carapace answers `ls -` in 25 ms and `git ` in 45 ms. Warm-up: 80 ms in its thread. **F2 in T7.9** (same machine, 5k synthetic commands, warm): an empty or one-letter prefix 12.5-13 ms median, 14-17 ms p95; `cmd-1` 2.7 ms. Under 30 ms, so item 7 (streaming) is not done; the Tab on an empty name pays it only after "y" (decision 48).

**F1 after M2 (review ruling).** Measured on Python 3.14 with dense mixed text (SPEC lines and blocks, ≈ 2.6 characters per token): the full scan costs ≈ 1 µs per character (2.6 µs per token, spread over the handlers with no hot spot). `analyze` p99: 0.07 ms on 40 characters, 0.12 ms on 80, 0.52 ms on 300, 0.76 ms on 500, 1.4 ms on 1 kB, 2.7 ms on 2 kB, 13–15 ms on 10 kB. The old target (1 ms on 2 kB) came from the study's rationale (analysis on every keystroke, sharing the highlighting scan, inside a 16 ms frame) and from E9's prototype, which scanned far less detail. In the MVP, analysis runs on Tab only, inside F2's 30 ms, so 2 ms is not visible; but the cost grows with the buffer, and highlighting and complete-while-typing will pay it on every keystroke. So the budget is restated per keystroke and met by checkpoints (§7.1): a keystroke rescans the current logical statement, not the buffer. Rejected: a regex fast path that emits several tokens per call (a second form of the word rules in the module that decides modes; at most ≈ 2× and still linear in the buffer); scoping analysis to the current statement without a cache (its start is only known by scanning from the top: strings and brackets span lines); relaxing the budget alone.


### 13.9 Python inference with jedi (M8)

Study §4.4's "jedi path", designed by the M7 review and measured by T8.3 (`notes`), which kept design B below.

- **What it covers.** Attribute completion after a base the static path cannot type: calls `f(x).`, subscripts `d["k"].`, literals `"a b".`, `[1].`, parenthesized expressions, chains that mix them (`Path(p).parent.na`), xoxo forms inside them (`$(ls).split()[0].`), and (T8.6) the input of a value-pipe stage after Python stages (`x |> f |> .a`, `it[0].` inside a stage). Names, plain chains, `Typed` bases and modules stay on the static path (§13.5): the same results as the MVP, at its cost. The split is by shape (§13.3), so a set of candidates never depends on time.
- **Shadow Python** (`completion.shadow`). From the tokens of the statement at the cursor: walk back from the `.` over one primary (an atom, then trailers `(…)`, `[…]`, `.name`; strings and closed xoxo forms are atoms) to its first token. The shadow is a preamble plus `text[start:dot] + "." + prefix`, in which every xoxo form is replaced by a placeholder `__xoxo_s{n}__` declared in the preamble with its fixed type: `$(…)` `str`; `![…]` and `$?` `Result`; `!(…)` `Job` (imported from `xoxo.runtime.types`); `$NAME` `str`, or `list[str]` when the variable's value is a sequence (`$PATH`), which the provider reads through `Sources` (analysis reads no runtime state). `__xoxo_…__` names are reserved (T7.10), so placeholders cannot clash. `Shadow(source, line, column, free_names, env)`: `free_names` are the plain names the expression reads, which the provider declares (below); `env` maps each `$NAME` placeholder to its variable. Building the shadow is a function of the text (P1) and runs nothing. **Value-pipe stages (T8.6):** when the primary is in a stage that is a `.` stage (`|> .a.`, read as `it.a.`) or has a free `it`, the stages before it become assignments `__xoxo_v{k}__` from the chain's first operand (after the nearest boundary or opening bracket at the chain's depth), `it` is bound to the last one, then comes the primary. A Unix pipeline on the left of `|>`, and the stage after `|$`, give `str` (S§3.2: the text of its stdout; the task text said `Result` for `|$`, but a `|>` after it receives text, S§6.2's `|$ jq … |> .splitlines()`). `<|` stages apply the value on their left to the stage (`f <| x` is `f(x)`) and do not bind `it`.
- **Headers of the line (M9, decision 96, optional: T9.7).** The walk-back and the value-pipe chains stop at a header colon (`_BOUNDARY_TOKENS`), so a name bound by a header of the same line (`for p in ps: p.na⇥`) is not in the namespace and gets the static path's marker "`p` is not defined". When the statement at the cursor follows header colons on its logical line, the shadow starts with those headers as indented Python (each from its keyword to its colon, rendered like any range: placeholders, free names; a clause header gets a dummy opener at its indentation: `if True: pass` before `elif`/`else`, `try: pass` before `except`/`finally`, `match None:` before `case`; a value pipe in a header is rendered as the stage assignments above, before it), then the stage lines and the expression, one level deeper per header. (T12.4, built; decision 102) A same-line clause before the cursor (`if a: x() else: p.na⇥`) goes at the level of the header it binds to, after a `pass` body, and the headers it closes are dropped. The names the headers bind (read with `ast` from the rendered headers followed by `pass`: `for` targets, `as` names, parameters, `case` captures, `:=`) are not free names. A plain chain whose first name a header of the line binds gets an `Expr` base with that shadow instead of the static `Attr`. Still a function of the text (P1), and source only (P2). The headers of earlier lines that enclose the cursor are not included (§20). Built in T9.7 as written (`shadow._headers`, `header_names`). The M9 review found `_bound_names` walking the whole header: a comprehension's target or a lambda's parameter counts as bound although it does not leak (`if any(p.ok for p in ps): p.na⇥` sends `p` to jedi, which finds it undefined, instead of the session's `p`); T10.0c keeps the names of the headers' own scope only (a `:=` in a comprehension still binds, PEP 572).
- **No live objects (P2).** jedi's `Interpreter` probes the objects it is given. Measured in the M7 review (jedi 0.20.1 in safe mode, `allow_unsafe_interpreter_executions = False`): for `trap.`, `trap.x.`, `trap[0].` it calls the instance's `__getattr__("__wrapped__")` and `__dir__`, and it descends into live containers (`rows[0].` reads the list), where the same probes reach user objects. So the interim design (decision 85) gives jedi no objects: `jedi.Script(source, environment=jedi.InterpreterEnvironment())`, where the preamble declares each free name from what can be read without running code: a module object → `import
  <module.__name__> as <name>` (only a module in `sys.modules`); an instance of a class
  importable by its `__module__` and `__qualname__` from a module in `sys.modules` → `<name>: <module>.<qualname>`; such a class → `<name> = <module>.<qualname>`; an exact `list`, `tuple`, `set` or `dict` → that type, with the class of its first item (or first key and value) when importable the same way (`rows: list[pathlib.Path]`); anything else → no declaration (jedi knows nothing of it, the result is empty: marker "python: `x` cannot be inferred"). Classes are read with `type(obj)` and through `type.__dict__` as in §13.5, never with `getattr` on the object. jedi must not import a module that is not in `sys.modules` (it parses pure-Python sources; T8.3 checks a compiled one). **A module is declared only when jedi reads it from its file** (T8.5, measured): jedi asks every finder of `sys.meta_path`, and a finder whose loader has no file (an import hook such as pytest's rewriter) makes jedi import the module and read its live objects, so a trap class fires. The provider declares a module, and a class of it, only when the module and each package above it that is loaded has a `SourceFileLoader`, an `ExtensionFileLoader` or the `BuiltinImporter` for loader (read from `__spec__` by identity); a class of another module (one defined at the prompt, or loaded by a hook) gets no declaration and the marker (decision 89). The frozen stdlib modules of 3.11+ (`os`, `os.path`, `posixpath`, `codecs`, `abc`, `stat`, …) have the `FrozenImporter`: jedi skips a spec whose origin is `frozen` and reads the file through `PathFinder` (with no file it finds nothing), so it is a loader of the list too (T9.0a; before it, `os.getcwd().spl⇥` gave "`os` cannot be inferred"). Classes are compared by identity only: `cls in (list, …)` calls a user metaclass's `__eq__` (M8 review, a trap row), and `isinstance` reads a user `__class__`. An env placeholder is `str`, or `list[str]` when `Sources.env_is_sequence(name)` (§13.2). T8.3 tried `Interpreter` over a namespace filtered to provably plain objects: it fires traps held by containers and by the attributes of plain instances, so design B (this one) stays (decision 85). A class is read through `type.__dict__["__module__"].__get__(cls)` and `type.__dict__["__qualname__"].__get__(cls)` (`__qualname__` is not in the class's own dict). **Imports.** jedi imports nothing. It imports a compiled module that a parsed module imports and that is not loaded yet with `__import__`, in one function (`jedi.inference.compiled.access.load_module(inference_state, dotted_name, sys_path)`), so the import system first runs the `__init__.py` of the packages above it, which is library Python (the M8 review: `def f(): import yaml; …` then `m.f().get_⇥` imported `yaml`, `yaml.cyaml` and `yaml._yaml`); meanwhile it swaps `sys.path` process-wide, and a failed import makes it `warnings.warn` from its thread. So `_load()` replaces that function once (T9.0a, decision 85, `_guard_imports`): a module already in `sys.modules` gives jedi's access to it (`access.create_access_path`, what the original returns after its import) with no swap; anything else gives `None`, the original's answer for a module it cannot import. The wrapper never imports. It and `create_access_path` are jedi's internal API: `jedi>=0.19,<0.21` and `tests/completion/test_jedi_compat.py` pin them (a new jedi is a deliberate upgrade, risk 2 of §19). With it, jedi imports nothing; it still swaps `sys.path` while it looks a module up (`get_module_info`), a narrow race with user code that runs during the warm-up or a timed-out job (§19).
- **Threading and timeout.** jedi runs in one daemon worker thread (`_Worker`: a queue and a thread of its own, made by the warm-up or the first request; not a `ThreadPoolExecutor`, whose threads the interpreter joins at exit, so ^D during the warm-up would wait for it). The M8 review pressed ^D 0–2.5 s after the first prompt on an empty cache about 150 times and saw 2 "hangs"; T9.0c found them to be the harness's: a pty reaches EOF while the child is still in `do_exit`, before it can be reaped, so a `waitpid(WNOHANG)` right after the EOF returns 0 (gdb on one such process said "zombie: already terminated"). With the wait polled for up to 10 s, 400 runs on 3.12 and 3.14 all exited 0 (the longest EOF-to-reapable gap: 10 ms), and `tests/e2e/test_pty.py` keeps a row. The provider submits the shadow and waits up to `config.completion_timeout`; on timeout it returns the marker `python: jedi timed out` (P4) and leaves the job running; its answer is kept in a one-entry cache keyed by the shadow source, so the next Tab on the same text answers at once. `drain(timeout)` (for tests, like `reset`) submits an empty job and waits for it, so it ends after every earlier job; `tests/conftest.py`'s autouse fixture first joins any `xoxo-warm` thread (a REPL's warm-up may still be importing this module when its test ends: T14.0b; 59 of 5072 tests in one run, the longest wait 7.7 s) and then calls it after each test, because a job left running changes the process's descriptors and recursion limit (jedi's `higher_recursion_limit`) under the next test of the worker (T13.0a). jedi cannot be cancelled; ptk runs one completion at a time, so at most one request waits behind a running job. The GIL: jedi competes with the UI thread in 5 ms slices, so typing stays live (an F6 row with a slow jedi); the cycle collector is the exception, it holds the GIL for a whole collection (up to 93 ms on 3.12 during the warm-up; §13.8), and every later full collection walks jedi's objects (F2 on 3.12: 24 → 108–140 ms p95), so `warm_up()` calls `gc.freeze()` after jedi's import and after each shape, and the worker after any later job that takes more than 0.5 s (T9.0c, decision 88's interim; measured with a first `numpy` inference, 1 s: F2 16 → 46 ms on 3.14 and 19 → 83 ms on 3.12 without the freeze, 19–20 ms with it). Memory: the warm-up adds about 56 MB and 400 k objects to the shell's process.
- **Warm-up.** `Engine.warm_up()` (its thread, after the first prompt) imports jedi and infers a fixed list of shapes once (`"".`, `pathlib.Path("").`, `subprocess.run([]).`, a `Result` placeholder, `re.match("", "").`, a `list[pathlib.Path]` subscript; T8.3's W2) so that the first Tab finds their modules parsed: 0.7–0.8 s in its thread with a populated cache, 2.0–2.3 s on the first session ever (3.6 s on 3.12 in the M8 review, with GC callbacks timing it); typing loses no key (keystroke p95 ≤ 29 ms during it). jedi's cache directory is `$XDG_CACHE_HOME/xoxo/jedi` (`jedi.settings.cache_directory`); tests point it at a temp dir. The cache matters: a first completion in a fresh process is 0.9–1.4 s with an empty cache directory and 0.16–0.36 s with a populated one.
- **The parse cache on disk** (`cache_directory()`, `$XDG_CACHE_HOME/xoxo/jedi`; the M20 review). parso writes its pickles in place, and its loader catches only `FileNotFoundError`. A process that exits while the warm-up writes (a REPL closed at once, an editor that stops `xoxo-lsp`) leaves a truncated file, which stays newer than its source: every later job that reads it fails with `UnpicklingError` (marker `completion failed: …`) in the REPL and the server alike, until the file is removed. T21.0a: when a job raises `EOFError` or `pickle.UnpicklingError`, the worker clears the directory and runs the job once more (any other exception: no retry).
- **Absent or off.** jedi is a dependency. If its import fails (a broken install) the marker is `python: jedi is not available`; `config.jedi = False` gives `python: jedi is off`. The static path is the same either way.
- **Candidates.** The names jedi returns that match the prefix (§13.6, hidden rule included); meta = jedi's `type` (`function`, `property`, `instance`, …). Insertion: names only (§13.5).
- **Measured (M7 review, this machine, Python 3.14, jedi 0.20.1, in-process).** Import 73 ms (225 ms with a cold disk cache). Warm medians over 15 runs: `os.path.jo` 1 ms; `rows[0].pa` 2 ms with `Interpreter`, 54 ms with `Script` and a `list[Path]` stub; `"a b".upper().spl` 55 ms; `Path("x").re` 48 ms; `subprocess.run([…]).std` 33 ms; `re.match(…).gr` 17 ms; `collections.Counter("ab").most` 100 ms (max 134 ms). First runs, cold: 100–350 ms, and 1.0–1.3 s for the first shape that parses `pathlib`. So F4's warm budget holds for these shapes; the first Tab needs the warm-up, and a large module not warmed can exceed the timeout (a marker, then Tab again). T8.3 measures again on 3.12 and 3.14 and fixes the warm-up list. **T8.3 (this machine, jedi 0.20.1, design B, populated cache, warm):** median 17–105 ms, p95 20–137 ms per shape on both versions (`counter` is the slowest: 103 / 134 ms); the first Tab after the warm-up 17–149 ms; import 39–54 ms.

### 13.10 Brace alternatives (M15: T15.8, T15.9)

Brace expansion (decision 109) made `cp f{,.bak}` and `ls src/{a,b}` everyday words, and Tab in them gave nothing (row 52 of the completion study: "paths on the current alternative", later). This is completion only: no syntax, SPEC or runtime change.

- **Where braces count.** In the word being completed of a `CmdArg` only, and only the `{`, `,` and `}` of its `W_TEXT` tokens (not quoted, not escaped, not in `${…}`, not inside a nested `$(…)` or `@(…)`, which is a command of its own). A command name and a redirection target with braces are errors, and braces are literal in a `NAME=value` prefix (decision 109): `CmdName`, `Redir` and `EnvAssignVal` keep reading `{` as text, as today.
- **The alternative at the cursor.** The word's text up to the cursor is read left to right with a stack: `{` opens a level; `,` at a level starts its next alternative; `}` closes the innermost level. A `{` still open at the cursor makes a brace alternative, even before its first `,` (`ls {co|`: a file named `{co…` is rare, and the open `{` is what the user is typing). The path it names is the word with, for each open level, its `{` and the alternatives before the current one removed: `src/{main.py,ut` → `src/ut`, `a{x,b{c,d` → `abd`, `{src/co` → `src/co`, `--include={src,te` → `--include=te` (`value_start` still applies).
- **A closed group in the kept text.** A `{…}` closed before the cursor and left in the path (`ls {a,b}/fo|`, `ls x{1..3}y{a,`) stands for several paths: no candidates and the marker ``paths: not completed after a closed `{…}` ``. Only a group that is a brace expansion counts: one with a `,` at its own level, or whose whole text is a sequence (`{1..3}`, `{01..10}`, `{a..e..2}`, `{-2..2}`: S§5.3's shape); `{}`, `{x}`, `{..}`, `{src/..}` and `{a..}` are literal text (`find . -exec rm {} +` completes as today). A closed group inside an alternative already left behind is removed with it and never counts. (Listing the union of the paths is left for later.)
- **Substitutions and `~`.** The kept text is decoded or kept as source text by the rules of §13.6 (`$HOME/{Doc` resolves `$HOME`; `$(…)`, `@(…)`, `$?` give the marker). A kept text that starts with an unquoted `~` is the home directory: the runtime expands `~` after the braces (`echo {~/a,b}` prints the home's `a`).
- **Route.** Paths (directories for `cd`, `pushd`); never carapace, which would read the braces as typed.
- **Insertion.** The candidate replaces the current alternative only (from just after its `{` or `,` to the cursor), written again whole from `brace_head` on, with the directory typed inside the alternative (`{src/co|` → `{src/common/`). Built so (T15.9, accepted by the M15 review): the text starts at `brace_head` even when `value_start` is past it, so an `--opt=` typed inside the alternative is kept; a name begun in the head is not written again (`a/b{c,d|` with `bdx` writes `dx`). A directory ends with `/`; a file gets no space and no closer: the brace is still open and the user goes on with `,` or `}`. A quote the user opened in the alternative stays open (§13.6). A name with a `,` is single-quoted (opened and closed by the insertion): `\,` is not an escape (decision 14) and an unquoted `,` would split the alternative; `{` and `}` are backslash-escaped as everywhere.
- **Cost.** Only a word whose `W_TEXT` holds a `{` is read, character by character, once per Tab: F1 and F2 (§13.8) do not move; T15.9 adds a row to each.

## 14. State

| State | Lives in | Mutated by |
|---|---|---|
| Environment (typed) | `XSH.env` (via `backend.env`) | `$NAME = …` (`O.env`), xonsh builtins (`cd` sets `$PWD`), `subshell` restore |
| cwd | the process (`os.getcwd()`) | `cd` (xonsh alias), `subshell` restore, Python code |
| Directory stack | `xonsh.dirstack.DIRSTACK` | `pushd`/`popd`, `subshell` restore |
| Current destination | file descriptors 0/1/2 of the process | `runtime.streams.destination` only |
| `$?` (last `Result`) | `Session.last_result` | `Ops.run`, `Job.wait` (every pipeline when it ends), `Ops.reset` (after a top-level P statement, T21.11), the REPL (^C: 130; a reported error, decision 67) |
| `$LAST_RETURN_CODE` | `XSH.env` | the `Session.last_result` setter only (decision 55, T7.0c); not restored by `subshell` |
| User namespace | `Session.namespace` (dict; also `XSH.ctx`) | executed code |
| Aliases, builtins | `XSH.aliases` (T21.3: xoxo's `XoxoAliases`, §10.8; string aliases stored compiled) | `aliases[…] = …`, `alias`/`unalias` (T21.5), rc file, `source-bash` |
| Running aliases (T21.3) | `runtime.aliases`' `ContextVar` | `Ops` around a list or function alias's group |
| Job table | xonsh (`XSH.all_jobs`, `xonsh.procs.jobs`) | `run_subproc` with `"&"` (`p &` and `!(p)`), `jobs`/`fg`/`bg`; read by the REPL's job notices (T7.5) |
| Pending `exit` | `XSH.exit` | xonsh's `exit`; read by `backend.take_exit` |
| History | `FileHistory` file | the REPL on accept |
| Source of compiled inputs | `linecache.cache` | `compile_xoxo` |
| Temp files | session temp dir | `Ops.run`, `capture`, removed after reading |
| Completion caches | xonsh's `CommandsCache` (commands, keyed by `$PATH` mtimes and aliases), `Engine`'s `Analyzer` (last scan), `functools.cache` in the providers (carapace list per binary, module list, users) | warm-up thread, provider calls |
| Last scan (M8) | the REPL's `ScanCache`, shared by the lexer (UI thread) and the `Analyzer` (completion thread) (§12.1) | each keystroke (lexer), each Tab (analysis) |
| jedi (M8) | the jedi worker thread, its one-entry answer cache, jedi's parse cache in memory and in `$XDG_CACHE_HOME/xoxo/jedi` (§13.9; shared by the REPL and `xoxo-lsp`; a truncated pickle there is cleared and the job retried, T21.0a) | warm-up, jedi requests |
| Settings | `xoxo.config.config` | rc file (read once, before the first prompt; `history_path` is read when the `PromptSession` is built; M8: `highlight` and `style` too; `prompt_toolkit` too) |


## 15. Testing

Fast by default: everything except `tests/backend` and `tests/e2e` runs without xonsh and without processes. The xonsh session is booted once per test session (≈ 0.4 s). Target: the default run without `tests/e2e` under 10 s (3.5 s at M3). An e2e test starts `python -m xoxo`, which boots xonsh: 0.4–1.8 s each, ≈ 24 s of the 28 s run at M3. So e2e tests cover only what needs a real process and terminal, and put several statements in one `xoxo -c` run; behaviour that `Ops` over `FakeBackend` or `tests/backend` can show is tested there.

```
tests/
├── conftest.py               markers (e2e, perf), fixtures: FakeBackend, FakeSources, xonsh_session,
│                             the autouse drain of the jedi worker (T13.0a)
├── fakes.py                  FakeBackend (records Commands, scripted statuses), FakeSources
├── cases.py                  shared tables: SPEC §14 and §12 examples, review P6/P2 pairs
├── test_layers.py            import rules of §5.2
├── syntax/
│   ├── helpers.py            compact renderings: `show` (KIND[text] …), `modes`, `frames`
│   ├── test_scanner*.py      tables per concern (frames/P text, words, ops, modes):
│   │                         text → "STMT_U W_TEXT[ls] PIPE[|] …"
│   ├── test_statement_start.py   §7.3 rows (keywords, OPEN-1, P2 errors, `@name`, `@@`)
│   ├── test_rule1.py         hypothesis: mode of a prefix = mode in the full scan
│   ├── test_scan_cache.py    M4: resumed scans equal full scans over random edits
│   ├── test_scanner_perf.py  F1 full-scan guard (marker perf)
│   ├── test_parser.py        source → compact s-expression of the xoxo AST
│   ├── test_braces.py        brace expansion: word → parts, the 1000-word limit, placement errors
│   ├── test_diagnostics.py   each ERROR rule: (text, message substring, span)
│   ├── test_status.py        (text, COMPLETE | INCOMPLETE | INVALID)
│   ├── test_nesting.py       M9: the nesting plan (§8.1), rows rendered with `→` for a tab
│   │                         (T12.3: `·` for a space the rewriting adds)
│   └── test_highlight.py     M8: text → compact spans (`u.command[ls] u.word[-la] …`);
│                             spans in order, inside the text (property)
├── test_cli.py               argument handling of `xoxo`
├── compiler/
│   ├── test_lowering.py      golden: source → ast.unparse(lowered) (seed: §9.6, all of SPEC §14);
│   │                         the FAILURES and DISPLAYS tables of decisions 18 and 21 (M6)
│   ├── test_prewrite.py      P region → rewritten text and position map
│   ├── test_posmap.py        position maps and syntax-error mapping
│   ├── test_vpipes.py        spines, sentinels, folding (M6)
│   ├── test_bash_forms.py    M14: bash form → message and hint; near misses (§11)
│   ├── test_abi.py           every name the compiler emits exists on `Ops`
│   ├── test_positions.py     tracebacks and syntax errors point at the xoxo span (E5)
│   ├── test_nested.py        M9: nested lines lower as the indented Python they stand for
│   │                         (hypothesis, collapse property); no nest point, no change
│   └── test_checks.py        effect rule, free `it`, await/yield/:= errors
├── runtime/
│   ├── test_expand.py        word expansion table (FakeBackend env, temp dir for globs)
│   ├── test_convert.py       §8 tables
│   ├── test_ops.py           Ops over FakeBackend: Commands built, captures, check rules
│   ├── test_destination.py   fd swap with real child processes (`sh -c`)
│   ├── test_types.py         `Result`, `Job`, `CommandError` behaviour and messages
│   └── test_subshell.py      cwd/env/dirstack/umask restored; exit inside
├── completion/
│   ├── contexts.py           the table: ("text with | cursor", expected Context); seeded
│   │                         with the study's 64 rows
│   ├── test_contexts.py      runs the table
│   ├── test_properties.py    mode agreement with the full scan, cached = uncached,
│   │                         runtime independence (perturbed FakeSources), no-exec (trap
│   │                         namespace), stable order (shuffled providers)
│   ├── test_quoting.py       hypothesis round trip: insert into each quote context, then
│   │                         parse + expand the word → exactly the name
│   ├── test_routes.py        fake providers; call counts per kind (F7)
│   ├── test_providers.py, test_paths.py, test_python_provider.py, test_carapace.py,
│   │   test_rank.py, test_engine.py   one file per provider or stage
│   ├── test_analyze_perf.py  F1 (marker perf)
│   ├── test_perf.py          F2, F3, F5–F7 (marker perf)
│   ├── test_shadow.py        M8: ("text with ¦", shadow source and free names) table
│   ├── test_jedi.py          M8: provider rows over real jedi; P2 traps; timeout marker
│   └── test_jedi_perf.py     M8: F4 (marker perf)
├── interpreter/              execute (FakeBackend), errors (reports and carets), sources,
│                             startup (rc file), shopt, decode_source
├── repl/                     keys (Enter on a ptk Buffer), repl, completion, prompt, hooks,
│                             atuin; M8: lexer (fragments, style),
│                             test_lexer_perf.py (F8, marker perf)
├── backend/
│   ├── test_xonsh_compat.py  every internal of §10.6 (fails loudly on change)
│   └── test_xonsh_backend.py real pipelines: statuses, redirects, |&, env, 127, signals
└── e2e/
    ├── test_scripts.py       `xoxo -c` and files: SPEC §14 lines with real commands
    ├── test_complete.py      `xoxo --complete`
    └── test_repl.py          ptk pipe input: continuation, Tab, display, `$?`, ^C
```

Table rows are written as compact Python literals so a row is one line. Golden lowering tests compare `ast.unparse` output; `pytest --update-golden` rewrites expected values in `tests/compiler/golden/`. A few manual agent-tui scenarios (Tab menus, ^Z/`fg`, `less`) are documented in `tests/e2e/README` for releases; they are not part of CI.


## 16. Tooling

- **uv** drives everything; no mise (uv covers Python, the venv and the tools).
- **Build**: hatchling. **Python**: decision 6. mypy's `python_version` and ruff's `target-version` are the lowest supported version, so a newer API or syntax is flagged unless guarded.
- **Dependencies**: `xonsh==0.25.*`, `prompt_toolkit>=3.0.50`; T15.1: `bracex>=3.2,<4`; M8: `jedi>=0.19` (§13.9; pure Python, with `parso`). The xonsh pin moves only with a passing `test_xonsh_compat.py`.
- **PEP 735 groups**: `dev = ["pytest>=8", "hypothesis>=6", "ruff>=0.8", "mypy>=1.13", "pre-commit>=4"]`.
- **pygls** (M20, T20.2; decision 123, changed by the PO on 2026-11-22: no extra): a normal dependency, `pygls>=2.1,<3` (2.1.1 brings `lsprotocol` 2025.0.0 and `cattrs`). Users: `uv tool install xoxo`.
- **Lint/format**: ruff (template's rule set: E, F, B, I, UP, SIM, TCH, RUF), ruff format; `extend-exclude = ["*.md"]` (ruff would reformat code blocks in the design docs).
- **Types**: mypy (the template's choice and xonsh's), `strict = true` for `xoxo.*`; `[[tool.mypy.overrides]] module = "xonsh.*"`, `ignore_missing_imports = true`, `follow_imports = "skip"`.
- **pre-commit** (decision 122): ruff, ruff format and mypy are local hooks that run the locked versions (`uv run --frozen`), so the hook, CI and `uv run` agree; the `pre-commit-hooks` checks stay.
- **pytest**: `testpaths = ["tests"]`, markers `e2e`, `perf`; default `addopts = "-m 'not perf'"`.
- **Entry point**: `[project.scripts] xoxo = "xoxo.__main__:run"` (T10.0b: the entry module's first line sets SIGINT's default action, §12 "Scripts"). M20 (T20.2): `xoxo-lsp = "xoxo.lsp.__main__:run"` (§21).
- **CI** (`.github/workflows/test.yml`, from the template): Linux, the suite on each supported Python, `-m perf` on the newest; `uv sync`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`, `uv run pytest`, then `uv run pytest -m perf`. macOS later.

Commands:

```
uv sync                       # create .venv with dev group
uv run xoxo                   # REPL
uv run pytest                 # tests (no perf)
uv run pytest -m perf         # latency budgets
uv run ruff check --fix && uv run ruff format
uv run mypy src
uv run xoxo --complete 'git ch'      # completion as JSON, for debugging
uv run xoxo --dump python file.xo    # lowered Python
```


### 16.1 Documentation (M13; built)

The PO's notes of 2026-11-19 (`notes`): the project's text is too much to read; each thing should be written in one or two places; a small `docs/` like xonsh's (`../xonsh/docs/`) shows what matters and points to SPEC (or readable code) for details; each aspect is tagged so the PO can approve or amend it; decisions too minor for the docs need no confirmation; the README loses its details; STATUS becomes short. Decisions 107 and 108.

- **Who reads what.** `docs/` and `README.md` are the user's (and the PO's review surface). `SPEC.md` stays the language's reference. `ARCHITECTURE.md`, `TASKS.md` and `notes` are the agents'; the PO need not read them. §17 keeps every decision, minor ones included: that is the "not prominent" list. A §17 row that has a docs page names it in its "Spec § / tag" column.
- **Pages** (Markdown, read on the forge or in an editor; no site generator, no build step besides `tools/gen_docs.py`):
  - `docs/README.md`: the index (one line per page) and the tags.
  - `docs/language.md`: the language in one sitting: the two modes and how a line picks one, commands and their words, Python, `$`/`@`, captures and results, chains and value pipes, failures, one-line blocks, scripts. Each section a few lines and an example, then "SPEC §n" for the rules.
  - `docs/interactive.md`: the prompt, Enter and continuation, history (and atuin), completion, highlighting, jobs.
  - `docs/keys.md`: every key xoxo binds or changes, one table (key, what it does, tag); ptk's own keys that it keeps, in one line with a pointer to ptk.
  - `docs/config.md`: the rc file and every `config` field (type, default, one line); the style classes and `prompt_toolkit` options moved from the README; `examples/rc.xo` is the commented copy.
  - `docs/differences_from_xonsh.g.md` and `../docs/differences_from_xonsh.g.html` (both generated): the differences from xonsh, below.
  - `docs/differences_from_bash.md`: the differences from bash, grouped by reason. What a user does not need to be told goes nowhere (the PO's example: the Tab question on an empty command name; the code has it, the user meets it). A page may repeat a rule of another in one line with a link, never in a paragraph.
- **Tags** (decision 108, interim). Each section of a page (a `###` heading, or a table row in `keys.md` and the xonsh table) carries one tag, written last in the heading or in a "Tag" column as one word in brackets: `[PO]` (the PO wrote or chose it), `[PO-via-agent]` (an agent proposed, the PO said yes or chose among options), `[agent]` (an agent's decision the PO has not confirmed), `[open]` (waits for the PO: the text gives the interim and the §17 number), `[provisional]` (the PO's choice for now, which they may revisit; decision 141). The tag comes from §17's "Confirm" column and the decision's own text ("PO", "answered by the PO"); a section that only describes ptk's or xonsh's behaviour that xoxo keeps has no tag. The PO approves by changing a tag to `[PO]` (or by telling an agent, who changes it and the §17 row); amends by editing the text, which an agent then carries to SPEC/§17 and the code. `python tools/gen_docs.py --pending` lists every `[agent]` and `[open]` section of `docs/` and `../docs/differences_from_xonsh.toml` (page, heading, §17 numbers): that list replaces STATUS's list of decisions to confirm.
- **The differences from xonsh** (decision 107). The source is `../docs/differences_from_xonsh.toml`, one `[[row]]` per difference: `domain` (the sections of the former XONSH.md: unlearn, modes, words, …), `xonsh`, `xoxo`, `topic` and `notes` (optional), `reasons` (one or more of the list below), `decisions` (§17 numbers), `status` (`mvp` built, `later`, `open`, `no`; today's tags), `tag` (as above), `unlearn` (optional: the row also is one of "Things to unlearn", which the page marks with a badge). A `[[domain]]` has an `id`, a `title`, an optional `intro` and `note`, and a `parent` for a subsection. Reasons (interim; the PO's own examples were "xoxo intent, robustness, bash/posix compat"): `intent` (what xoxo is for: modes, left-to-right typing, predictable completion; was "need"), `robustness` (fail loudly instead of guessing; was "safety"), `bash` (bash's or POSIX's way), `python` (Python's own rule kept), `runtime` (forced by xonsh's runtime), `simplicity` (one way where xonsh has several). `tools/gen_docs.py` (stdlib only: `tomllib`, `json`, `html`) writes:
  - `docs/differences_from_xonsh.g.md`: the rows grouped by domain, with each row's topic, reasons, decisions and tag (a row's notes follow its `xoxo` cell), under a header ("generated from docs/xonsh.toml by tools/gen_docs.py; do not edit") and the reasons' legend. `--pending` skips it: its rows are read from the TOML.
  - `../docs/differences_from_xonsh.g.html`: one self-contained page (the rows as JSON in a `<script>`, no network, no library): group by domain or by reason (a row with two reasons shows under both), filter by status and by tag, light and dark (the system's setting), readable at phone width. Opened as a file in a browser. `tests/test_docs.py` fails when either generated file differs from what the script writes now (the message gives the command), when a row lacks a field or uses an unknown reason, status or tag, and when a relative link in `README.md` or `docs/*.md` points to a missing file or a missing heading anchor.
- **STATUS** (`notes`): at most 30 lines, rewritten, never appended: where the project is (≤ 5 lines), what the PO is asked (`--pending`'s count and the one or two questions that block work, each in ≤ 3 lines with its §17 number), what to do by hand, the resume point for agents. AGENTS.md says so in one line.


## 17. Decisions

`./architecture/decisions.md`

## 18. MVP scope

### In

- **Statements**: U statements (lists); every Python statement; statement-start rules (§7.3); `;`; blocks with P default; a simple statement after a header on the same line; decorators; `@@` as first line of a file.
- **U**: commands; words (bare text, escapes, `'…'`, `"…"`, triple quotes, `$NAME`, `${NAME}`, `${NAME:-default}`, `$?`, `$(L)`, `@(X)`, globs `* ? […] **`, `~`, `~user`); `NAME=v cmd`; `@(list)` in command position; all redirections of §5.4; pipelines `|`, `|&`; `! p`; `&&`/`||` (decision 7); groups `( L )` with redirections; `p &` and `!(p)`; comments; continuation lines.
- **Forms**: `$ L` (statement and the allowed P positions of §7), `![L]`, `!(p)`, `$(L)` (subshell, capture, strip), capture flags (decision 57), `@(X)`, `$NAME` in P (read, assign, augment, `del`), `$?`.
- **Value pipes**: `|>` with all three function-side forms and `it`; `<|` (P and U left sides); `|$ `.
- **Semantics**: `Result`, `CommandError`, failure rules (decision 18), display rule, effect rule, subshells, current destination.
- **Shell**: REPL with multiline input, history, auto-suggest, completion, prompt callable, job control and ^C through xonsh, job notices; `xoxo FILE`, `xoxo -c`, a script on standard input, rc file, `--complete`, `--dump`; signals that end the shell remove its temp dir (decisions 65–70).
- **Completion**: contexts and table, commands, paths, env vars, `~user`, Python static names/attributes/modules, carapace for arguments, xoxo quoting, timeouts with markers, budgets F1–F3, F5–F7.
- **Errors** at xoxo source positions (§11).

### Out (later)

| Item | Why |
|---|---|
| Streaming captured output through `Job` | needs captures through pipes (decision 57) |
| `<(…)` | post-MVP in the spec (`${ L }` and `{ L }`: built 2026-11-22) |
| Arrow lambdas | §17 row 39 |
| One-line nested compound statements | §17 row 38; M9 (below) |
| Splitting capture, `$=NAME` (OPEN-M), glob/word list in P | PO: sugar later |
| `&` on lists and groups; awaitable jobs | decisions 8, 40 |
| `await`/`yield`/`:=` in function sides | decision 26 |
| `it` lint (review P7) | diagnostics, not semantics |
| `source` of xoxo files, `source-xonsh` | decision 56 |
| fish and bash coprocesses, carapace static-tree and narrowing caches, xompletions adapter, fuzzy tier, complete-while-typing, the union of paths after a closed brace group (§13.10) | completion study §4.9 "later"; jedi moved to M8 |
| `.xo` imports (import hook), xontribs, `.xonshrc` | not needed for an interactive shell |
| `pipefail` option | runtime option, later, a `shopt` name (`failglob`: decision 116; `shopt`: 117) |

Borderline calls: **`|$ ` and `<|` are in**: they share the stdin-from-value mechanism with `<<<` and are the U side of value pipes. **Arrow lambdas are out**: they are pure P sugar, and `lambda` works. **Brace expansion was out but an error**, so adding it later broke nothing (decision 109). **carapace is the only external completer**: it covers the most commands with structured, unquoted output; fish/bash bridges need persistent coprocesses (more code) and are next.

The MVP was complete with M7 (reviewed 2026-11-18).

### After the MVP

In the PO's order (2026-11-17): highlighting, completion, one-line nested blocks, then polish. Each is a milestone with the same loop (implementer, then review).

- **M8 Highlighting and Python inference**: §12.1 (highlighting over the shared scan, budget F8); §13.9 (jedi for calls, subscripts, literals and value-pipe stages, budget F4, P2 without live objects); smart case (§13.6, decision 86). The M7 review fixes come first (T8.0a–d). Not taken now, with the reason: fish and bash coprocesses (carapace already bridges the bash, zsh and fish completers it knows), carapace's static-tree cache (F3 is met: 25–45 ms), the narrowing cache (useful only with complete-while-typing, which stays off). Done and reviewed 2026-11-18 (accepted with fixes, T9.0a–c: frozen modules and the import guard for jedi, highlighting per statement, `gc.freeze()` after jedi's warm-up, `-m perf` time and small fixes).
- **M9 One-line nested blocks** (decision 38, SPEC §2 "One-line blocks"): a language change, designed in T9.1 (`notes`, decisions 91–96; 93 and 94 for the PO, built as their interims): scanner errors for what cannot follow a colon or a `;` (§7.3), the nesting plan (§8.1), the rewriting to indented Python (§9.2), Python's messages and warnings at source lines, rows for completion and highlighting after header colons (§12.1, §13.1), and the line's headers in jedi's shadow (§13.9, optional). M8 parts that M9 touches: the highlighting rules after a header colon (soft keywords, command position) and its window per statement (§12.1), the shadow's walk-back and chain boundaries (§13.9), the completion contexts after each header colon. Done and reviewed 2026-11-18 (accepted with fixes, T10.0a–c: `@ ` before a compound header, ^C before `main`, tidying); decisions 93 and 94 stay the PO's, built as their interims.
- **M10**: the M9 review's fixes (T10.0a–c: `@ ` before a compound header, ^C before `main`, tidying). Done and reviewed 2026-11-18 (accepted; the review fixed its own findings: soft keywords after `@ ` highlighted as names, `match: int = 1` refused, a tautological SIGINT row, the ^C row's flake in Python's own start). What follows is the direction session's (polish, §20).
- **M11 Everyday use** (planned by the direction session after M10, 2026-11-18): the PO's notes 2 and 4 of that day (`notes`: Enter in the middle of a whole line, the keys of the grey suggestion and of the history, decisions 97–98), what a session at the prompt showed (one completion candidate left a menu that held Enter back; smart case did not reach carapace's file values, decision 86), and §20's polish: `from xoxo import CommandError, Result, Job` (decision 99), messages for a bare `$(…)` and `@if`, xonsh's builtins out of `@ ⇥`, `source FILE` (decisions 56, 100), the tests' `pty.fork` warning. No SPEC change. Built by T11.1–T11.7 (2026-11-18). Reviewed 2026-11-18 and accepted with fixes. T12.0a: xonsh reaps a pipeline's last process twice, so under load a failed last command reads 0. T12.0b: `cd my⇥⏎` with a quoted directory, decision 101. The review fixed `@if` after a colon itself.
- **M12 Clause lines in Python's columns**: the PO's note 1, a clause on the line after a one-line nested block lines up with its header as in Python (`@ if a: x()` ⏎ `  else: y()`), and their choice of 2026-11-19, a clause on the same line takes the innermost header that can (`if a: for f in fs: g(f) else: y()`). Designed by T12.1 (`notes`): decisions 92, 93, 95 rewritten, 102–105 new, 103 for the PO. T12.2 scanner, T12.3 the plan by columns and the rewriting with spaces, T12.4 REPL and completion, T12.5 end to end. The M11 review's fixes (T12.0a–b) and Python 3.14 only (T12.0c) came first. Built T12.2–T12.5 (2026-11-19). Reviewed 2026-11-19 and accepted. One fix for the tests (T13.0a): a jedi job that outlives its test changes the fd count and the recursion limit of the next tests in its worker (a flake of `test_no_descriptor_leaks`, a Hypothesis warning).
- **M13 atuin, and docs the PO can read**: the PO's priorities of 2026-11-19 (`notes`), planned by the direction session after M12: command hooks and atuin (§12.2, decision 106), the differences from xonsh as TOML with two generated views (decision 107), five tagged `docs/` pages, a short README and STATUS, `tools/gen_docs.py --pending` (§16.1, decision 108). T13.0a (the M12 review's fix) came first. Built T13.1–T13.6 (2026-11-19). Reviewed 2026-11-19 and accepted. Two fixes for the tests (T14.0a–b): a ^C-at-startup row that failed once under load, and the jedi drain fixture that skips a provider still being imported.
- **M14 Bash habits get a hint** (built; planned by the direction session after M13, 2026-11-19): what a bash or zsh user types out of habit gets one message and one hint instead of Python's "invalid syntax", a misleading message or an unexplained command not found (§11 "Bash forms"). Only what is printed changes, never what runs: no SPEC change, no new decision. T14.1 (compile errors), T14.2 (the not-found line), T14.3 end to end. T14.0a–b (the M13 review's test fixes) came first; T14.0a also closed a script's last lost-^C window (§12 "Scripts"). Reviewed 2026-11-19 and accepted. Fixes (T15.0a–e): bash forms over two lines and a multi-line `case`, `$(( 1 + 2 ))` with blanks, `for ((…))` and `select`, one pty driver in the tests, ResourceWarnings shown in the suite.
- **M15 Bash habits, braces** (built; the M14 review's fixes T15.0a–e, then the PO's requests of 2026-11-20/21): brace expansion on `bracex` (decision 109), the OSH comparison (110–114), the builtins in one place (115), `failglob` (116), `shopt` (117), `source` by language (118, the PO's own commit), brace completion (§13.10, T15.8–T15.9). Reviewed 2026-11-21 and accepted. Fixes (T16.0a–c): a `{..}` group read as a sequence by completion, two copies of `_value_start`, a lone `for f in *` at the prompt.
- **M16 `@.`** (built; the M15 review's fixes T16.0a–c, then decision 119, T16.1): the session object `@.env`, `@.imp`, `@.lastcmd` (§10.7). Reviewed 2026-11-22 and accepted. Fixes (T17.0a–g): `match @.…`, the `@.imp` proxy, xonsh's `KeyError` through `@.env`, the slots' meta in completion, and three flaky rows (atuin's order, `source` of a xonsh file in the REPL rows, jedi compat under load).
- **M17 the M16 fixes, decisions 105 and 97** (built; T17.0a–h, T17.1, T17.2): `match @.…`, the `@.imp` proxy, `@.env`'s `KeyError`, the properties' meta, the three flaky rows (T17.0f was a real race in xonsh's detyped copy, fixed in `xonsh_backend`), the CI failure (the atuin row); the Python words in a nested `$ ` command (§7.3); Alt+Enter runs and Shift+Enter is a newline (§12). Reviewed 2026-11-22 and accepted. Fixes (T18.0a–b): T17.0f's fix detypes the whole environment on every read from a thread (14 ms, on each `~/⇥`), and the modifyOtherKeys rows run no command.
- **M18 atuin through xonsh's events** (built; T18.0a–b, the M17 fixes, then the PO's decision 120, T18.1): an environment read from a thread uses xonsh's cached copy; the modifyOtherKeys rows run a command; the REPL fires `on_precommand`, `on_postcommand` and `on_ptk_create`, and atuin's own `atuin init xonsh` replaces `shell.atuin` (§12.2). Reviewed 2026-11-22 and accepted. Fixes (T19.0a–d): the jedi marker row of `test_complete.py` failed twice under load (the child's 2 s deadline), a row for the place of the handlers' bindings, the incomplete ^R choice row names its error, and the indented code blocks that commit 243204e joined.
- **M19 the M18 fixes, then the package split** (built; T19.0a–d, then the PO's decision 121, T19.1): the jedi marker row without the 2 s deadline, a row for the place of `on_ptk_create`'s bindings, the ^R choice row names its error, the joined code blocks restored; `xoxo.shell` split into `xoxo.interpreter` and `xoxo.repl` (§5), `completion.ptk` merged into `repl.completer`; the pre-commit hook runs the locked tools (decision 122). Reviewed 2026-11-22 and accepted, with no fix task.
- **M21 the M20 fixes, aliases, bash globs** (built; planned 2026-11-22 from the PO's notes in TASKS.md "State"; designed in `notes/2026-11-22_aliases-globs-design.md`, decisions 135–140): T21.0a–c (built), then `)` inside `![` (T21.1), globbing through wcmatch with bash's classes and three `shopt` options (T21.2, decision 138; extended globs stay out, 139), string aliases as xoxo U, `alias`/`unalias`, function aliases on the main thread when alone (T21.3–T21.6, §10.8, decisions 135–137). T21.7: the docs, decision 141 (`[provisional]`). Reviewed 2026-11-23 and accepted (T21.10 and T21.11, the PO's of 2026-11-23, stay open in M21). Fixes (T22.0a–e): a function alias that runs its own name is called again through xonsh's table and a replaced builtin is out of reach (decision 142), `which` of a text alias raises, xonsh's frames in a function alias's traceback, `aliases | {…}`, a background function alias's lost output (older than M21).
- **M22 the M21 fixes, `$PWD` and `$?`** (built; the M21 review's fixes T22.0a–e, then the PO's T21.10 and T21.11 of 2026-11-23): a builtin's name inside a user's alias of that name runs the builtin (decision 142), `which` of a text alias, a function alias's traceback without xonsh's frames, `aliases | {…}`, a background function alias's output; `$PWD` follows the real directory (decision 143); a top-level Python statement that ends normally resets `$?` (decision 144). The PO confirmed decisions 139 (no extended globs: T21.8 is not built) and 141. Reviewed 2026-11-23 and accepted. Fixes (T23.0a–c): the `$?` docs claimed `x = $(false)` gives 0 (it raises), `$PWD` stale in a script after a bare `os.chdir`, a completion row that failed once under load.


## 19. Risks

1. **fd-level destination and threads.** A user thread printing during `$(…)` writes into the capture. Acceptable for a single-threaded shell; documented.
2. **xonsh internals.** `_setup_controlling_terminal` is private; `run_subproc`, the redirect tuple forms, `XSH.exit` and `DIRSTACK` are internal. Mitigation: exact version range and `test_xonsh_compat.py`. xonsh's own threads can race with its main thread. The M11 review found one: two reapers of a pipeline's last process, so a status could read 0 under load (§10.6). T12.0a (built) wraps `proc_untraced_waitpid` (`_install_locked_waitpid`); compat rows pin its signature, `Popen._waitpid_lock`, `PrevProcCloser.run`'s `poll()` and the wrapper's use by a pipeline.
3. **Per-command overhead.** ≈ 28 ms per `/bin/true` on xonsh (E1; the Oils study saw 17–36 ms). Loops over many commands in scripts will feel slow. Accepted for now; the `Backend` seam is where a faster runtime goes.
4. **Error messages from Python's parser** mention rewritten text. Sentinel names are stripped, but some messages may still read oddly for xoxo-specific input.
5. **Redirections on xonsh.** `2>&1`/`1>&2` ordering differs from bash (decision 28); a few bash-valid forms are errors (decision 46). Both are rare spellings.
6. **Python completion is shallow** in the MVP (no inference through calls). M8 adds jedi (§13.9).
7. **Completion cost grows with the candidate count.** Only command names with an empty or one-letter prefix come near F2 (§13.8); streaming items to ptk is the remedy if they exceed it.
8. **xonsh state read from threads.** The warm-up and completion threads read xonsh's commands cache and env (§13.7). The cache is serialized by xoxo; a future xonsh that calls it from the main thread during execution would need the same lock.
9. **jedi (M8).** Its latency varies by module (a first `pathlib` parse took 1.3 s) and it cannot be cancelled; the timeout marker and the warm-up bound what the user sees. Its safe mode still runs user code through live objects (§13.9), so no object of the session may reach it: a future change that hands jedi the namespace must pass the P2 traps first. In-process, it shares the GIL and the cycle collector with the prompt (a full collection on 3.12 stalls a keystroke up to 93 ms during the warm-up, and walks jedi's heap afterwards: decision 88, `gc.freeze()` in T9.0c), adds about 56 MB, and swaps `sys.path` while it looks a module up, a narrow race with user code running during the warm-up or a timed-out job. jedi's import function is wrapped (T9.0a): a jedi upgrade that renames it is caught by a compat row, not by a user.
10. **Highlighting on every keystroke (M8).** The first per-keystroke cost of the shell: F8 guards it; a scanner change that slows full scans shows there first. Its cost is per statement (decision 90): one very long statement (a pasted literal) is scanned and read once per keystroke, about 15 ms at 10 kB.
11. **Rewritten indentation (M9).** Python reads a nested line as several lines indented with tabs the user never typed (§8.1, §9.2); from T12.3 with spaces up to the columns the user sees, so a block indented with tabs under a nested header is Python's `TabError` (decision 95's limit). Positions are mapped by offset, and line numbers in Python's messages and warnings by T9.3; a future Python message that quotes the indentation or the columns of the rewritten text would read oddly (none known on 3.12–3.14). The collapse property (§15, `test_nested.py`) guards the equivalence with indented Python.


## 20. Future

- **Own runtime: a possibility, not a plan** (PO, 2026-11-17). Nothing is deferred to it: a feature xonsh's runtime cannot carry is either done on xonsh or left out. If it is ever needed, `Backend` would be implemented in pure Python (`os.posix_spawn`/`fork+exec`, process groups, terminal hand-off), with Oils' `core/process.py` as the reference design.
- **Highlighting**: designed in §12.1, built in M8. Later: marking a command name that does not exist (fish's red), from the completion index when it is warm (runtime state, so not part of the lexical classes).
- **tree-sitter grammar** for editors without LSP support, checked against the completion context table and the scanner test table as a conformance suite (completion study §3.3). Not before such an editor is asked for: editors get xoxo through the language server (§21, decision 123), which JetBrains IDEs (LSP4IJ), VS Code, Neovim and Helix all speak.
- **Language server, after M20** (§21, decision 124): hover, definition and references through jedi on a whole-file shadow (decision 96 (c): every P region rendered, every U statement a typed placeholder, a position map back; xonsh-language-server's `jedi.Script` over its preprocessed file is the model); document symbols from the parser's AST; signature help; semantic tokens `range` for large files (VS Code); pull diagnostics.
- **Completion**: jedi on shadow Python is §13.9 (M8). Later: fish/bash persistent coprocesses, carapace static-tree cache, narrowing cache, complete-while-typing (off; in-process kinds only if ever), keyword arguments and signatures from jedi in the meta column, jedi in a helper process (decision 88), the headers of earlier lines that enclose the cursor in jedi's shadow (decision 96 (c): `for p in ps:⏎    p.na⇥` needs the block structure of the buffer).
- **Language**: streaming through `Job` (decision 57), splitting capture and `$=NAME`, a word-list form in P, arrow lambdas, Coconut-like one-line nested blocks (M9), `.xo` import hook, none-aware and composition operators (spec §6.4).
- **Polish candidates** (after M9, or when the PO asks; M11 takes `source`, xonsh's builtins in `@ ⇥`, `@if` and the eight spaces; M13 takes atuin, §12.2): `source` of xoxo files (decision 56; T11.5); `type` (decision 87, for the PO); a login shell; `?(…)` at a statement start gets Python's plain "invalid syntax" (`?(` was a pre-decision-57 xoxo form, never xonsh's: no hint planned); xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` and `XonshCalledProcessError` among Python's (M9 review; xonsh links them into `builtins`). From the M10 review: `@if a:` (no space) is read as a xonsh decorator alias with the value-pipe hint; a keyword after `@` could get "`@ ` needs its space"; Enter on the still-empty first line of a block indents eight spaces, not four (`status.continuation_indent` adds a step while the header colon is the last token; T11.1); SIGINT at its default action until the session is created, not until `main` (§12 "Scripts": the last lost-^C window, in the imports of `_run`; done for scripts by T14.0a, while the REPL still restores the handler before `start_session` for its rc file, so a ^C during xonsh's load at the REPL's start can still be lost: the REPL then starts, which is harmless). Left after M11 (M14 takes hints for bash's compound syntax and `$((…))`, §11 "Bash forms"): xonsh's two-line exception when one of its own aliases fails (`source-xonsh` of a missing file: `Exception in {'cls': 'ProcProxy', …}`).

From the M11 review:

- A script that catches a failed `$(…)` (`except CommandError:`) and ends with a Python statement exits with that command's status. A script's status is `$?`, the last command's (decisions 30, 49), so `print` changes nothing.
- A sourced file whose command fails is reported twice: its own error, then`source FILE: exit status N`. That is the caller's failure rule. Under`if $ source f.xo:` the file's error still shows.
- The hint for a bash file names `source-xonsh FILE` for that same file (T11.5's wording). A venv made by uv has `activate.xsh` beside it; one made by`python -m venv` has none.

From the M12 review:

- The shadow (§13.9) finds a same-line clause again from the token text (`shadow._starts_clause`), since the analysis drops the scanner's zero-width statement markers; the scanner's rule (A§7.3) is the reference. Passing the statement starts to the shadow would remove the copy.
- After `if a: x()` ⏎ `else: y()` one ⏎ runs the input, as after any line that does not end with a colon (P9); a block whose last line is a clause line needs no blank line.

From the M13 review:

- Four rows of `../docs/differences_from_xonsh.toml` keep the old XONSH.md's `[open, notes]` in their`xoxo` text (the status and the tag already say it; "notes" names no file).
- `--pending` takes a section's decision numbers from "decision N" in its own text, so most `[agent]` sections show none; §17's "Spec § / tag" column is the way from a decision to its page, not the reverse.

From the M14 review:

- `$((x * 2))` cannot get the arithmetic hint: `*` is a glob before the command runs, so the not-found line sees `x` and file names. Only a compile-time reading of `$((` (a SPEC change: what runs would change) could say it.
- The bash-form hints translate the condition word for word (`if x == 1; then`gives `if $ x == 1: …`, `for i in range(3); do print(i)` gives `$ print(i)`): the bash meaning, which is what the line said.

From the M15 review:

- `$x{a,b}` reads `$x` and then the braces (`1a 1b`); bash expands the braces first (`$xa $xb`). In xoxo the scanner ends the name at `{` and `syntax.braces` sees`$x` as one opaque part; `docs/differences_from_bash.md` says so.
- Brace completion lists the paths of the alternative at the cursor only; after a closed group (`{a,b}/fo⇥`) it gives the marker. Listing the union stays later.
- T15.9's ERRORs in unrelated rows (five of ten runs, "under load") and the review's first 3.13 run (8 ERRORs, one per worker) were `real_home_is_left_alone` failing at teardown: a bare `pytest` run checks the real `~/.local/state/xoxo`, and the PO's own xoxo sessions (the installed tool, open meanwhile) wrote its history. Not a test defect. The review made `tools/test.py` find a uv interpreter through its link, so the 3.13 suite runs in the sandbox too (TASKS Conventions); the ten 3.14 runs in the sandbox were clean.
- Seed 2 printed one `HypothesisWarning` ("`register_random` was passed an object that could be garbage collected") from Hypothesis's own `deterministic_PRNG`, not from a test: not xoxo's. Seen once in six seeds.

From the M16 review:

- `for i in {1..3}` alone keeps Python's report ("Perhaps you forgot a comma?"): one word, no `*` or `?`, so T16.0c's rule does not take it. A brace word is bash's shape too; adding it would be one more test in `bash_forms._bash_rest`.
- `@.env["PATH"]` is the backend's typed value (xonsh's `EnvPath`), as `$PATH` in P is: the view adds nothing over `Backend.env` (§10.5's "typed values").
- `@.imp.⇥` lists every importable top-level module, as `import ⇥` does, test tools of the venv included.
- The `HypothesisWarning` of the M15 review came back three times in M16's seed runs (T16.0a, T16.1, the review: `test_lowering.py`'s property, always the same text from`hypothesis/internal/entropy.py`). The review filtered that one message in`pyproject.toml`, so "no warnings summary" again means none of xoxo's.
- Flaky rows traced by the review, planned: atuin's order (T17.0e, the race is in the row), `source` of a xonsh file in the REPL rows (T17.0f, 4 of 120 under load, cause not found; `xoxo FILE` 30 of 30), jedi compat (T17.0g, once, under double load).
- T17.0f, the cause: xonsh keeps one detyped copy of the environment (`Env._detyped`)for all threads, and every write drops it. The REPL's `xoxo-warm` thread read the whole environment (`SessionSources.child_env`, one `env_str` per variable, each one `detype()`) while the row's `source` set `$XOXO_FROM_XONSH`: a reader that took its snapshot before the write stores the copy after the drop, and `echo $X` then read "not set" from the stale copy (`Env.get` had the value). A user could hit it (a `source` or an alias that sets a variable while completion warms up, or any thread that reads the environment). Fixed in `xonsh_backend._detyped`: a thread that is not the main one detypes under an empty overlay, which makes xonsh neither read nor store the copy; `child_env` is one `env_strings()` call. Reproduced with 12 busy loops beside `-n auto` (1 to 3 rows of 40 in every run, 0 of 200 after). Its cost (the M17 review): such a thread no longer reads the cached copy either, so each `env_str` there detypes the whole environment (14 ms for 133 variables, against 1 µs), and the REPL completes in a thread: T18.0a (done) reads the copy from any thread when it is built and the thread has no overlay of its own (only the main thread stores it, every write drops it).

From the M17 review:

- The CI failure of T17.0h (run 44970989373, commit 9ff7de7) was the atuin row that T17.0e fixed; the commits since are local, so CI checks them at the next push.
- Decision 97 as built: Alt+Enter in the ^R search runs the match; under modifyOtherKeys level 1 a sequence prompt_toolkit does not know (`\x1b[27;6;65~`, xterm's Ctrl+Shift+A) is read as Escape then text, as in xonsh. By hand (agent-tui, raw sequences): both Shift+Enter forms, Alt+Enter on `if 1:` (Python's error), Alt+Enter in ^R.
- T17.2's implementer saw `mypy tests/e2e/test_repl.py` fail: the tests are not type-checked (Conventions: `mypy src`), and its 12 errors predate T17.2.

From the M18 review:

- T18.1's deviations, accepted: atuin's script compares a str `$ATUIN_SHLVL` with xonsh's int `$SHLVL`, so an inherited `$ATUIN_SESSION` is never kept (in xonsh too: atuin's bug, nothing to do in xoxo); an input after a blank is fired and atuin skips it (T18.1 Done 2); a handler's exception is xonsh's two-line warning; `test_atuin.py` ignores `ResourceWarning` (the script's `Popen`s are not waited for; `subprocess` reaps them at the next `Popen`, as in xonsh); the ^R rows sleep 0.6 s per step (about 16 s for the file, spread over the workers). The startup cost of the rc lines is not T18.1's +10–18 ms: the review measured, median of 11 `xoxo -c` with the real atuin binary on `$PATH` (temp HOME/XDG, load average 2–4), 343–373 ms without the lines and 431–458 ms with them, about +88 ms; split: `atuin init xonsh` 23 ms, `atuin uuid` 22 ms, a first `execx` 4 ms, the rest the script's compile and its `Popen`. It is atuin's own processes, as in xonsh, and no budget covers startup (F5 is the first Tab), so it is recorded, not fixed; `docs/interactive.md` says about 90 ms. Under a temp HOME, mise's `atuin` shim fails (its config is not found), so a measurement must put the real binary on `$PATH`.
- By hand (agent-tui, temp home, real atuin 18.24.8, the rc lines of `docs/interactive.md`): `echo one`, `false` and a leading-blank `  echo secret` ran; atuin's database had the first two with statuses 0 and 1 and not the third; ^R showed atuin's search, `one` ⏎ ran `echo one`, `false` Tab left `false` in the buffer; Up walked xoxo's history. The real-atuin pty row runs in the sandbox (not skipped).
- `docs/interactive.md`, the "events" row and decision 120 said "no other event"; xonsh's runtime fires `on_chdir`, `on_envvar_new`, `on_envvar_change`, `on_pre_spec_run` and `on_post_spec_run` under xoxo, in scripts too (a handler on each, `xoxo FILE`). The review corrected the four texts.

From the review of T19.0a–d (M19 stays open: the PO added T19.1 during the review, commit e1255d2):

- Accepted: T19.0a (the inference row runs its child with a 30 s deadline through `python -c`; it was the only `python:` marker row of `test_complete.py`); T19.0b (the Tab row reads the buffer with a second handler key, ^X, since ^C leaves no hook: a deviation, accepted; the proof is `pressed == ["event"]`, as prompt_toolkit calls only the last binding that matches a key, while the buffer check is extra: xoxo's Tab completes in a thread, and `ab` is a command on some machines); T19.0c (the `-c` text, which the row matches in the REPL too); T19.0d (config.md had 4 blocks, not the review's 3; the review compared every 4-space block of 243204e^ in all 35 files of that commit with HEAD: only T18.1's removed atuin block and list-item prose differ).
- Runs: the implementers' ten `tools/test.py -n auto` runs (five pairs at once; their logs: 5861 or 5863 passed, no warnings summary) and the review's six on 3.14 (5863 passed each, no warnings summary), `-m perf` 42/42, seeds 1–6 (4450 each), the 3.13 suite twice.
- The first 3.13 run failed in `tests/completion/test_braces.py::test_a_closed_group_is_closed_as_bracex_expands_it`, the same failure in each of three reruns. Hypothesis had drawn `{1..1}/x` and replayed it from its database. Not a 3.13 bug: on 3.14 too, `braces.alternative` says Closed for `{1..1}/x`, `{a..a}/x` and `{1..1..1}/x`. That is right, since bracex (and bash) expand a one-element sequence to one other word (`1/x`). The property's oracle was wrong: it took "expands to more than one word" for "is an expansion". The review fixed the oracle to `bracex.expand(word) != [word]` (an expansion is any change bracex makes). With that oracle, the 9331 words up to five characters of the property's alphabet give no mismatch, and both suites pass. §13.10 is unchanged: T16.0a's "a `..` makes a closed group an expansion only in a sequence" already covers a one-element sequence.

- By hand (`xoxo -c`, scripts, agent-tui with a temp home and an rc file whose `on_ptk_create` handler binds ^X): the handler's key works at the prompt; `^Z`, `jobs`, `fg`, ^C and `$?` as in scenario 9; value pipes, `![…]`, one-line `def`. A command in a block that is not valid Python gets Python's bare "invalid syntax" with no hint (`for i in range(2): echo hi`), while `ls -la` there gets the effect rule's hint: T20.0a.

From the M19 review (closing, after T19.1):

- T19.1 (commit 3fac574) accepted: `xoxo.shell` is split into `xoxo.interpreter` and `xoxo.repl`; lazy imports hold (`xoxo.completion` and jedi are not loaded by importing `cli` or `repl.loop`); the layer rows match T19.1 Done 2; a script traceback is still trimmed. The review fixed the stale names itself: `tests/interpreter/test_execute.py` (an assertion on `shell/execute.py` that could no longer fail), `config.py`, `interpreter/shopt.py`, `tests/e2e/README.md`, and "the shell layer" in §12.2. Decision 122 is the pre-commit hook (it runs the locked ruff and mypy through `uv run --frozen`); T20.1 therefore records the language server as decision 123.
- Runs: 10 runs of `tools/test.py -n auto` on 3.14 in a row (5867 passed, 1 skipped, 3 xfailed each, no warnings summary), the 3.13 suite (5859 passed, 9 skipped), seeds 1–6 (4450 passed each), `-m perf` 42/42.
- By hand (temp home, `xoxo -c`, a script traceback, a syntax error, `--complete`, `--dump python`, `shopt`, stdin, agent-tui): as before the split. No task added.
- The first closing review stopped during its second run, because the harness needed its output while its chained runs were going; the runs were then done from the orchestrator's session with `run_in_background`.


From the M20 review:

- Accepted: T20.0a (the hint for a command in a block; the review fixed one false negative itself: a `#` comment holding a `(` on an earlier line counted as an open bracket, so `x = 1  # (a note` then `for i in range(2): echo hi` got no hint; a row in `test_bash_forms.py`); T20.1 (§21, decisions 123–132); T20.2–T20.6 as §21 says. Deviations, accepted: the e2e rows for `$(ls).spl` and `json.du` use `@ ` (mode U reads them as command words); every e2e server gets its own `XDG_CACHE_HOME` (the cause is a defect, T21.0a); `pyproject.toml` ignores pygls 2.1's `asyncio.iscoroutinefunction` `DeprecationWarning` in the tests (outside them Python's default filters hide it); T20.6 named the page `docs/editors.md`, which the PO then split into `docs/xoxo-lsp.md` and `docs/editors/` (commit 63e086d).
- The PO's changes after T20.6, recorded: pygls is a normal dependency and the `lsp` extra, its missing-extra message and its row are gone (ad0fce1; decisions 123 and 131 updated); `-` is a trigger character (`ls --` lists at once); `docs/xoxo-lsp.md` and five pages in `docs/editors/`. The review fixed what still said otherwise: the `editor support` row of `docs/differences_from_xonsh.toml` ("extra `lsp`, its own distribution", `docs/editors.md`) and two link texts.
- The suite failed on 3.14 at the start of the review: commit 4a37ac5 edited the generated `differences_from_xonsh.md` and `.html` by hand (", not urgent (notes)" in the `aliases` row) but not the toml. The review put the same words into the toml, so the generated pages are the PO's text. The PO committed both docs fixes as 3bd858d during the review.
- By hand (a pygls client script against `python -m xoxo.lsp`, temp home): tokens of a 12-line file (shebang as a comment, `$ ` as keyword, `$(` as macro, `$HOME` inside a double-quoted string as property), the scanner's `>` diagnostic at once and the compile error after the delay, the `$ ` hint on `for i in range(2): echo hi`, `'(' was never closed`, environment names after `$`. Found: the compile error is dropped by the at-once publication of every change (T21.0b); a truncated jedi pickle breaks Python completion for good, in the REPL too (reproduced by truncating one file of `$XDG_CACHE_HOME/xoxo/jedi`: `completion failed: UnpicklingError: pickle data was truncated` on every request; T21.0a); `compiler.check` raises `RecursionError` for 200 nested `(` in mode U (T21.0c for the server). The REPL through agent-tui: the hint, `$ echo` in a one-line `for`, a pipe.
- Known, not planned: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U (Python says "too many nested parentheses"; at `x = (((…` in P xoxo says so too). A `SyntaxWarning` of `compile()` (`'\d'` in a P string) goes to the server's stderr at each check; as a Warning diagnostic later (`warnings.catch_warnings` is process-wide, and the check runs beside completion's threads).
- Runs: `tools/test.py -n auto` on 3.14 (5991 passed and 3 failed, the docs rows below; after the review's changes 5995 passed, 1 skipped, 3 xfailed, no warnings summary), `-m perf` 45/45 (L1 median 12.0 ms, p95 14.8; L1b 27.5 / 36.4; L2 12.9 / 14.3), the 3.13 suite (5986 passed, 9 skipped, 3 xfailed, no warnings summary), `tests/lsp`, `tests/e2e/test_lsp.py` and `test_check.py` twelve times in a row beside the 3.13 suite (87 passed each), seeds 1–6 (4472 passed each, but seed 3 failed one row once: the review's loop printed only the summary line, so the row is unknown; seed 3 then passed seven times, six of them beside a full suite; the next run that fails keeps the log). T20.6 saw `test_scan_time_grows_linearly` fail once in `-m perf`, a ratio of medians (2 kB against 10 kB, bound 7×); the review ran it 15 times alone: 15 passed (0.6–1.0 s each). Not a task.

From the M21 review:

- Accepted: T21.1–T21.7 as §7.5, §10.2 and §10.8 say. Deviations, accepted: the row `{1} @( \\\n![-o  it ) not ` is gone (its `)` went through `![` to `@(`, which T21.1 makes the error; "unexpected `not`" in a diagnostic has no row left); `[a/b]` is no glob, so with `failglob` it is passed as typed (bash 5 does the same: `shopt -s failglob; echo [a/b]` prints `[a/b]`); the compat file compares the scanner's class spans with `wcmatch.glob.translate` instead of running the stdlib rows through both globbers (they pass unchanged); the `globfollow` item sits in "bash quietly does something" of `differences_from_bash.md`; xonsh's default aliases (`ls`, `grep`, `xpip`, …) are resolved by xoxo and listed by `alias`; a list alias in `start` with wrong `joins` is left to `_Plan`'s error; `Result.cmd` shows the expanded command (bash's reading); `command -v` quotes a `'` as bash does; a text alias reached from xonsh's own code gets the "cannot be run from xonsh code yet" runner; T21.4's pitfall row: `aliases["f"] = "false && true"` then `f; echo after` stops the script, as `{ false && true }; echo after` already does in xoxo (§9.5; bash goes on, a difference of groups that predates M21); T21.6's thread report is `report`'s traceback without a `xoxo: ValueError` line (as any other exception of a script), but with xonsh's frames (T22.0c). T21.7 committed after the PO's commit 8d3dcb6 with decision 141. The review merged the two copies of bash's single quoting (`command_builtin._quoted`, `interpreter.aliases._quote`) into `runtime.aliases.quoted`.
- By hand (temp home; `xoxo -c`, scripts, the REPL through agent-tui with `echo $HOME` first): `source-xoxo` of a file of three aliases, `ll | wc -l`, `up | cat` (the error, `$?` 2), a function alias running `vim -u NONE` (opened, `:q` back to the prompt), `echo [[:upper:]]*`, `shopt -s dotglob`, ^C in `alias s='sleep 30 && echo no'` (`$?` 130), ^Z in it (`Stopped`, `jobs` lists `sleep 30`), the default aliases of Ubuntu's `/etc/skel/.bashrc` (`alert` included) through `source-xoxo`, `source-bash` of aliases xoxo refuses (they become xonsh's foreign aliases), every row of T21.2's glob table against bash 5. Found: T22.0a (reproduced three ways), T22.0b, T22.0c, T22.0d, T22.0e.
- Known, not planned: an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file with status 1, so the rest of the file is not run (decision 136 and §9.5; bash never fails an `alias`). `kill %1` is the program `kill` (no job specs). The `alias` listing holds `xpip` and `xpython` with this venv's paths (xonsh's defaults). `alias_kind` in the compiler's facade is used by the tests only.
- Runs: `tools/test.py -n auto` on 3.14 (6396 passed, 1 skipped, 3 xfailed, no warnings summary; again after the review's change: same counts), `-m perf` 45/45, the 3.13 suite (6388 passed, 9 skipped, 3 xfailed, no warnings summary; again after the change), seeds 1–6 (4652 passed each). No flaky row seen.

From the M22 review:

- Accepted: T22.0a–e (checked again by hand: `myls` runs once alone and in `ls / | cat`, `alias cd='cd /tmp && pwd'` prints `/tmp`, `which ll`, `aliases | {…}` gives a `TextAlias`, `f &` prints `p`, `s`, `r`, a function alias's traceback holds the script's frames only); T21.10 and T21.11 as §10.4, §10.6 and decisions 143, 144 say. Deviations, accepted: T21.10's item 3 needed no code (the subshell restore already puts back the saved `$PWD`); T21.11 changed six existing rows to the new rule (`r = ![false]` then `$?`, a caught `CalledProcessError` ending a script, `if $ test -d /nope` in a script: now 0) and leaves `reset` off in the lowering's unit rows, so their lowered strings are unchanged. Not accepted: T21.11's docs say `x = $(false)` gives 0, but `$(…)` raises, so the statement fails and `$?` is 1 (T23.0a); `$PWD` is stale in a script after a bare `os.chdir` until a `cd`, and no row checks the prompt's sync (T23.0b).
- The PO's commit efcc7fe, applied by the review: decisions 139 and 141 confirmed (§17; T21.8 not built); `docs/language.md` has a "Globs" section (patterns, no match, the options, no extended globs, bash, zsh and xonsh compared, each claim checked against bash 5, zsh and the pinned xonsh); the three lines the PO removed from `docs/differences_from_bash.md` (`[^a]` "not known yet") were stale since T21.2, and nothing else cited them. A bare `os.chdir` through a symlink gives the resolved path (`$PWD` cannot know the link), as decision 143 says.
- By hand (temp home; `xoxo -c`, the REPL through agent-tui with `echo $HOME` first): `os.chdir("real")` then `echo $PWD` at the next prompt, `cd /` and `cd -`, a `mkcd` function alias then `dirs`, `pushd /`, `popd`, `( cd / )` keeping `$PWD`; `false`, `x = 1`, `echo $?` (0); `x = $(false)`, `echo $?` (1); `r = ![false]`, `echo $?` (0); `![false]; x = 1` (0); a comment line keeps `$?`. Globs compared with bash, zsh and xonsh on the same tree.
- Runs: `tools/test.py -n auto` on 3.14 (6435 passed, 1 skipped, 3 xfailed, no warnings summary), the 3.13 suite (6427 passed, 9 skipped, 3 xfailed, no warnings summary), seeds 1–6 (4652 passed each), `-m perf` 45/45. `test_complete.py` 25 times with `-n 8` beside the 3.13 suite and the seeds: no failure (T23.0c).

## 21. Language server (`xoxo.lsp`, M20; designed by T20.1; built by T20.2-T20.6; the user's page is `../docs/xoxo-lsp.md`)

The PO's decision of 2026-11-22 (123): editors get xoxo through one language server, `xoxo-lsp`, and nothing else for now (no editor plugin, no TextMate grammar, no tree-sitter grammar: §20). It reuses the scanner, the compiler and the completion engine, so the editor's colours and errors are the REPL's and `xoxo FILE`'s, with no second grammar. JetBrains IDEs run it through LSP4IJ's user-defined server, with no plugin; VS Code (through an extension of the user's choice), Neovim and Helix run the same server. It never builds a session, never reads the rc file and never runs user code: completion's P2 holds for the whole server. The reasons and the options: `notes/2026-11-22_language-server-design.md`.

- **Package and install** (decisions 123, 131). `src/xoxo/lsp/` (§5.1, §5.3), the dependency `pygls>=2.1,<3` and the console script `xoxo-lsp = "xoxo.lsp.__main__:run"` (§16); users get it with xoxo. stdio only (every client of §21 starts the process); `--stdio` is accepted, since clients add it; `--version`. Logging: `logging` at WARNING on stderr (Neovim shows a server's stderr as errors; LSP4IJ in its Log tab); nothing else may write to stdout, which carries the protocol. pygls and lsprotocol are imported only by `xoxo.lsp`, so the shell's start (F5) does not change.
- **Layers** (§5.2). `xoxo.lsp` imports `syntax`, `compiler`, `completion`, `runtime.types`, `runtime.at_session`, `config`, pygls and lsprotocol; never `interpreter`, `repl`, the rest of `runtime`, xonsh or prompt_toolkit; nothing imports it. `tests/test_layers.py` checks the imports; a subprocess row checks what is loaded (`runtime/__init__.py` loads `runtime`'s stdlib modules with `runtime.types`; they import no xonsh).
- **Features** (decision 124). `initialize` answers: `positionEncoding` (below), `textDocumentSync` incremental with open and close (and save, for the compile check), `semanticTokensProvider` (the legend, `full: true`, no `delta`, `range: false`), `completionProvider` (trigger characters `.`, `/`, `$`, `-` (PO, 2026-11-22: `ls --` lists at once); no resolve). Diagnostics are pushed (`textDocument/publishDiagnostics`). Not in M20: hover, definition, references, document symbols, signature help, semantic tokens `range` and `delta` (LSP4IJ asks only `full`), pull diagnostics, formatting, code actions (§20).
- **Documents.** The client decides which documents a server gets (decision 129: `*.xo` in LSP4IJ's mapping, language id `xoxo`); the server reads every document it is sent as a xoxo file, whatever its language id or name, as `xoxo FILE` does: default mode U, `@@` on the first statement line (S§2 `OPEN-F`). `Document` keeps the URI, the name (the URI's path for `file:`, else the URI), the latest text (pygls applies the incremental edits) and its version. Its scan goes through its own `ScanCache`, once per version, shared by the tokens and the diagnostics; the completion `Engine` gets a second cache, since `analyze` scans `text[:cursor]` and would replace the full scan's snapshot (the REPL shares one cache because there both scans end near the cursor). A `\r` is a character of its line, as in `xoxo FILE`.
- **Positions** (decision 128). Inside, offsets (Python string indices: `SourceFile`'s); `lsp.positions` (stdlib) converts offset ↔ LSP `Position` from `SourceFile`'s lines, split at `\n` only (`SourceFile` lines are 1-based, LSP's 0-based), in the negotiated encoding: pygls picks the client's first of utf-8, utf-16, utf-32, and utf-16 when it offers none (LSP4IJ offers only utf-16; Neovim and Helix offer utf-8). Semantic token lengths are in the same units. A position past its line's end clamps to it. pygls's `offset_at_position` is not used: its lines come from `str.splitlines`, which also breaks at `\x0c`, `\x1c`–`\x1e`, `\x85`, ` `, ` `, so a form feed would shift every later line against xoxo's.
- **Semantic tokens** (decision 125). `textDocument/semanticTokens/full`: `syntax.highlight.spans(text, scan)` of the whole document, each span through `lsp.tokens.CLASSES`, split at line ends (no `multilineTokenSupport` needed), delta-encoded. A class with no type gives no token: the editor's default text, as the REPL's default style leaves it plain. Errors give none: they are diagnostics. A test runs `spans` over `tests.programs.mixed_text` and checks that each class it gives is in `CLASSES` or `UNMAPPED`. The legend's types are `function`, `keyword`, `string`, `regexp`, `number`, `property`, `operator`, `macro`, `comment`; its one modifier `defaultLibrary`. LSP4IJ's default colours are in brackets:
  - `u.command`: `function` (FUNCTION_CALL). `p.builtin` (so also `True`, `False`, `None`): `function` + `defaultLibrary` (STATIC_METHOD).
  - `p.keyword`, `sigil`: `keyword` (KEYWORD). `form`: `macro` (KEYWORD), so `$(`, `@(`, `![` stand apart from the operators, as in the REPL.
  - `u.string`, `p.string`: `string` (STRING). `u.escape`: `regexp` (VALID_STRING_ESCAPE: no standard type means "escape").
  - `p.number`: `number` (NUMBER). `comment`: `comment` (LINE_COMMENT).
  - `u.variable`, `p.variable`, `u.assign`: `property` (INSTANCE_FIELD). Not `variable`: LSP4IJ maps a bare `variable` to REASSIGNED_LOCAL_VARIABLE, which IntelliJ underlines.
  - `u.operator`, `p.operator`, `u.redirect`, `pipe`: `operator` (OPERATION_SIGN).
  - `u.word`, `p.name`, `error`: no token (`UNMAPPED`).
- **Diagnostics** (decision 126). On `didOpen` and on every `didChange`, the scanner's diagnostics of the new text are published at once. The compile check, `compiler.check(src)` (§5.3: `parse`, `lower_module(interactive=False)`, `compile()`, never `exec`, with `explain`'s hints, registering nothing in `linecache` or the registry), runs in pygls's thread pool at once after `didOpen` and `didSave` and 0.25 s after the last `didChange` (one timer per document, reset by each change); its error joins the scanner's unless one of them has the same span and message (the parser raises the scanner's first), and the list is published only if the document's version has not moved meanwhile. The parser stops at its first error, so a file shows every scanner error and at most one compile error, the first, as `xoxo FILE` prints it. An unclosed quote at the end is the parser's (a frame left open), so it shows after the delay. An LSP diagnostic: the span's range (an empty span stays empty), severity Error, source `xoxo`, the message with `hint: …` as its second line. `didClose` publishes an empty list and cancels the timer. T21.0b: the at-once list of a `didChange` also holds the last compile error (`Document.compiled`, set when the check publishes) while that error ends before the first offset where the new text differs from the previous one (`lsp.diagnostics.kept`; its offsets have not moved), so a squiggle does not blink off for 0.25 s at each keystroke elsewhere in the file. T21.0c: a check that raises (the parser's `RecursionError` at about 200 nested `(` in mode U) is logged once on stderr and counts as no compile error, instead of ending its task with an exception nobody retrieves.
- **Completion.** `textDocument/completion` runs in pygls's thread pool (`@server.thread()`; jedi may wait `config.completion_timeout`), one request at a time (a lock, as ptk runs one at a time, §13.7): `Engine(EditorSources, cache).complete(text, offset)`. `lsp.items` makes each `Completion` a `CompletionItem`: `label` its display, `textEdit` its text over `start`–`end` (an item whose range crosses a line or does not contain the cursor is dropped: LSP requires both), `filterText` its text, `sortText` its rank as five digits (the client keeps xoxo's order), `detail` its meta, no `kind`; `isIncomplete` false. A request whose document changed while it waited for the lock answers an empty list with `isIncomplete` true, so the client asks again. Markers are not items: each goes to `window/logMessage` (type Log), which LSP4IJ's console shows. After `initialized`, `Engine.warm_up()` runs in one daemon thread, `xoxo-lsp-warm` (the `$PATH` index, carapace's list, the module list, jedi's shapes; §13.7, §13.9).
- **`EditorSources`** (decision 127; `lsp.sources`, a `completion.sources.Sources` with no session behind it):
  - `commands()`: the executables of the server's `$PATH` (`os.scandir` of each directory, files with `X_OK`; the index is rebuilt when `$PATH` or a directory's mtime changes) as `executable`, and `SESSION_COMMANDS` as `alias`: the 33 aliases of a session without an rc file (xoxo's builtins and xonsh's default aliases), a constant pinned by a test against a real session. The rc file's aliases are unknown.
  - `env_names`, `env_str`, `child_env`: the server's `os.environ`, which is the IDE's (LSP4IJ: `EnvironmentUtil.getEnvironmentMap()`, plus the server's environment field). `env_doc`: None. `env_is_sequence`: xonsh 0.25's `EnvPath` patterns, `\w*PATH$` and `\w*DIRS$` except `JUPYTER_PLATFORM_DIRS`.
  - `namespace()`: empty; `runtime_builtins()`: empty. Python names are `builtins` and the keywords; an attribute of a name the file defines gives "`x` is not defined"; `$(…).`, `@.`, `import ⇥` (the server's own `sys.path`, the tool's venv, as at the prompt) work as in the REPL.
  - `cwd()`: the workspace folder that holds the document, else the document's directory, else the server's own.
  - Users, carapace (the child environment above, its timeout and markers) and jedi (§13.9's design B; free names are undeclared) as in the REPL.
  - `initializationOptions` `{"carapace": bool, "jedi": bool}` set `config.carapace` and `config.jedi`; other keys are ignored. `workspace/didChangeConfiguration` sets them from the `xoxo` key of its settings (`{"xoxo": {"jedi": false}}`), which override `initializationOptions`; the settings are the whole configuration, so a key left out goes back to its value at `initialize`, and the next completion reads them. No rc file is read.
- **Threads and latency** (decision 130). pygls's asyncio loop, on the main thread, handles messages in order and does the sync, the scan, the scanner's diagnostics and the semantic tokens; the compile check and completion run in pygls's thread pool, jedi in its own worker (§13.9). A 10 kB compile (72 ms at T20.1) shares the GIL with the loop in 5 ms slices: accepted. Budgets L1, L1b and L2 (§13.8) are measured on the handler functions in process; F3 and F4 apply unchanged; neither the compile check (off the loop, debounced) nor the start (0.43 s to answer `initialize` in T20.1's probe; pygls and lsprotocol import in 0.35 s on 3.14) has one. Costs grow with the document (50 kB: tokens about 65 ms); `range` requests would bound them (§20).
- **Tests** (decision 131). `lsp.positions` and `lsp.tokens` by tables and a Hypothesis round trip; `lsp.diagnostics`, `lsp.sources`, `lsp.items` by tables (`tests/lsp/`); the server over stdio in `tests/e2e/test_lsp.py`, with pygls's `LanguageClient` under `asyncio.run` (no pytest-asyncio, no pytest-lsp); the loaded-modules row above; L1, L1b, L2 in `tests/lsp/test_lsp_perf.py`.
- **From xonsh-language-server** (`../../xonsh-tooling/xonsh-language-server`, MIT). Read, not copied: the stdio entry and its `--stdio` flag, logging at WARNING, the legend in the capabilities, the delta encoding (written anew from LSP 3.17). Not taken: its tree-sitter parser, preprocessing and diagnostics (xoxo has the scanner, `compiler` and `posmap`), its jedi backend (the model for hover later, §20), its proxy to pyright or ty, its builtin tables. A task that copies code names the file and the MIT licence in the module's docstring.
- **User documentation** (decision 132): `../docs/xoxo-lsp.md` (T20.6).

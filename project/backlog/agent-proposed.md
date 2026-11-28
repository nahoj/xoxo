# Backlog: proposed by agents

Ideas, bugs and polish found by agents, not yet planned (the former "Later" of `project/TASKS.md`). The PO may pick items for a run; an agent may add one, with enough to start from (what, where, why). When an item becomes a task in `project/TASKS.md`, the agent who wrote the task deletes it here (git keeps it).

- **Highlighting**: mark a command name that does not exist (fish's red), from the completion index when it is warm (runtime state, so not one of the lexical classes).
- **Language server**: hover, definition and references through jedi on a whole-file shadow (decision 96 (c): every P region rendered, every U statement a typed placeholder, a position map back; xonsh-language-server's `jedi.Script` over its preprocessed file is the model); document symbols from the parser's AST; signature help; semantic tokens `range` for large files (VS Code); pull diagnostics; a `SyntaxWarning` of `compile()` as a Warning diagnostic (`warnings.catch_warnings` is process-wide and the check runs beside completion's threads).
- **Completion**: fish and bash persistent coprocesses; a static-tree cache for carapace; a narrowing cache; complete-while-typing (off; in-process kinds only if ever); keyword arguments and signatures from jedi in the meta column; jedi in a helper process (decision 88); the headers of earlier lines that enclose the cursor in jedi's shadow (decision 96 (c): `for p in ps:⏎    p.na⇥` needs the block structure of the buffer); the union of paths after a closed brace group (`{a,b}/fo⇥` gives a marker today); expanding a command alias for carapace.
- **Language**: streaming through `Job` (decision 57), splitting capture and `$=NAME`, a word-list form in P, arrow lambdas (decision 39), a `.xo` import hook, none-aware and composition operators.
- **Upstream**: propose to xonsh the fix of T25.2 (option (a): `Env` keeps the names of its pattern variables up to date where `_vars` and `_d` change, and scans only those), then remove `runtime/xonsh_env.py` and its compat rows when it is released (decision 151).
- **p-strings**: completion of `p"$HOME/` does not expand `$NAME` (a wish; `~` is handled).
- **Terminal hand-off in a capture of stderr** (bug, found 2026-11-25): xonsh gives the terminal to a child with `tcsetpgrp(FD_STDERR, …)` (`xonsh.procs.jobs.give_terminal_to`); in `$(… |-e)` or `![… |-e]` fd 2 is the capture's file (`runtime.streams.destination`), the call fails with ENOTTY, which xonsh ignores, and the child is not in the foreground: `$(bash -ic 'echo hi' |-e)` ends with status 148 (bash stops itself), as does a `source-bash` function or `;` alias in such a capture (decision 145); bash runs `$(bash -ic … 2>&1)` fine. A fix gives the terminal through a descriptor that stays on the tty (the terminal fd saved before the swap, or `/dev/tty`).
- **Known, not planned**: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U; an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file, so the rest of the file is not run (decision 136); `kill %1` is the program `kill` (no job specs); the `alias` listing holds `xpip` and `xpython` with this venv's paths (xonsh's defaults); a script that catches a failed `$(…)` and ends with a Python statement exits with that command's status (a script's status is `$?`, decisions 30 and 49); a sourced file whose command fails is reported twice (its own error, then `source FILE: exit status N`); a block indented with tabs under a nested header is Python's `TabError`.
- **The shadow's copy of the clause rule**: `completion.shadow._starts_clause` finds a same-line clause again from the token text, because the analysis drops the scanner's zero-width statement markers; passing the statement starts to the shadow would remove the copy.
- **Inconnues sur macOS** : les 6 tests de wait_for_child vérifient le nettoyage du temp dir et le HUP/TERM/^C des enfants. Le pty du REPL et le nom de processus (test_process_name, shebang) vérifient des comportements propres à Linux. Une fois les helpers portés, ils peuvent révéler de vrais écarts sur macOS, et le seul moyen de le savoir est un second run CI. https://github.com/nahoj/xoxo/actions/runs/46183530640/job/141098231038

## Polish candidates

- a hint for `@if a:` without the space (read as a xonsh decorator alias with the value-pipe hint)
- Enter on the still-empty first line of a block indents eight spaces, not four (`status.continuation_indent`)
- a ^C during xonsh's load at the REPL's start can still be lost (harmless)
- xonsh's two-line exception when one of its own aliases fails (`source-xonsh` of a missing file)
- xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` among Python's
- `$x{a,b}` reads `$x` then the braces (bash expands the braces first; `docs/differences_from_bash.md` says so)
- `for i in {1..3}` alone keeps Python's report
- `$((x * 2))` cannot get the arithmetic hint (`*` is a glob before the command runs)
- a bash-form hint translates the condition word for word
- a form glued to a keyword after it is Python's "invalid syntax" (`print($(echo a)if 1 else 2)`, `g"*.md"or []`: `compiler/prewrite.py` emits the placeholder name with no blank after it, so it joins the keyword; found in the M26 review, older than g-strings)

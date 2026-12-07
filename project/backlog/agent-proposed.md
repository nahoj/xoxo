# Backlog: proposed by agents

Ideas, bugs and polish found by agents, not yet planned (the former "Later" of `project/TASKS.md`). The PO may pick items for a run; an agent may add one, with enough to start from (what, where, why). When an item becomes a task in `project/TASKS.md`, the agent who wrote the task deletes it here (git keeps it).

- **Completion**: fish and bash persistent coprocesses; a static-tree cache for carapace; a narrowing cache; complete-while-typing (off; in-process kinds only if ever); keyword arguments and signatures from jedi in the meta column; jedi in a helper process (decision 88); the headers of earlier lines that enclose the cursor in jedi's shadow (decision 96 (c): `for p in ps:⏎    p.na⇥` needs the block structure of the buffer); the union of paths after a closed brace group (`{a,b}/fo⇥` gives a marker today).
- **Language server** (after T30): completion through the file shadow (decision 167; `x.⇥` on a name the file defines says "`x` is not defined" in the editor); value pipes typed in the shadow (`x |> f` as `f(x)`, as the completion shadow's stages); hover on the U side (a command's alias or path, a `$NAME`'s value in the editor's environment); workspace symbols.
- **Language**: streaming through `Job` (decision 57), splitting capture and `$=NAME`, a word-list form in P, arrow lambdas (decision 39), a `.xo` import hook, none-aware and composition operators.
- **Upstream**: propose to xonsh the fix of T25.2 (option (a): `Env` keeps the names of its pattern variables up to date where `_vars` and `_d` change, and scans only those), then remove `runtime/xonsh_env.py` and its compat rows when it is released (decision 151). xonsh's `cd` takes `-P` but not `-L`, bash's default (`cd -L /tmp`: no such directory): propose that it accept `-L` (decision 193).
- **p-strings**: completion of `p"$HOME/` does not expand `$NAME` (a wish; `~` is handled).
- **Known, not planned**: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U; an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file, so the rest of the file is not run (decision 136); `kill %1` is the program `kill` (no job specs); the `alias` listing holds `xpip` and `xpython` with this venv's paths (xonsh's defaults); a script that catches a failed `$(…)` and ends with a Python statement exits with that command's status (a script's status is `$?`, decisions 30 and 49); a sourced file whose command fails is reported twice (its own error, then `source FILE: exit status N`); a block indented with tabs under a nested header is Python's `TabError`.
- **`trace` (and `set -x`) outside a file**: xonsh's tracer follows files by absolute path, so at the prompt `trace on` traces only the rest of its own input (each input is its own `<xoxo-N>`), and under `xoxo -c` it prints `<string>:N:` lines without their text (`normabspath("<string>")` misses `linecache`) and traces other `<string>` code too. Found while planning T29.1 (2026-11-29). A fix: xoxo's own line tracer over `compiler.source_of`, on for later inputs until `set +x`.
- **The shadow's copy of the clause rule**: `completion.shadow._starts_clause` finds a same-line clause again from the token text, because the analysis drops the scanner's zero-width statement markers; passing the statement starts to the shadow would remove the copy.
- **Inconnues sur macOS** : les 6 tests de wait_for_child vérifient le nettoyage du temp dir et le HUP/TERM/^C des enfants. Le pty du REPL et le nom de processus (test_process_name, shebang) vérifient des comportements propres à Linux. Une fois les helpers portés, ils peuvent révéler de vrais écarts sur macOS, et le seul moyen de le savoir est un second run CI. https://github.com/nahoj/xoxo/actions/runs/46183530640/job/141098231038
- **Function aliases in a thread**: a destination per thread (decision 176 (a)), so that a capture or a redirected group works inside a function alias that is a stage of a pipeline: xoxo's swaps through xonsh's per-thread `STDOUT_DISPATCHER`/`STDERR_DISPATCHER`, explicit descriptors for the commands it starts. Found while planning T31.5 (2026-12-02).

## Polish candidates





- **From T33's plan**: completion of a pending escape (`ls my\⇥` → `my\ dir`, decision 182 (b)); an ancestor path that jumps by name (`cd \pe⇥` → `\soft\perso`, decision 181 (c)); `help NAME | cmd` (an unthreadable builtin in a pipeline is an error, as `source`).

### PO: Don't do for now

- `$((x * 2))` cannot get the arithmetic hint (`*` is a glob before the command runs)
- xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` among Python's

# Backlog: proposed by agents

Ideas, bugs and polish found by agents, not yet planned (the former "Later" of `project/TASKS.md`). The PO may pick items for a run; an agent may add one, with enough to start from (what, where, why). When an item becomes a task in `project/TASKS.md`, the agent who wrote the task deletes it here (git keeps it).

- **Completion**: fish and bash persistent coprocesses; a static-tree cache for carapace; a narrowing cache; complete-while-typing (off; in-process kinds only if ever); keyword arguments and signatures from jedi in the meta column; jedi in a helper process (decision 88); the headers of earlier lines that enclose the cursor in jedi's shadow (`for p in ps:⏎    p.na⇥` needs the block structure of the buffer); the union of paths after a closed brace group (`{a,b}/fo⇥` gives a marker today).
- **Language server** (after T30): completion through the file shadow (`x.⇥` on a name the file defines says "`x` is not defined" in the editor); value pipes typed in the shadow (`x |> f` as `f(x)`, as the completion shadow's stages); hover on the U side (a command's alias or path, a `$NAME`'s value in the editor's environment); workspace symbols.
- **Language**: splitting capture and `$=NAME`, a word-list form in P, arrow lambdas (decision 39), a `.xo` import hook, none-aware and composition operators.
- **Upstream**: propose to Xonsh the fix of T25.2 (option (a): `Env` keeps the names of its pattern variables up to date where `_vars` and `_d` change, and scans only those), then remove `runtime/xonsh_env.py` and its compat rows when it is released (decision 151). Xonsh's `cd` takes `-P` but not `-L`, bash's default (`cd -L /tmp`: no such directory): propose that it accept `-L`.
- **Python statements inside groups and U forms** (from the PO's "regularity" wish, 2026-12-12): `( x = 1; echo @(x) )`, `{ print(1); echo b }`, `$(for i in r: echo @(i))` are errors: a group or `$(…)` holds U lists only. Lowering statements there needs a nested function when the form is an expression, and then assignments are local to it (`nonlocal`/`global`, or a rule that a group's names stay its own). A design of its own; `@ X` after `&&`/`||` covers the common case.
- **Values at the prompt, after T39**: a pager or an interactive viewer for a value taller than the terminal (the PO: "jusqu'à visuel et interactif"), as an explicit call (`x |> view`).
- **Completion after `=`** (after T38): `=py⇥` offers the programs of `$PATH`.
- **p-strings**: completion of `p"$HOME/` does not expand `$NAME` (a wish; `~` is handled).
- **Known, not planned**: `xoxo FILE` prints a `RecursionError` traceback for about 200 nested `(` in mode U; an alias text that xoxo refuses (`alias e='emacs &'`) fails its line of a `source-xoxo` file, so the rest of the file is not run; `kill %1` is the program `kill` (no job specs); the `alias` listing holds `xpip` and `xpython` with this venv's paths (Xonsh's defaults); a script that catches a failed `$(…)` and ends with a Python statement exits with that command's status (a script's status is `$?`); a sourced file whose command fails is reported twice (its own error, then `source FILE: exit status N`); a block indented with tabs under a nested header is Python's `TabError`; `jobs` shows a redirection quoted (`sleep 9 '<' f &`: Xonsh's display of the argv list); `[[ a == f*(N) ]]` reaches bash with `(` as an operator and shows bash's syntax error (before T37 too).
- **`trace` (and `set -x`) outside a file**: Xonsh's tracer follows files by absolute path, so at the prompt `trace on` traces only the rest of its own input (each input is its own `<xoxo-N>`), and under `xoxo -c` it prints `<string>:N:` lines without their text (`normabspath("<string>")` misses `linecache`) and traces other `<string>` code too. Found while planning T29.1 (2026-11-29). A fix: xoxo's own line tracer over `compiler.source_of`, on for later inputs until `set +x`.
- **Glob qualifiers** (T37): zsh's `*.(py|md)` alternation, `o`/`O` ordering, `[a,b]` ranges; completion of the qualifier letters after `*(`.
- **The shadow's copy of the clause rule**: `completion.shadow._starts_clause` finds a same-line clause again from the token text, because the analysis drops the scanner's zero-width statement markers; passing the statement starts to the shadow would remove the copy.
- **Inconnues sur macOS** : les 6 tests de wait_for_child vérifient le nettoyage du temp dir et le HUP/TERM/^C des enfants. Le pty du REPL et le nom de processus (test_process_name, shebang) vérifient des comportements propres à Linux. Une fois les helpers portés, ils peuvent révéler de vrais écarts sur macOS, et le seul moyen de le savoir est un second run CI. https://github.com/nahoj/xoxo/actions/runs/46183530640/job/141098231038


## Polish candidates

- tests/completion/test_quoting.py::test_words_round_trip échoue aussi sans mes modifications (« text glued to @A »). C'est un test hypothesis, et l'échec revient à chaque lancement.
- **From T33's plan**: completion of a pending escape (`ls my\⇥` → `my\ dir`); an ancestor path that jumps by name (`cd \pe⇥` → `\soft\perso`); `help NAME | cmd` (an unthreadable builtin in a pipeline is an error, as `source`).



### PO: Don't do for now

- `$((x * 2))` cannot get the arithmetic hint (`*` is a glob before the command runs)
- Xonsh's builtins are names of every session, so `@ ⇥` offers `aliases`, `events`, `printx`, `print_color`, `default_aliases`, `XonshError` among Python's

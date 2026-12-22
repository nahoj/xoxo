# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T50–T69 are done, reviewed and closed: `x` and `$x` are one variable, `x=3`, `export`, `local -x`, and subshells, stages and jobs that keep what they do. Nothing is planned next, nothing waits for you. Found on the way and not fixed: the last items of ws-xoxo `backlog/agent-proposed.md` (T53 to T69; not committed there).
- Fixed in the review: a group in a subshell of commands wrote outside it (`( cd /; { y=2; } )`); `( y = 2; echo $y )` in a `def` or a `for` now has the `$ ` hint; at the prompt `print(usr, 1)` underlines `usr`; `architecture.md` is short again. An older bug too: while jedi warmed up it swapped `sys.path`, so an `import` failed or a `sys.path.insert(…)` was lost in the first seconds (`completion/providers/jedi.py`).
- Your questions of 2026-12-22 on the `;`: your example was right. In `( x = 2; locale )` the top level's rule would make `locale` Python, so in a body only `@ ` and `$ ` carry over `;` (T64, decision 208). `$(type ls)` was a bad example, as xoxo has no `type` command: `$($ import a.png)` is a real one.
- **Choices you may want to change** (bash differs in most):
  - `export` and `local -x` are whole statements: `[[ … ]] || export X=1` is not found (agent-proposed). `export x` of a local without a value yet is an `UnboundLocalError`.
  - `local -x PATH="$PATH:/x"` and `( P=$P:/x; cmd )` raise, with a hint: the name is new from the start of the function or subshell (design §8.3). `export PATH=…` and `$P = …` work.
  - `f &` and `( L ) &` are jobs without a pid; `fg` and `bg` refuse them. `( false; echo x ) &` stops at `false`. Builtins as stages are no subshells: `cd /tmp | cat` moves the shell, only `alias` and `unalias` stay inside (T61, T68).
  - In `def f(): y = 1; $ ( source inc.xo; echo $y )`, f's `y` wins over the file's, as without the subshell (decision 210); other limits are in `runtime/sourced.py`.
  - An unset `LC_ALL`, `TZ`, etc. read in Python is a `KeyError`, as `$LC_ALL`, not a `NameError` (T57). After `del $EDITOR` in a subshell, a file's `EDITOR = …` is exported again.
  - `del $x` also removes a global that is not exported, as `$x` reads it; iterating `@.env` does not list such a global (T56).
- Cost of a global read in a Python loop: about 1.4× plain Python, 7× while something is exported (`tests/interpreter/test_variables_perf.py`).
- From T54–T55, still true: a ^C sent while a pipeline with a Python stage starts (~0.1 s) is lost, a second works; a failing command in a `for` of a body always raises.

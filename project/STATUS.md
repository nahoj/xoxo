# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

The design of 2026-12-21 (variables, exports, subshells) is T50–T63 in TASKS.md. T50–T54 are built, not reviewed; T55 can start; T56–T62 wait for your answers on §8, as the design's header asks; T63 closes. Found by T53, not fixed: a rule-1 hole in an unterminated f-string (ws-xoxo `backlog/agent-proposed.md`).

- Departs from the design: a subshell's own `$X = v` is read before the globals, not after (T60), else `x = 1; ( $x = 2; echo $x )` prints 1. Xonsh sees exports from inside its environment dict, not through `Env.swap(overlay=…)` (decision 207).
- Notable choices: each statement of a group starts in U, also after Python, `;` and a header's colon (decision 208), so `$(type ls)` needs `$ type ls` and `( for p in ps: p.name )` runs a program, unlike at the top level; a failing command in a `for` of a group always raises (T54); `( … ) &` becomes legal (T61); a function alias as a stage becomes a subshell (T61); `del` of a caller's export shows the global again, except in a subshell (`runtime/variables.py`). T54 (`compiler/bodies.py`): `( x = 2; echo $x )` says "`$x` is not set" until T56 (`@(x)` works). The language server reads a subshell body's names as the outer scope's, and skips a body after a header's colon or inside brackets.
- `.claude/workflows/xoxo-milestones.js`: `REPO` is `…/xonsh-stuff/xoxo`, which does not exist; T50–T54 were built in `…/shell/xoxo`.
- T52 choices (`runtime/variables.py`, `xonsh_env.py`): a global `*PATH`/`*DIRS` becomes a list once the environment is read (for `$PATH.append`); a subshell restores exported globals, even Python-assigned ones; `NAME=v` on an alias and `@.env.swap` are now per thread; a value without text also stops the commands of the prompt (starship). `Variables.kept` goes with T60.
- For T58: `compiler.scopes` puts an annotation's names in the scope around, but the guard should skip annotations (their text can be kept as a string).
- PO questions (the defaults are in the design, §8; what each changes is in the task):
  - T57: §8.1, the lists of shell and process variables, and only the latter written to `os.environ`?
  - T56: §8.2, builtins before the environment? §8.3, `$y` before `y = …` raises?
  - T59: §8.4, `export NAME=word` accepted, `NAME=value` alone refused? §8.5, no `local` without `-x`?
  - T60, T61: §8.6, only stages and `&` get a thread? T60: §8.7, `export X` in a subshell leaves the outer `X` unflagged? §8.8, `source` unchanged?
  - T54 (built this way), T60: names assigned in `( … )` are plain locals (§6), so `( EDITOR = "vim"; git commit )` does not reach git and `x = 1; ( x = x + 1 )` raises. Keep, or should an inherited name be exported there?

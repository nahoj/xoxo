# Aliases, bash glob classes, `)` in `![`: design (State of 2026-11-22)

Written 2026-11-22 by a design session (Opus). No code changed. Sources: the PO's notes in `project/TASKS.md` "State" (12d58fd), SPEC §4.4, §5.1, §5.3, §6.4, §13, A§7.5, A§10, decisions 64, 109, 113, 114, 116, 117, 134, xonsh 0.25's `aliases.py`, `procs/specs.py`, `procs/proxies.py`, `foreign_shells.py`, wcmatch 12.0.3 (`glob.py`, `_wcparse.py`), and probes of xoxo at 12d58fd (appendix).

Decisions **135–140**. What needs the PO's look: **135** (light: an alias of several commands as a stage of a pipeline is an error; arguments always go to the end; list aliases' words are literal), **137** (light: a function alias alone runs on the main thread; in a pipeline it stays xonsh's thread, whose nested commands are not piped), **138** (light: the option names and `follow` on by default), **139** (extended globs: the PO's option does not fit rule 1; interim: none). **136** and **140** are small. Everything is safe to build with the interims.


## 1. Summary and examples

```
alias ll='ls -la'                    # = aliases["ll"] = "ls -la": xoxo U, compiled now
ll src | less                        # ls -la src | less: one pipeline, ls keeps the terminal's job control
alias ls='ls --color=auto'           # the inner `ls` is not expanded again: runs /usr/bin/ls
ll                                   # ls --color=auto -la (an alias's first word is expanded again)
alias psg='ps aux | grep'            # a pipeline alias: spliced into the user's pipeline
psg ssh | wc -l                      # ps aux | grep ssh | wc -l
alias up='cd .. && ls'               # several commands: run alone as a group { cd .. && ls }
up                                   # the shell's directory changes, as in bash
up | wc -l                           # error: an alias of several commands is a whole pipeline (interim)
aliases["e"] = "echo @(len($PATH))"  # @(…) reads the session's namespace when the alias runs
aliases["bad"] = "ls )"              # raises here: File "<alias bad>", line 1 … unexpected `)`
def mkcd(args): os.makedirs(args[0], exist_ok=True); os.chdir(args[0])
aliases["mkcd"] = mkcd
mkcd /tmp/x                          # alone: called on the main thread, as a group: cwd changes
source-xoxo ~/.bash_aliases          # a file of `alias NAME='…'` lines and comments just works

echo [^a]* [[:upper:]]*              # bash's classes, through wcmatch: no longer fnmatch's reading
shopt -s dotglob                     # config.dotglob: `*` also matches dot files
x = f(![a )])                        # "unexpected `)`" at the `)`, hint: `![…]` ends at `]`
```


## 2. The questions

### Q1. String aliases (decision 135)

**Today.** `aliases` is xonsh's `Aliases`. A string goes through xonsh's `__setitem__`: text matching `EXEC_ALIAS_RE` (`$(`, `@(`, `&&`, `|`, `>`, …) becomes an `ExecAlias` run by xonsh's execer in xonsh syntax, with the arguments in `$args`, `$arg0`… and not appended; other text is split by xonsh's lexer into a list, to which the arguments are appended. `aliases["g"] = "echo ${HOME:-x}"` raises a xonsh parser traceback at the assignment (appendix). The PO: string aliases are xoxo U.

**What the text may hold.** What `![…]` holds (S§4.1): lists of U separated by `;` or newlines, each ending in U; pipelines, groups, redirections, value pipes that end in U (`ls |> .upper() |$ cat`). Refused at definition, with the alias's name in the file name (`File "<alias NAME>"`): a Python statement (`x = 1`; hint: a function alias), `&` (hint: `NAME &` when it runs), `@@`/`$$`, an empty text, a list ending in P (hint: end it with a command). The text is compiled when it is set, so an error is raised by the assignment (or reported by `alias`, Q2), not at each use; tracebacks inside it show its text (it is registered as a source, as an input is).

**Three kinds, by the text's shape.**

- *command*: one simple command (`NAME=v` prefixes, words, redirections). Using it replaces the command: the alias's words, then the user's words; the alias's redirections, then the user's; the alias's `NAME=v`, then the user's. This is bash's textual reading, and it holds wherever a command may stand: a stage of a pipeline, `!(…)`, `&`, `|$`, `$(…)`.
- *pipeline*: one pipeline of two or more commands (no group, no `!`). Its commands are spliced into the user's pipeline in place of the one command: the user's words and redirections go to the alias's last command (bash: they are appended to the text), the user's `NAME=v` to every command of the alias (bash gives them to the first only, which nobody expects). `psg ssh | wc -l` is `ps aux | grep ssh | wc -l`, one job.
- *list*: anything else (`&&`, `||`, `;`, a newline, a group, `!`, a value pipe). It runs as a group `{ TEXT ARGS }` (S§4.4) in the current context: `cd` stays, `exit` leaves the shell, the terminal is the commands'. The user's words go to the last command of the text, the user's redirections and stdin (`<`, `<<<`, `|$`, `<|`) to the group, a `NAME=v` is set for the group's duration and restored after (as `@.env.swap`). A list whose last command is a group (`(…)`, `{…}`) takes no words: `up x` is then a run-time error naming the alias.

Recursion, as in bash: after a replacement or a splice, the first word of each new command is looked up again, except a name already expanded in this chain (`alias ls='ls --color'`; `ll` → `ls -la` → `ls --color -la`). A chain of more than 100 expansions is an error (with a name expanded once per chain, `a → b → a` stops at the second `a`, which runs as a program, as in bash). The same rule covers lists and functions (Q3): while an alias's body runs, its own name is not an alias for the commands inside it (xonsh's `__ALIAS_STACK` rule), so `alias ls='ls --color && echo ok'` and a function `ls` that runs `$ ls -G @(args)` do not recurse.

An alias is looked up by the first word's value, as xonsh does (`@(["ll", "x"])` runs the alias). `command NAME` still bypasses aliases (decision 114), and it can now be inside an alias (`alias l='command ls -l'`): the alias is resolved by xoxo before the backend rewrites `command`, so the limit of `builtin_unix_commands.md` ("an alias text cannot hold `command NAME`") goes.

**A list alias as a stage of a pipeline**, in `!(…)` or with `&` (`up | wc -l`):

- (a) **An error** (interim): "`up` is an alias of several commands (`cd .. && ls`): it is a whole pipeline, like a group", hint "capture it: `$(up) |$ wc -l`, or make it one pipeline". It is xoxo's rule for groups (S§3.2: "a group is a whole pipeline").
- (b) bash's textual reading: the rest of the user's pipeline joins the alias's last pipeline, the part before it its first (`up | wc -l` is `cd .. && (ls | wc -l)`). Exact for bash users, odd for everyone else (`x | up` feeds `cd`), and a third way of joining pipelines to build and test.
- (c) a callable stage in xonsh's thread. The probe (appendix) shows that the commands inside such a thread write to the terminal, not to the pipe: silently wrong output, unless 137 (c) is built.

**Recommended: (a)** (yes, light).

**Arguments.** Always appended to the last command, as in bash. No `$args`/`$arg0` (xonsh's `ExecAlias` variables): an alias that needs its arguments elsewhere is a function alias (Q3). A xonsh user's `aliases["x"] = "echo $arg0"` then fails at use with "`$arg0` is not set", which says what is wrong.

**Python inside the text** (`@(x)`, `$(…) |> f`): evaluated when the alias runs, in the session's namespace (the module namespace the REPL, the script and the rc file run in), not at the call site. Options: (a) **the session's namespace**: a name in the alias means what it means at the top level, as a name in a function body means what it means in its module (Python's rule); (b) the caller's locals (xonsh's `ExecAlias` runs "as though at the call site"): a dynamic scope Python does not have, and the code could not be compiled once. **Recommended: (a)**.

**List aliases** (`aliases["ll"] = ["ls", "-la"]`). The PO: like xonsh. xonsh resolves them itself, and on the way applies `expand_path` to each word of the alias, which expands `$NAME` and `~` again (`aliases["g"] = ["echo", "$HOME"]` prints the home directory; appendix). The user's own arguments are not expanded again. Options: (a) **xoxo resolves lists as command aliases** (literal words; their first word expanded again as above), so one rule covers strings and lists, and a value is never expanded twice (rule 4); (b) leave lists to xonsh, which then also reaches a xoxo string alias through a list's recursion (`aliases["x"] = ["ll", "-a"]`) and needs the fallback below on a common path. **Recommended: (a)** (yes, light: a list word `$HOME` stays `$HOME`, as in a xoxo word written `'$HOME'`).

**Where it lives.** xoxo installs its own `Aliases` subclass as xonsh's table (`XSH.load(aliases=…)`: one object, so `aliases`, `XSH.aliases`, `source-xonsh` files and `source-bash` all write through it). Its `__setitem__` compiles a `str` (also inside xonsh's dict form `{"alias": …, "doc": …}`) through a hook the interpreter installs, and stores the result, a `TextAlias`. `Ops` resolves text aliases before it calls the backend (`run`, `start`, `feed`), by asking the backend what a name is (`Backend.alias(name)`, data only: a `TextAlias`, a `FunctionAlias`, or None for a builtin, a xonsh callable, or no alias). So xonsh never resolves a text alias: a name left at the head of a command after xoxo's resolution (`ls` above) is passed to `run_subproc` marked as not an alias (a `str` subclass the table's `get` answers None for). If xonsh code reaches a xoxo string alias anyway (a `.xsh` file sourced with `source-xonsh` that runs `ll`), the stored object is also a xonsh callable alias that runs the body as a group in xonsh's thread: it works, with 137's limits.

A string set by xonsh code is xoxo too: the language of an alias does not depend on who set it (one table). xonsh-only text in a `.xsh` file (`aliases["x"] = "echo @$(ls)"`) then fails at the assignment with xoxo's hint. `source-bash` is not affected: xonsh's foreign-shell import stores a list or a `ForeignShellExecAlias` (run by bash), never a string.

Reading an alias back: `aliases["ll"]` is the `TextAlias` (`.text`, `.kind`; `str()` gives the text). `command -v ll` prints `alias ll='ls -la'` from `.text` (`command_builtin.kind_of`).

### Q2. `alias` and `unalias` (decision 136)

The PO: `alias foo=…` declares a string alias, so that `source-xoxo aliases.sh` runs a file of bash aliases. `alias ll='ls -la'` is already a U command whose argument is the word `ll=ls -la`, so `alias` is a builtin (`Backend.define_builtin`, decision 117's way), defined by the interpreter (it needs the compile hook):

- `alias NAME=TEXT…`: each argument is `aliases[NAME] = TEXT`. A bad TEXT prints its diagnostic (the `<alias NAME>` rendering) and the status is 1; the other arguments are still defined (bash's way). A bad NAME (empty, or holding a blank, a quote, `$`, `/`, `=`, `` ` ``, or one of `|&;<>()[]{}`) is "`alias: NAME: invalid alias name`", status 1. `..`, `...`, `l.`, `-` are names (`alias -- -='cd -'`).
- `alias` and `alias -p`: every alias that is not a builtin, sorted, one `alias NAME='TEXT'` line each (bash's quoting of `'`), a list alias in xoxo's spelling (`shlex.join`), a function alias as a comment line `# NAME: a Python function`, so that the output stays valid input for `source-xoxo`.
- `alias NAME…`: each definition; an unknown one "`alias: NAME: not found`", status 1.
- `unalias NAME…`: removes each; unknown: "`unalias: NAME: not found`", status 1; a builtin (`cd`, `source`, …: `Builtins.names`) is refused, "`unalias: cd: a builtin`", status 1 (Python can still `del aliases["cd"]`). `unalias -a` and other options: status 2 (`-a` would remove the builtins, which are entries of the same table).
- `alias -x`, other options: status 2, bash's usage line.

A trailing blank in TEXT has no meaning (bash: the next word is then also an alias; `alias sudo='sudo '` is common and harmless here). `unalias` is not in the PO's note; it is one function, the hint `del aliases["name"]` already exists for it, and bash alias files use it (`unalias ls 2>/dev/null`). Options: (a) **both**; (b) `alias` only. **Recommended: (a)** (no). The not-found hint for `alias` goes (decision 73's table), and the LSP's `SESSION_COMMANDS` gains two names (35).

### Q3. Function aliases (decision 137)

The PO: "P2: aliases defined as P functions" (P2 read as the second priority). They exist: `aliases["f"] = f`, `@aliases.register("f")`, xonsh's protocol (any of `args, stdin, stdout, stderr, spec, stack, …` as parameters; a return of `None`, an `int`, a `str`, `(out, err)` or `(out, err, status)`). What the probes show (appendix):

- xonsh runs the function in a `ProcProxyThread`, even alone. `print` reaches the right place (xonsh's per-thread `sys.stdout` dispatcher), but a xoxo command inside the function inherits the process's fds: in `f | cat` its output goes to the terminal, not to `cat`, and its stdin is `/dev/null`, also in `echo hi | f`. Alone, the function's stdout is a pipe: a program run inside has no terminal (`vim` from a function alias is broken).
- An exception prints xonsh's `Exception in thread {'cls': 'ProcProxyThread', …}` line and gives status 1; inside `![-e …]` that text is in `.err`.
- A function that runs `$ cd` changes the process's directory (it is process-wide), but from a thread.

Options:

- (a) xonsh's mechanism, unchanged, documented with its limits.
- (b) **Alone** (the command is the whole pipeline: `f a`, `f > log`, `$(f)`, `![-o f]`, `x |$ f`, `f < in`), xoxo calls the function itself, on the main thread, as a group: the command's redirections and stdin are the group's, a `NAME=v` is set for the call. `stdout`/`stderr` are `sys.stdout`/`sys.stderr` (they follow the destination, decision 3), `stdin` is `sys.stdin` when the command's stdin is redirected and None otherwise (xonsh's convention, pinned by a compat row), `spec` and `stack` are None, `alias_name` is the name. The return value is read with xonsh's `parse_proxy_return` rules. A Python exception propagates, as from any call (S§9.1: it is not a failure; it aborts the statement, with xoxo's traceback); `exit` inside leaves the shell; ^C is `KeyboardInterrupt` on the main thread. So `f` and `f(args)` behave the same, terminal and nested commands included. **As a stage of a pipeline, with `&` or in `!(…)`**: xonsh's thread, as today, except that an exception is reported in xoxo's form (one line, the traceback with xoxo's frames, to the stage's stderr; status 1, or the failed command's status for a `CommandError`).
- (c) (b), plus: in xonsh's thread, xoxo's commands follow the stage's streams. xoxo would keep the stdin/stdout/stderr xonsh gives the function in a `ContextVar` and add them as the wiring of each pipeline the thread starts (`Redirect(1, "a", "/dev/fd/N")`: on Linux opening `/dev/fd/N` of a pipe gives the same pipe; a regular file reopens with a new offset, so writes append). `Ops.capture` inside the thread would still swap the process's fds (decision 3), which the main thread does not use while it waits. More code on a path the probes show is xonsh's own corner, for a use (a function made of commands, in a pipeline) that a list alias or a value pipe covers.

**Recommended: (b)** (yes, light: `spec` and `stack` are None when alone; functions that need xonsh's `spec` are rare). (c) only if the PO wants it.

Which callables take (b): a `FuncAlias` (what `aliases[k] = f` and `@aliases.register` make of a Python function) that is not one of xoxo's builtins (`Builtins.names`: the functions in the table when the backend started). A user who replaces `cd` gets (b). `ExecAlias`, `ForeignShellExecAlias`, xonsh's argparse aliases and other callable objects stay xonsh's.

### Q4. Globbing with wcmatch (decision 138)

**Today.** Globbing is `glob.glob(pattern, recursive=True)`, whose classes are `fnmatch`'s: `[^a]` is a class of `^` and `a` (bash: not `a`), `[[:alpha:]]` is the class `[[:alph]` followed by `]` (the scanner then reports an unmatched `]`, since decision 134). The PO: `from wcmatch import glob` could replace the stdlib glob, maybe `bracex` and `~` too; extglob as an option, off by default; `follow` on by default; other options if cheap and safe.

**What wcmatch gives** (12.0.3, MIT, pure Python; it requires `bracex>=3.2.3`, which xoxo already has at 3.2.2: a bump). Probed against bash 5 and the stdlib on one directory (appendix): `[^a]`, `[!a]`, `[[:alpha:]]`, `[[:upper:]]*`, `[[:alpha:][:digit:]]*` as bash; `[]a]`, `a[]]`, `[!]a]*`, `[[]x`, `x[*]y`, `[a-b]`, `[z-a]`, `*`, `.*`, `**`, `sub/**`, `**/*.py`, `*/` as the stdlib. Differences: a backslash is an escape in its patterns (xoxo's unquoted parts never hold one: `\c` is a literal part, so only `glob.escape` changes, to `wcmatch.glob.escape`); with `FOLLOW`, `**` descends into symbolic links to directories, as the stdlib does today and bash ≥ 4.3 does not. Cost: `import wcmatch.glob` 13–16 ms (imported on the first glob, as `bracex` on the first brace), a glob 55–90 µs against 11–70 µs. Execution speed is not a budget.

**Not bracex, not `~`.** xoxo expands braces on the word's source parts before substitution, in words with no glob (`echo f{,.bak}`), with quoted parts hidden (S§5.3, decision 109); wcmatch's `BRACE` expands a pattern, after substitution, and only for globbing. xoxo's tilde works after `=`, in words that are not globs, and reports an unknown user (decision 110); wcmatch's `GLOBTILDE` only at a pattern's start. Both stay xoxo's.

**Flags.** `GLOBSTAR` (today's `recursive=True`), `FOLLOW` when `config.globfollow`, `DOTGLOB` when `config.dotglob`, `IGNORECASE` when `config.nocaseglob`. Not used: `BRACE`, `GLOBTILDE`, `SPLIT`, `NEGATE`, `EXTGLOB` (Q5), `MARK`, `MATCHBASE`, `NOUNIQUE`, `REALPATH`. Without `NEGATE` and `EXTGLOB` a leading `!`, `@`, `+` are literal; without `BRACE` a `{` is.

**Options.** Three `bool` fields of `config`, so `shopt` reads and sets them (decision 117):

- `globfollow = True`: `**` follows symbolic links to directories (the PO; today's behaviour). The name is the agent's: bash has none (it never follows since 4.3); wcmatch says `FOLLOW`, `os.walk` says `followlinks`.
- `dotglob = False`: bash's: `*`, `?`, `[…]` and `**` also match names starting with `.` (never `.` and `..`).
- `nocaseglob = False`: bash's: case-insensitive matching.

Left out: `globstar` (xoxo's `**` is always recursive), `nullglob` (`failglob = False` passes the pattern as typed, decision 116; dropping it is a third behaviour nobody asked for), `globasciiranges`, `MARK`.

**The scanner's reading of a class** must be wcmatch's, or a class would be matched by one rule and bracket-checked by another (decision 134): a `[`, then `!` or `^`, then a `]` taken as a member when it comes first (and not after `[` that starts a POSIX class), then members up to a `]`; `[:NAME:]` for the 14 names wcmatch knows (`alnum alpha ascii blank cntrl digit graph lower print punct space upper word xdigit`, bash's too) is one member; a `/` is not a member (wcmatch: then no class; the `[` is a bracket as in decision 134). `[=c=]` and `[.c.]` are bash's and not wcmatch's: not classes (a `[` member, then text). `_GLOB_CLASS` (`syntax.scan_u`), `nodes.GLOB` and `runtime.expand._GLOB` change together; a table row per pattern checks the scanner's class spans against `wcmatch.glob.translate` agreeing on what is a class.

Options: (a) **wcmatch for globbing, the three options** (the PO's proposal, challenged where it does not fit); (b) translate `[^…]` and POSIX classes into fnmatch's before `glob.glob` (no dependency; reimplements a part of wcmatch, and the next bash pattern would need the same); (c) an error with a hint for the two forms. **Recommended: (a)** (yes, light: the option names, and `globfollow` on).

### Q5. Extended globs (decision 139)

bash's `extglob` changes how a line is parsed, which is why it must be set before the line is read. In xoxo the scan cannot depend on a run-time option (S§1 rule 1), and `@(` is always Python (decision 113), so wcmatch's `EXTGLOB` could only be reached by a static syntax:

- (a) **None** (decision 113 stays): the NameError hint for `*.@(py|md)` keeps pointing at braces. No `config.extglob`.
- (b) `?(…)`, `*(…)`, `+(…)`, `!(…)` inside a word are always extended globs (today they are errors: `(` in a word); `@(…)` stays Python, so "exactly one of" is braces (`*.{py,md}`). No option: a syntax that an option could turn off would make a file's meaning depend on the rc. Costs a scanner frame (`|` inside is an alternative, not a pipe), highlighting, completion inside, and `!(` at a word's start loses its "a Job is not an argument" error.
- (c) (b) with the option the PO asked for, deciding only whether the always-parsed syntax errors at run time: an option with no use.

**Recommended: (a)** for now (yes: the PO asked for an option, which xoxo's rule 1 rules out). (b) only if the PO wants extended globs without `@(`.

### Q6. `)` inside `![` (decision 140)

`x = f(![a )])`: `scan_ops._close` gives the `)` to the `f(` below (`paren_closes_below`), so `![` ends without its `]` and the error falls on the `]` ("unmatched `]`"). `x = ![a )]` and `x = [![a )]]` already say "unexpected `)`", without a hint. The PO: ok. In `_close`, a `)` that does not close the top frame is an error at the `)` when the form that owns the list (the frame if it is delimited, else `ScanState._form_below()`) is `![` (hint "`![…]` ends at `]`") or `{ L }`/`${ L }` (today's hint); only otherwise does it go to a frame below. This covers a pipeline or a list inside (`f(![a | b )])`, `f(![a && b )])`, `f(![a; b )])`, which today also report the `]`). No SPEC change (S§5.1 already makes it an error); the position and the hint change.


## 3. SPEC text

Folded in: §5.1 (glob classes, decision 138), §5.3 step 4 (wcmatch, options), §6.4 (extended globs: decision 139's interim), §13 "Aliases" (decisions 135–137), the status line.


## 4. ARCHITECTURE changes

Folded in: §5.2 (`wcmatch` in `runtime.expand` only, lazily; `runtime.xonsh_aliases` in the xonsh seam), §5.3 (new modules `runtime.aliases`, `runtime.xonsh_aliases`, `interpreter.aliases`; `compiler.compile_alias`), §7.5 (the class reading; `_close`), §10.1 (`Ops` resolves aliases), §10.2 (wcmatch), §10.5 (`Backend.alias`, `set_alias_hooks`), §10.6 (the table), §14 (aliases), §17 (rows 135–140).


## 5. Decisions for §17

Rows 135–140 in `project/architecture/decisions.md`.


## 6. Safe to build before the PO answers

All of it, with the interims: T21.1 (`)` in `![`), T21.2 (wcmatch, classes, the three options), T21.3–T21.5 (string aliases, `alias`/`unalias`), T21.6 (function aliases, (b)). What waits: extended globs (139 (b)) and nested streams in a function stage (137 (c)), each an "only if" task. Each interim is one place in the code: the error of 135 (a) is one branch of `runtime.aliases.resolve`; 137 (b) is one branch of `Ops`.


## 7. Tasks

In `project/TASKS.md`, M21: T21.1–T21.7, then T21.8 and T21.9 "only if".


## Appendix: probes (2026-11-22, this machine, Python 3.14, xonsh 0.25, 12d58fd)

Temp `HOME`/`XDG_*`/`TMPDIR`, `uv run env … xoxo -c`.

- `aliases["ll"] = "echo a b"` then `ll c`: `a b c`. `["echo", "a b"]`: `a b c`. `"echo x | tr x y"`: `y`, and `g | tr y z`: `z`. `"echo hi && echo ho"` then `g z`: `hi`, `ho` (no `z`: an `ExecAlias` does not append). `"echo $ARG0 $ARG1"` then `g q`: `$ARG0 $ARG1 q`. `"echo ${HOME:-x}"`: a xonsh parser traceback at the assignment (`SyntaxError: code: ${`).
- `aliases["g"] = ["echo", "$HOME", "~", "~/x", "a=~"]`, `g "\$HOME" "~"`: the home directory four times (`a=` + home), then `$HOME ~`: xonsh re-expands the alias's words, not the user's.
- `alias ll="ls -l"`: `xoxo: alias: command not found`, `hint: aliases["name"] = "cmd args"`, status 127.
- A function alias printing `threading.current_thread().name` and running `sh -c "readlink /proc/self/fd/1; readlink /proc/self/fd/0"`: alone `Thread-2`, `pipe:[…]`, `/dev/null`; `f | cat`: `Thread-6`, `/dev/pts/7` (the terminal, not `cat`), `/dev/null`; `echo hi | f`: stdin `/dev/null`; `$(f)`: stdout the capture file.
- `raise ValueError("bad")` in a function alias: `Exception in thread {'cls': 'ProcProxyThread', 'name': 'Thread-2', 'func': xonsh.aliases.FuncAlias({…}), 'alias': 'f', 'pid': None}`, `ValueError: bad`, then `xoxo: f: exit status 1`. In `![-e f]` that text is `.err`.
- `return "out\n"`: `out`; `$(f)` is `'out'`. `return 3`: `$(f 2)` raises `xoxo: f 2: exit status 3`. `@aliases.register("hey")` works; a lambda works.
- Globs, on `a b c ab A1 [x ]a a] .dot x*y q\w sub/ sub/deep/ real/ link→real` (stdlib, wcmatch `GLOBSTAR|FOLLOW`, bash 5 `globstar`): `[^a]` std `a`, wc and bash `b c`; `[[:alpha:]]` std `a]`, wc and bash `a b c`; `[[:upper:]]*` std none, wc and bash `A1`; `**/*.py` std and wc include `link/r.py`, bash does not; `x\*y` std none, wc and bash `x*y`; `q\w` std `q\w`, wc none (escape). All other rows equal.
- `xoxo -c 'echo [[:alpha:]]'`: "unmatched `]`" at the last `]`; `echo [^a]`: `a`.
- `x = f(![a )])`: tokens `PY_OPEN (`, `RESULT_OPEN ![`, `W_TEXT a`, `PY_CLOSE )`, `ERROR ]`: "unmatched `]`". The same for `f(![a | b )])`, `f(![a && b )])`, `f(![a; b )])`, `(![a )])`. `x = ![a )]`, `x = [![a )]]`, `x = {1: ![a )]}`: "unexpected `)`" at the `)`, no hint. `x = f(${ a ) })` and `x = f(${ a | b ) })`: "unexpected `)`" with the `}` hint.
- bash 5 with `expand_aliases`: `alias e2="echo a | tr a b"; e2 x | tr b c` → `tr: extra operand 'x'` (textual); `alias up="cd / && echo here"; up | tr h H` → `Here`, and `$PWD` is `/` afterwards; `alias l="echo L"; alias ll="l -l"; ll z` → `L -l z`; `alias l1="echo one >/dev/null"; l1 two` → nothing.

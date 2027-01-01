# Decisions

What is not done, and the reasons and options that do not fit in a comment or a test (AGENTS.md says what goes here). Code, tests and docs cite an entry as "decision N". Numbers are not reused: a gap is a deleted entry.

An entry states what is built or refused. Before changing a behaviour, search here for it.

    ## N. Topic

    The choice, in a line or two. Options: the others, if worth naming. Why: the reason.

## 1. Running on Xonsh

Bypass `Execer`; own Python AST; call only `run_subproc(…, captured="hiddenobject")`. Xonsh's `Execer` stays `XSH.execer` for Xonsh code.

Why: no Xonsh parser on the path; two front ends on one execer are avoided.

## 2. Stream wiring

A capture is a pipe, that ends at end of file. One that waits (`$(…)`, `${ … }`, `![…]` with flags) is read into memory as it is written, by a thread. A job's (`!(…)`) is read only by `.wait()`, `.lines()` or `.chunks()`: unread, the job blocks, as a bash coproc, and a warning says so (Linux). Stdin values and `<(L)` (197) are temp files. Xonsh is given paths for all of them (`/dev/fd/N` for a pipe), never its capture modes.

Options: temp files for the captures too (what a background command writes after is lost, and the disk grows while a job streams, which is polled); for a job, reading it until a reader asks (it never blocks, but no other shell does that) or a timeout that kills it. Why: as other shells, with backpressure (the PO, 2027-01-01); paths avoid Xonsh's threadable/PTY guessing.

## 3. Current destination

fd 0/1/2 swap with `dup2` for the dynamic extent; flush `sys.stdout` before each pipeline. No `ContextVar`/`sys.stdout` proxy, except in a function alias's thread (decision 176).

Why: covers children, `print` and aliases at once. Output of other user threads during a capture goes to the capture.

## 4. REPL

Own prompt_toolkit `PromptSession`; reuse Xonsh's terminal and job control only.

Why: `PromptToolkitShell` is tied to the execer.

## 5. History

prompt_toolkit's defaults only (`FileHistory`, `AutoSuggestFromHistory`, its search); no Xonsh history backend, nothing beyond (the PO uses atuin).

## 6. Python version

`>=3.13`. 3.12 dropped on 2026-11-18; 3.13 is run by the suite, not by `-m perf`.

Why: PEP 701 lexing matches `ast.parse` on both versions.

## 8. `L &`

`&` on a statement that is one pipeline of commands, or one subshell or group (decision 203); `!(p)` on commands only. `a && b &` is an error whose hint is `( a && b ) &`. A job that is a thread is in the job table, with a number and no pid. `fg` waits for it; ^C interrupts it, and a second one leaves it running. ^Z gives the prompt back and the job goes on, as a thread cannot be stopped.

Options: `&` after any list (the subshell says where the job starts). For `fg` on a thread: a refusal; ^Z ignored (no way back to the prompt but ^C); ^Z that leaves the job's commands stopped (its Python code would run on, and `jobs` could not say which it is).

## 26. `await`, `yield` in a body

Compile error, except in a `{ … }` that is a whole statement, which is part of the code around it (decision 208). `:=` is legal in a body, where it binds by the rule of what holds it.

Why: lambdas would misbehave silently.

## 28. `2>&1`, `1>&2` order; redirections of subshells and groups

`2>&1` merges into wherever stdout finally goes, whatever the order (Xonsh): `2>&1 > f` differs from bash. `1>&2` goes to the stderr the command started with: `2> f 1>&2` sends stdout to the terminal (bash: to `f`). Subshells and groups apply their redirections in the written order, as bash.

Why: Xonsh's semantics, pinned by compat tests. Rewriting `2> f 1>&2` into `> f 2>&1` fixes a spelling nobody writes; copying Xonsh's order into them would copy a deviation into new code.

## 33. `&` followed by text

`&` ends a statement as `;` does, so `L1 & L2` runs `L1` in the background and then `L2` (bash). The typo `make 2> &1` stays an error: a redirection with no target, whose hint is `2>&1` without spaces.

Options: an error for any text after `&`. Why: a U `&` has no other reading, and the typo is caught by the missing target. By: the PO.

## 39. An arrow lambda that is a stage ends at the next value pipe

`a |> x => b |> c` is `(a |> (x => b)) |> c`. Anywhere else an arrow lambda has `lambda`'s precedence.

Options: Coconut's, where it takes the rest of the chain: `5 |> x => x > 3 |> print` compares 5 with what `print` returns, and a `|$ cmd` runs inside the lambda. The stage lambda's name is then visible in the later stages.

## 46. Redirections Xonsh cannot run

Compile errors "not implemented yet": stdout redirected on a command followed by `|`/`|&` (`a > f | b`), stdin redirected after one, one fd redirected twice in a command. A written redirection overrides the wiring of `|&`, captures and stdin values for its fd.

Why: Xonsh refuses them at run time, after earlier statements ran; a static error has carets. `2>&1 >/dev/null | b` is `@ $(a |-eO) |$ b`.

## 58. Decorator aliases

Not supported. Their output formats are methods of `Result` and `Job` (`![curl … |-o].json()`). `@name` followed by more text on the line is an error whose hint gives the xoxo form. Xonsh's own `@…` aliases are removed from `XSH.aliases` at backend start. Python decorators alone on their line are P.

Options: `$(@json cmd)` built in (`$(…)` is a `str`); custom decorator aliases (Xonsh's hooks take its internal objects, which the Backend seam keeps out; `$(…)` would change type with the alias table; a custom one is `cmd |> f` or `@converter`).

Why: capture forms and failure rules cover the other roles (capture mode, failure mode); keeps `@name` free.

## 85. jedi without live objects

`jedi.Script` over the shadow source, free names declared from their importable types; no object of the session reaches jedi and nothing is imported for completion. A module is declared only when it and each loaded package above it have a file, extension, built-in or frozen loader (read from `__spec__`); any other loader gets the marker. One worker thread; a timeout gives a marker; `config.jedi` turns it off.

Options: jedi's `Interpreter`: it calls `__getattr__`/`__dir__` of user objects and reads live containers (P2). By: the PO.

## 87. `type`

Nothing yet: `type` at a statement start is Python, and `$ type ls` is a command not found with a hint to `which`. Options: a xoxo `type` command (bash's answer: alias, builtin or file). By: the PO.

## 88. Where jedi runs

A daemon thread of the shell's process, with `gc.freeze()` after its import and each warm-up shape. Options: a helper process (no shared GIL or collector, a timed-out job can be killed; costs a process start, a pipe per request and its lifecycle).

Why: measured: without the freezes a full collection holds the GIL 83–93 ms during the warm-up and F2's p95 goes 24 → 108–140 ms; with them 20–23 ms.

## 109. Brace expansion

Bash's rules as `bracex` implements them. Beyond bash: a brace expansion in command position is an error; so is one as a redirection target (bash: "ambiguous redirect" at run time); more than 1000 words is an error. With `failglob` on, a glob with no match in a brace word is dropped, and the word fails only when none matches (`*.{py,md}` stays usable).

Why: bash habits (`cp f{,.bak}`); a maintained library instead of a parser; error over surprise. By: the PO.

## 115. Where the builtins live

The builtins xoxo writes are the package `interpreter.builtins`, which `interpreter.startup` alone imports to register them: `jobs`, `fg`, `bg` and `disown` reach the job table through the `Backend`, `command` answers from `Backend.definitions`. Xonsh's builtins that xoxo keeps or wraps (`cd`, `pushd`, `popd`, `dirs`, `exit`, …) stay entries of its table, wrapped in `runtime.xonsh_builtins`. Pure rules: `runtime.jobs`, `runtime.command_builtin`, `runtime.ancestor_path`.

Options: Xonsh's wrapped builtins in the package too (the seam would carry Xonsh's functions). Why: only `runtime.xonsh_*` may import Xonsh, `runtime` may not import `interpreter`, and `completion` reads `runtime.ancestor_path`. By: the PO (one package, 2026-12-12).

## 119. `@.`, the session object

Xonsh's spelling `@.` is kept, but xoxo's own object stands behind it, not Xonsh's `XSH`: `@.env`, `@.imp` and `@.lastcmd`; any other attribute is an `AttributeError` naming these. It is read only where a Python operand starts (after an operand `@` stays matmul).

Options: expose `XSH`: Xonsh's internals would become xoxo's API, `@.ctx.clear()` could remove `__xoxo__`, and Xonsh objects would appear where xoxo has its own. By: the PO.

## 123. Editors through one language server

Editor support is the language server `xoxo-lsp` (pygls, stdio) and nothing else for now: no editor plugin, no TextMate or tree-sitter grammar. Same repository and distribution; pygls only in `xoxo.lsp`; nothing imports `xoxo.lsp`; no user code runs (P2). The server does what is cheap from the text: no references across files (`scope="file"`), no rename of imported, builtin or other-file names, no semantic tokens `range` or `delta`, no hover-time project index.

Options: a separate repository (would freeze internal modules into a versioned API); a TextMate grammar (a second grammar); jedi's project scope (parses every `.py` file; `.xo` files are not Python to it). By: the PO.

## 135. String aliases are xoxo U

A string alias is compiled when set and runs in the session's namespace. A command alias replaces the command, a pipeline alias is spliced into the user's pipeline, a list alias runs as a group when it is the whole pipeline. A text may end in `|`, `|&`, `&&`, `||` or `;` (the user's words are the command after it) or in a blank (the next word is an alias too).

Options: bash's textual expansion before parsing: the scanner and highlighting would depend on the alias table, and a file compiles whole before its `alias` lines run. A list alias as a stage of a pipeline runs in a subshell (decision 203).

## 137. Function aliases

Xonsh's protocol (`aliases[k] = f`, `@aliases.register`). Alone as the whole pipeline, xoxo calls the function on the main thread as a group: destination, terminal and nested commands as in `{ L }`; exceptions propagate. As a stage of a pipeline, `&` or `!(…)`: Xonsh's thread, its exception reported by xoxo, and the commands it starts get the stage's streams as `/dev/fd/N` redirections. Only a user's `FuncAlias`; builtins and other callables stay Xonsh's.

Options: Xonsh's mechanism as is: its commands follow the stage only when its threadable predictor says so, and read the process's stdin (`mise doctor | head` printed everything).

## 139. Extended globs

None, and no `config.extglob`: an option cannot switch a syntax on (the scan never depends on run-time state), and `@(` is always Python. `*.@(py|md)` gets a `hint:` line. Options: `?(…)`, `*(…)`, `+(…)`, `!(…)` always extended globs, no `@(…)`: costs a scanner frame, highlighting and completion inside, and without `@(…)` it is half of bash's. By: the PO.

## 143. `$PWD` follows the real directory

`sync_pwd()`: when `$PWD` is not an absolute path naming the directory `os.getcwd()` names, it becomes `os.getcwd()`; otherwise it keeps its symlinks. Run before each prompt, in `cd`, `pushd`, `popd`, `dirs`, and when xoxo reads `$PWD` or starts a command. An assignment of another directory lasts until the next read. `on_chdir` is not fired for a bare `os.chdir`.

Options: fire `on_chdir`; sync only when `getcwd()` changed since the last sync (an assignment would last, as in bash). Why: the kernel's cwd is the real state.

## 144. `$?` after a Python statement

A top-level statement that runs no command and ends without an exception sets `$?` to `<returncode=0>` after it ended, so `print($?)` still sees the failure. The same when the statement ran commands that did not raise (`r = ![false]`, `if $ false: …`). An exception keeps the failure's status.

Options: such a statement leaves the status of the last command it ran outside a condition (bash's rule for compound commands; needs a counter per statement). Why: the prompt (`on_postcommand`, starship) must not show a failure for a statement that succeeded.

## 145. xoxo's builtins alone run without Xonsh's pipeline

A builtin of `define_builtin` or `define_source` that is alone in a whole pipeline runs as a function alias does alone (decision 137). In a pipeline, with `&`, after `command`, or replaced by the user's entry, it stays in Xonsh's pipeline. Xonsh's own builtins in `MAIN_THREAD_BUILTINS` take the same path (an allowlist, each read for `spec`, `stack` and the terminal).

Why: Xonsh's pipeline costs about 2 ms per command for a callable alias; 300 `alias` lines 0.91 s → 0.26 s.

## 147. The function side of a value pipe has no placeholder

It is a callable, or starts with `.name`. A lambda names the value: `x => f(x, 1)`, `=> f(_, 1)`. By: the PO (2026-12).

Options: a name that stands for the value and turns the whole stage into a lambda: one more rule to learn next to arrow lambdas.

## 148. Coconut and Xonsh syntax xoxo does not take

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]` (they collide with `$(` and `$[`). Left for later, compatible with the grammar: starred and none-aware pipes, composition `..`, none-aware operators. Not planned: `->`, statement lambdas `def (x) => …`, implicit application `f x`, operator functions, pattern matching, `data`, `where`, tail call optimization. From Xonsh: `${expr}`, macros, `?`/`??` help suffixes, backquote globs (`g"…"` instead), `and`/`or` between commands, the `e>o` redirections, `@$(…)`. The errors carry a hint that names the xoxo form.

## 149. `$?` is a `Result`, and it does not compare with an `int`

`Result == int` raises `TypeError` ("use `.returncode`"); `$LAST_RETURN_CODE` is the `int`. Options: an `int` (then `if $?:` would mean failure, the opposite of `if $ cmd:`).

## 150. Left out, and not specified on purpose

Left out, none needed by the design: a `lines` helper, `$'…'`, `>(…)`, streaming P stages, captures in the middle of a pipeline, a short form for an env var holding a command (`@(shlex.split($EDITOR))` says it), sugar for `$EDITOR`-style words. `Job` is not awaitable: the language waits implicitly. The order in which a pipeline's commands start is not specified. Builtins, job control, history, the prompt and the error-raising options belong to the runtime and have no syntax.

Why: each is a feature to add when someone needs it, compatible with the grammar.

## 152. p-strings in P

`p"…"` works in P as in Xonsh: the value is `pathlib.Path(backend.expand_path(s))`, so the expansion is Xonsh's by construction. A plain `Path`, not `XonshPathLiteral` (no `.cd()`). A p-string next to another string on a line is a scanner error. In a word, a p prefix glued to a quote is an error.

Options: xoxo's word rules (`$NAME`, `${NAME}`, unset is an error, `~` as in a word): changes only `semantics.path` and the docs. With Xonsh's, `~` reads the process's `HOME` while a word's reads xoxo's `$HOME`. By: the PO (asked for "like Xonsh").

## 157. Blanks in a g-string

An unquoted blank or `;|&<>` in a g-string is an error, hint "quote or escape it". Options (PO question): literal text, as `glob.glob("a b*")` and Xonsh (touches the scanner and the docs).

## 165. `[[ … ]]` runs in bash

`[[ … ]]` as a command: xoxo scans it, expands each operand by its own rules, and runs `bash --norc --noprofile -c '[[ … ]]' bash ARGS…`, each operand as `"$N"` if it was quoted and `$N` if not. The status and stderr are bash's. A non-integer operand of `-eq` etc. is xoxo's error, before bash (it closes bash's arithmetic on values).

Options: reimplementing `[[` (a second copy of bash's rules, never quite the same); the raw text to bash (bash's `$(…)`, no `@(…)`); `source-bash` (an environment dump per test). By: the PO.

## 176. A destination per thread in a threaded function alias

Inside a function alias that runs in Xonsh's thread (decision 137), a form that swaps descriptors 0–2 changes the thread's descriptors only: the commands it starts get them as `/dev/fd/N` redirections, and `sys.stdin`, `sys.stdout` and `sys.stderr` follow through per-thread dispatchers (Xonsh's for the outputs, xoxo's for the input). The terminal stays the process's.

Options: an error with a hint (the first build); the process-wide swap (races with the pipeline).

## 179. No echo between commands

In the REPL the terminal's ECHO is off from the end of a command to the start of the next: through the job notices, the prompt's computation, prompt_toolkit and its exit, and an empty input. It is turned on just before a command runs and when the loop ends.

Options: off again as soon as `prompt()` returns (the race narrows, stays); off for an empty input only. Why: held Enter under a slow prompt (Starship) gives one prompt per Enter and no blank lines; prompt_toolkit restores at its exit what it found at its entry.

## 183. Ancestor paths are a separable part

`cd \a\b` goes up by ancestor names. The feature is `runtime/ancestor_path.py` and `completion/providers/ancestors.py`, reached through `BUILTIN_SPECS["cd"]` and `wrap_cd`; the candidate kind `"ancestor"` is in the core.

Options: a `config` switch now; a plugin interface now. Why: the PO wants it loadable by the user later; two hooks are what a loader would register.

## 185. A builtin's help is its section of the builtins page

`help` shows a builtin's section of `../docs/builtin_unix_commands.md`, then its parser's `format_help()`, else its docstring. Options: the parser's help, else the docstring (most of xoxo's builtins have none). Why: the page is the builtins' one home and has every builtin.

## 188. A failure raises where its `Result` is dropped

A failed `Result` raises `CommandError` where the code drops it: the value of an expression statement (a U statement, `![…]`, `$[…]`, `j.wait()`, a call that returns one) and the last operand of a dropped `&&`, `||`, `and` or `or`. Not where it is tested (`if`, `while`, `not`, `! p`, an operand of a chain but the last) or used (assigned, passed, returned, stored). `$(…)`, `${ … }` and `@$(…)` always raise. The position is read from the text, the value checked when it runs. At the interactive top level the same rule applies: a failed `Result` is displayed, then raises; the prompt prints nothing more and skips the rest of the input.

Options: Xonsh's (the last operand that ran decides, an assignment raises); only U statements; only where the text shows a `Result`. Why: one rule for every form; bash's `set -e` for chains; positions are lexical, so no `if myfunc` trap; a line runs as in a script. By: the PO.

## 196. No "feature ownership" rule

The docs and hints say what to write (`os.umask(0o22)`, `n = n + 1`), not that a feature "is Python's". Each form refused stays refused for its own entry's reason. By: the PO.

## 197. `<(L)` is a temp file

`<(L)` in a U word runs `L` to completion (as `$(…)`) with its stdout in a temp file, and stands for that file's path; the file is removed when the command that names it ends. A failed `L` raises as `$(…)` does, before the command runs. `>(…)` stays reserved. In `[[ … ]]` the file goes only with the session's temp dir.

Options: bash's stream (a FIFO fed by a thread from a background `L`: concurrent, `L`'s status lost); a refusal. Why: xoxo's failure rules need `L`'s status; Xonsh passes no descriptor to a child.

## 198. `@name` in a word

`@name` and `@name(args)` are `@(name)` and `@(name(args))` at the start of a word or after a closing quote, and only when the word then ends or a quote opens. Text glued to them is an error (`@types/node`), not a literal. The first word of a statement stays literal.

Options: `.attr`, `[…]` and a second call after the name (`@x.y`): an error whose hint gives `@(…)`; bare text read as literal when it cannot be a name: refused, a word must not change meaning with its last character. By: the PO.

## 199. The glob qualifier `n` is natsort's order

`n` sorts with `natsort.natsorted`'s default algorithm, on the matches in code-point order. Options: `os_sorted` (locale, case and platform dependent); zsh's own order (leading zeros differ). By: the PO.

## 200. `=NAME` in a word

A U word that is `=` and a name (`[A-Za-z_][A-Za-z0-9_.+-]*`, unquoted, the whole word) is the path of the program NAME on `$PATH`, as zsh's `EQUALS`: aliases and builtins are skipped, no program is an expansion error. `=`, `==` and other `=…` words stay text, and so do operands of `[[ … ]]`. `=(L)` is an error whose hint is `<(L)`, a temp file already (decision 197).

Options: zsh's error for `==` (breaks `[ a == b ]`); a name starting with a digit (`x =3` would look up `3`). By: the PO (asked for zsh's).

## 201. Values at the prompt

A displayed value goes through rich: Python syntax, a container one item per line when it does not fit the terminal's width, colors; a list or tuple of dicts with scalar values, or of equal-length rows of scalars, is a table. `config.pretty = False` is Python's `repr`. Scripts display nothing.

Options: `pprint` (hanging layout, no tables); Xonsh's IPython `pretty` (same layout); JSON (`true`, `null`, tuples lost: not Python); own code (width and table rules to keep). Why: the layout the PO asked for, from a maintained library, imported at the first display.

## 202. Structured values on stdin are JSON

On the left of `|$` and the right of `<|`, a dict is one line of JSON, and in another iterable an element that is a dict, list or tuple is a line of JSON (JSON lines: `@ rows |$ jq .name`). The other rows of Conversions are unchanged.

Options: one JSON array for a list of containers (a list is one line per element everywhere else); `str()` (Python's repr, which no tool reads).

## 203. Subshells and groups as stages of a pipeline

`( L ) | c`, `a | { L }`, a list alias as a stage, and `( L ) &` run as a function-alias stage does (decisions 137, 176): in Xonsh's thread with the stage's streams, each in a subshell of its own, a group and a function alias too (bash runs every stage in one), taken when the pipeline is built, as a fork would. The cwd and the umask are the thread's on Linux; elsewhere they are the process's and `cd` is an error.

Options: refuse (the first version); a child xoxo process (loses the session's Python values); the process's cwd on every system (stages that run at once saw each other's `cd`).

## 204. Bytes, streaming and structured output

`Result.raw_out` and `.raw_err` are the captured bytes (Xonsh's names). `Job.lines()` and `.chunks()` give a job's stdout as it is written, and keep none of it: `.out` is then an error, and a long stream takes constant memory (stderr is kept). At the end they wait and raise as `$(…)` does; closed early, they terminate the job, as a closed pipe would. `Result.parse(parser=None)` is jc's parse of `.out`, by the parser named or by jc's magic on the last command's argv; none is a `LookupError`; jc is optional.

Options: a `str` subclass for `$(…)` that knows its command (`.strip()` returns a plain `str`: lost at once); a capture flag (`$(L |-j)`: jc in the syntax); `None` for an unknown command (fails later, far from the cause).

## 205. No caching `execx` code

Not worth the trouble. For things like atuin or zoxide, write the init code to a file and `source-xonsh` it in rc.xo (caching in upcoming PR to Xonsh).

## 206. No per-thread descriptor table

A thread that runs a stage or a subshell shares the process's descriptors: no `os.unshare(CLONE_FILES)`. Redirections stay those of decisions 3 and 176.

Options: `CLONE_FILES` (Linux): a `dup2` in the thread would reach only that thread and its children, which would replace decision 176's `/dev/fd/N` redirections and decision 3's swap of the whole process for a stage. Why: Python objects hold fd numbers and move between threads. A socket that a global `requests.Session` pools during a stage, or a file that `logging.FileHandler(delay=True)` opens there, is later used from the main thread, where the same number names another file. Also, the copy keeps other stages' pipe ends open (the reader gets EOF only when the thread ends), and fds that other threads open later are missing from it. By: the PO (2026-12-21).

## 207. Exported locals are cells, seen by Xonsh through its own dict

A function's exported local stays a Python local: the thread's stack of layers holds its closure cell, so the function, its callees and the children share one value. The stack is read inside Xonsh's `InternalEnvironDict`, between its thread-local layer and its global one (`runtime/xonsh_env.py`), and Xonsh's own writes go through it. `@.env.swap` is such a layer too, and a subshell is a layer above copies of its callers'. The session's globals that are variables are read under all layers, so a subshell's own `$X = v` comes before the global, where the design note had it after (`( $x = 2; echo $x )` after `x = 1` would print 1). The exported globals that can change in place are copied when a subshell starts, into a layer under the others, so that `XPATH.append(…)` stays in it. For bare names, the compiled code guards each read of a global (`compiler/guard.py`).

Options: `Env.swap(overlay=…)`, as the design note says: an overlay wins over `NAME=v cmd`, and a write goes under it to the global layer (a `cd` in a subshell would set the outer `$PWD`); values copied to the environment before each command (two stores to keep in step); a globals mapping that looks at the exports first, instead of the guard (11× on every global read, export or none).

## 208. Python statements in a body

A line of a body (`( … )`, `{ … }`, `$(…)`, etc.) starts in U. After `;` only an explicit `$ ` or `@ ` carries over; Python recognized without `@ ` ends at its `;`. After the colon of a header the block is P, as everywhere.

Options: carry any mode, as at the top level (`( x = 2; locale )` would be a Python error); carry nothing (`( @ x = f(); a, b = x )` would be an error, though `@ ` reads as extending to the right); a shorter keyword list in a body, so that `$(import a.png)` runs ImageMagick (one more list to learn, for a few names that `$ ` already reaches). Why: a body is mostly commands, and the closest enclosure decides. By: the PO (2026-12-22) for the block after a header and for `@ `; the rest is ours.

A body that holds a Python statement or a `:=` is a nested function placed before the statement that holds the form (inline for a `{ … }` that is a whole statement); one of commands only stays a lambda per list. Option: one expression built with `:=` (no `for`, `with` or `try`).

When the opener's line opens a block, its first statement gives the body's base column: else the first line of the block would be the base.

## 209. `NAME=word` assigns a string

As a U statement, `x=3` is `x = "3"`: the scope of a Python assignment, never exported by itself. By: the PO (2026-12-22).

Options: an error, as before (a Python assignment typed without blanks silently gives a `str`); the shell's variable even in a function, as bash (`$ x=3` and `$ x = 3` would bind two different variables). `x==3` stays an error: bash assigns `=3`.

## 210. What a subshell sources or aliases is in tables of its own

A subshell, stage or job has a copy of the alias table, and the files that it sources run in a namespace of its own, laid over the session's: it holds what they bind, and reads the rest from the body and the session. By: the PO (2026-12-22) for the effect.

Options: put the session's namespace and aliases back at the end (a job's would show in the shell while it runs, and what the user defines meanwhile would be lost); a full copy of the namespace (what a function of the session writes with `global` would not be seen after); refuse `alias` and `source` there.

## 211. The prompt's mode marks are replaced by xoxo

`{statement_mode}` and `{cursor_mode}` in the text of `config.prompt` become `$` or `@` at each keystroke. The user's function runs once per prompt.

Options: the user's function called at each keystroke, with the two modes as arguments or variables (more general; but prompt_toolkit asks for the prompt 7 to 85 times per render, so each user would need a cache for Starship, and a function that raises would do so at each key); a setting that chooses between the two (the same costs, and one more thing to learn). Why: close to Xonsh's `{fields}`, and errors show once.

## 212. xoxo depends on its own branch of Xonsh

The dependency is a tag `xoxo-DATE` of `github.com/nahoj/xonsh`, on the branch `xoxo_patches_rolling_rebase`: Xonsh's `main` and the fixes sent or to be sent to it (`backlog_xonsh/xonsh.md`). A bug of Xonsh is fixed there, not worked around in xoxo; a patch of Xonsh in `runtime/` is for what xoxo wants different.

A tag, not the branch: the branch is rebased, and a commit that no ref holds can disappear from GitHub, which would break the older versions of xoxo. The tags are never moved or deleted.

Cost: xoxo cannot be published on PyPI, which refuses a direct reference, until a Xonsh release has the fixes.

## 213. A value with no text form is refused where xoxo writes the environment

`$X = [1]`, `TZ = ZoneInfo(…)`, `export x`, `@.env.swap(…)` raise at once. By: the PO's suggestion (2026-12-28). A global that is a variable by its name alone (`EDITOR = [1]` where `EDITOR` was inherited) is still reported when a command starts: Python binds it in a plain dict, and nothing of xoxo runs then.

Options, for that global: a check after each top-level statement (the global is bound already: the next commands fail all the same, unless the old value is put back); commands get the inherited value (silent). For all: `str()`, as Xonsh (`<function f at 0x…>` in a child's environment).

## 214. `__file__` is a global set while the file runs

As Xonsh's `source`: all files share one namespace, so it is set before a file runs and put back after. A function of a sourced file that reads it when called gets its caller's, or a `NameError`.

Options: a constant put in by the compiler (right in functions, as each Python module's own; but `globals()["__file__"]`, `$__file__` and `exec` would not see it).

## 215. A subshell's names start with their outside value

`( P=$P:/x; cmd )`, `( n = n + 1 )`: a name that a subshell's body binds has, until then, the value it has around the subshell. In a function, a read before the assignment stays Python's error.

Options: Python's rule for functions, as before (common shell lines fail); the outside value only in the value of the assignment (`( echo $P; P=2 )` fails, and a name assigned under a condition may have none). Why: a subshell stands for a copy of the shell, and that is what a fork gives.

## 216. The value of `local -x X = v` reads the `X` around

In `v`, `X` is the function's own if it has a value, else the one outside; a read before the statement stays an error.

Options: the outside value from the function's start, as a subshell (two rules for a function's locals, depending on a statement further down; and `local -x X` alone would have to unset `X`, as in bash, or keep the value, as in dash). When `X` is a local of a function around, `v` raises: only code outside the function can read that one.

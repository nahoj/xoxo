# Decisions

What is not done, and the reasons and options that do not fit in a comment or a test (AGENTS.md says what goes here). Code, tests and docs cite an entry as "decision N". Numbers are not reused: a gap is a deleted entry.

An entry states what is built or refused. Before changing a behaviour, search here for it.

    ## N. Topic

    The choice, in a line or two. Options: the others, if worth naming. Why: the reason.

## 1. Running on xonsh

Bypass `Execer`; own Python AST; call only `run_subproc(…, captured="hiddenobject")`. xonsh's `Execer` stays `XSH.execer` for xonsh code.

Why: no xonsh parser on the path; two front ends on one execer are avoided.

## 2. Stream wiring

Captures, `2>` over every command, stdin values: redirections to temp-file paths. Never xonsh's capture modes.

Why: avoids xonsh's threadable/PTY guessing; one mechanism.

## 3. Current destination

fd 0/1/2 swap with `dup2` for the dynamic extent; flush `sys.stdout` before each pipeline. No `ContextVar`/`sys.stdout` proxy, except in a function alias's thread (decision 176).

Why: covers children, `print` and aliases at once. Output of other user threads during a capture goes to the capture.

## 4. REPL

Own prompt_toolkit `PromptSession`; reuse xonsh's terminal and job control only.

Why: `PromptToolkitShell` is tied to the execer.

## 5. History

prompt_toolkit's defaults only (`FileHistory`, `AutoSuggestFromHistory`, its search); no xonsh history backend, nothing beyond (the PO uses atuin).

## 6. Python version

`>=3.13`. 3.12 dropped on 2026-11-18; 3.13 is run by the suite, not by `-m perf`.

Why: PEP 701 lexing matches `ast.parse` on both versions.

## 8. `L &`

`&` only on a statement that is one pipeline of commands, and for `!(p)`. `a && b &` and `( … ) &` are errors.

Why: the cwd is process-global and there is no fork.

## 26. `await`, `yield`, `:=` in a function side or `$(…)`

Compile error.

Why: lambdas would misbehave silently.

## 28. `2>&1`, `1>&2` order; group redirections

`2>&1` merges into wherever stdout finally goes, whatever the order (xonsh): `2>&1 > f` differs from bash. `1>&2` goes to the stderr the command started with: `2> f 1>&2` sends stdout to the terminal (bash: to `f`). Groups apply their redirections in the written order, as bash.

Why: xonsh's semantics, pinned by compat tests. Rewriting `2> f 1>&2` into `> f 2>&1` fixes a spelling nobody writes; copying xonsh's order into groups would copy a deviation into new code.

## 33. `&` followed by text

`&` ends a statement as `;` does, so `L1 & L2` runs `L1` in the background and then `L2` (bash). The typo `make 2> &1` stays an error: a redirection with no target, whose hint is `2>&1` without spaces.

Options: an error for any text after `&`. Why: a U `&` has no other reading, and the typo is caught by the missing target. By: the PO.

## 39. Arrow lambdas

Not built (error "not implemented yet"). When built: `x => expr` is `lambda x: expr`, with `lambda`'s precedence.

## 46. Redirections xonsh cannot run

Compile errors "not implemented yet": stdout redirected on a command followed by `|`/`|&` (`a > f | b`), stdin redirected after one, one fd redirected twice in a command. A written redirection overrides the wiring of `|&`, captures and stdin values for its fd.

Why: xonsh refuses them at run time, after earlier statements ran; a static error has carets. `2>&1 >/dev/null | b` is `@ $(a |-eO) |$ b`.

## 58. Decorator aliases

Not supported. `@name` followed by more text on the line is an error whose hint gives the xoxo form (`@json curl …` → `curl … |> json.loads`). xonsh's own `@…` aliases are removed from `XSH.aliases` at backend start. Python decorators alone on their line are P.

Why: their roles (capture mode, failure mode, output conversion) are covered by capture forms, failure rules and value pipes; keeps `@name` free.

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

Two places, by the layer a builtin needs. The ones written over the interpreter (`alias`, `unalias`, `help`, `set`, `shopt`, `source`, `source-xoxo`) are the package `interpreter.builtins`, which `interpreter.startup` alone imports to register them. The ones written over xonsh's tables (`cd`, `jobs`, `fg`, `bg`, `command`) are `runtime.xonsh_builtins`, with their pure rules in `runtime.jobs`, `runtime.command_builtin` and `runtime.ancestor_path`.

Why: only `runtime.xonsh_*` may import xonsh, `runtime` may not import `interpreter`, and `completion` reads `runtime.ancestor_path`. By: the PO.

## 119. `@.`, the session object

xonsh's spelling `@.` is kept, but xoxo's own object stands behind it, not xonsh's `XSH`: `@.env`, `@.imp` and `@.lastcmd`; any other attribute is an `AttributeError` naming these. It is read only where a Python operand starts (after an operand `@` stays matmul).

Options: expose `XSH`: xonsh's internals would become xoxo's API, `@.ctx.clear()` could remove `__xoxo__`, and xonsh objects would appear where xoxo has its own. By: the PO.

## 123. Editors through one language server

Editor support is the language server `xoxo-lsp` (pygls, stdio) and nothing else for now: no editor plugin, no TextMate or tree-sitter grammar. Same repository and distribution; pygls only in `xoxo.lsp`; nothing imports `xoxo.lsp`; no user code runs (P2). The server does what is cheap from the text: no references across files (`scope="file"`), no rename of imported, builtin or other-file names, no semantic tokens `range` or `delta`, no hover-time project index.

Options: a separate repository (would freeze internal modules into a versioned API); a TextMate grammar (a second grammar); jedi's project scope (parses every `.py` file; `.xo` files are not Python to it). By: the PO.

## 135. String aliases are xoxo U

A string alias is compiled when set and runs in the session's namespace. A command alias replaces the command, a pipeline alias is spliced into the user's pipeline, a list alias runs as a group when it is the whole pipeline. A text may end in `|`, `|&`, `&&`, `||` or `;` (the user's words are the command after it) or in a blank (the next word is an alias too).

Options: bash's textual expansion before parsing: the scanner and highlighting would depend on the alias table, and a file compiles whole before its `alias` lines run. A list alias as a stage of a pipeline is an error (a thread would send its commands' output to the terminal).

## 137. Function aliases

xonsh's protocol (`aliases[k] = f`, `@aliases.register`). Alone as the whole pipeline, xoxo calls the function on the main thread as a group: destination, terminal and nested commands as in `{ L }`; exceptions propagate. As a stage of a pipeline, `&` or `!(…)`: xonsh's thread, its exception reported by xoxo, and the commands it starts get the stage's streams as `/dev/fd/N` redirections. Only a user's `FuncAlias`; builtins and other callables stay xonsh's.

Options: xonsh's mechanism as is: its commands follow the stage only when its threadable predictor says so, and read the process's stdin (`mise doctor | head` printed everything).

## 139. Extended globs

None, and no `config.extglob`: an option cannot switch a syntax on (the scan never depends on run-time state), and `@(` is always Python. `*.@(py|md)` gets a `hint:` line. Options: `?(…)`, `*(…)`, `+(…)`, `!(…)` always extended globs, no `@(…)`: costs a scanner frame, highlighting and completion inside, and without `@(…)` it is half of bash's. By: the PO.

## 143. `$PWD` follows the real directory

`sync_pwd()`: when `$PWD` is not an absolute path naming the directory `os.getcwd()` names, it becomes `os.getcwd()`; otherwise it keeps its symlinks. Run before each prompt, in `cd`, `pushd`, `popd`, `dirs`, and when xoxo reads `$PWD` or starts a command. An assignment of another directory lasts until the next read. `on_chdir` is not fired for a bare `os.chdir`.

Options: fire `on_chdir`; sync only when `getcwd()` changed since the last sync (an assignment would last, as in bash). Why: the kernel's cwd is the real state.

## 144. `$?` after a Python statement

A top-level statement that runs no command and ends without an exception sets `$?` to `<returncode=0>` after it ended, so `print($?)` still sees the failure. The same when the statement ran commands that did not raise (`r = ![false]`, `if $ false: …`). An exception keeps the failure's status.

Options: such a statement leaves the status of the last command it ran outside a condition (bash's rule for compound commands; needs a counter per statement). Why: the prompt (`on_postcommand`, starship) must not show a failure for a statement that succeeded.

## 145. xoxo's builtins alone run without xonsh's pipeline

A builtin of `define_builtin` or `define_source` that is alone in a whole pipeline runs as a function alias does alone (decision 137). In a pipeline, with `&`, after `command`, or replaced by the user's entry, it stays in xonsh's pipeline. xonsh's own builtins in `MAIN_THREAD_BUILTINS` take the same path (an allowlist, each read for `spec`, `stack` and the terminal).

Why: xonsh's pipeline costs about 2 ms per command for a callable alias; 300 `alias` lines 0.91 s → 0.26 s.

## 147. The placeholder of a value pipe is `it`

Options: `_` (Coconut's implicit lambdas): it collides with the throwaway variable, `case _:`, gettext and the REPL's last value.

## 148. Coconut and xonsh syntax xoxo does not take

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]` (they collide with `$(` and `$[`). Left for later, compatible with the grammar: starred and none-aware pipes, composition `..`, none-aware operators, implicit lambdas. Not planned: implicit application `f x`, operator functions, pattern matching, `data`, `where`, tail call optimization. From xonsh: `${expr}`, macros, `?`/`??` help suffixes, backquote globs (`g"…"` instead), `and`/`or` between commands, the `e>o` redirections, `@$(…)`. The errors carry a hint that names the xoxo form.

## 149. `$?` is a `Result`, and it does not compare with an `int`

`Result == int` raises `TypeError` ("use `.returncode`"); `$LAST_RETURN_CODE` is the `int`. Options: an `int` (then `if $?:` would mean failure, the opposite of `if $ cmd:`).

## 150. Left out, and not specified on purpose

Left out, none needed by the design: a `lines` helper, `$'…'`, `>(…)`, streaming P stages, groups as stages of a pipeline, captures in the middle of a pipeline, a short form for an env var holding a command (`@(shlex.split($EDITOR))` says it), sugar for `$EDITOR`-style words. `Job` is not awaitable: the language waits implicitly. The order in which a pipeline's commands start is not specified. Builtins, job control, history, the prompt and the error-raising options belong to the runtime and have no syntax.

Why: each is a feature to add when someone needs it, compatible with the grammar.

## 151. xonsh's variable-pattern lookup is replaced

`runtime/xonsh_env.py` replaces `Env._find_var_pattern` with a version that answers as xonsh's does but scans only what can hold a `VarPattern` (the 2 defaults that are one, and `_d` once a pattern was stored in it). `test_xonsh_compat` fails when xonsh's method or writers change.

Options: a fix in xonsh, xoxo pinning the release (an agent cannot make the pull request); a cache keyed on the key (the same tracking, more memory). Why: a write outside the defaults cost 385 us and `Env()` 15 ms; now 9 us and 1.3 ms. Remove the module when xonsh keeps the pattern names itself.

## 152. p-strings in P

`p"…"` works in P as in xonsh: the value is `pathlib.Path(backend.expand_path(s))`, so the expansion is xonsh's by construction. A plain `Path`, not `XonshPathLiteral` (no `.cd()`). A p-string next to another string on a line is a scanner error. In a word, a p prefix glued to a quote is an error.

Options: xoxo's word rules (`$NAME`, `${NAME}`, unset is an error, `~` as in a word): changes only `semantics.path` and the docs. With xonsh's, `~` reads the process's `HOME` while a word's reads xoxo's `$HOME`. By: the PO (asked for "like xonsh").

## 157. Blanks in a g-string

An unquoted blank or `;|&<>` in a g-string is an error, hint "quote or escape it". Options (PO question): literal text, as `glob.glob("a b*")` and xonsh (touches the scanner and the docs).

## 165. `[[ … ]]` runs in bash

`[[ … ]]` as a command: xoxo scans it, expands each operand by its own rules, and runs `bash --norc --noprofile -c '[[ … ]]' bash ARGS…`, each operand as `"$N"` if it was quoted and `$N` if not. The status and stderr are bash's. A non-integer operand of `-eq` etc. is xoxo's error, before bash (it closes bash's arithmetic on values).

Options: reimplementing `[[` (a second copy of bash's rules, never quite the same); the raw text to bash (bash's `$(…)`, no `@(…)`); `source-bash` (an environment dump per test). By: the PO.

## 176. A destination per thread in a threaded function alias

Inside a function alias that runs in xonsh's thread (decision 137), a form that swaps descriptors 0–2 changes the thread's descriptors only: the commands it starts get them as `/dev/fd/N` redirections, and `sys.stdout`/`sys.stderr` follow through xonsh's per-thread dispatchers. `sys.stdin` and the terminal stay the process's.

Options: an error with a hint (the first build); the process-wide swap (races with the pipeline).

## 179. No echo between commands

In the REPL the terminal's ECHO is off from the end of a command to the start of the next: through the job notices, the prompt's computation, prompt_toolkit and its exit, and an empty input. It is turned on just before a command runs and when the loop ends.

Options: off again as soon as `prompt()` returns (the race narrows, stays); off for an empty input only. Why: held Enter under a slow prompt (Starship) gives one prompt per Enter and no blank lines; prompt_toolkit restores at its exit what it found at its entry.

## 183. Ancestor paths are a separable part

`cd \a\b` goes up by ancestor names. The feature is `runtime/ancestor_path.py` and `completion/providers/ancestors.py`, reached through `BUILTIN_SPECS["cd"]` and `wrap_cd`; the candidate kind `"ancestor"` is in the core.

Options: a `config` switch now; a plugin interface now. Why: the PO wants it loadable by the user later; two hooks are what a loader would register.

## 185. A builtin's help is its section of the builtins page

`help` shows a builtin's section of `docs/builtin_unix_commands.md`, then its parser's `format_help()`, else its docstring. Options: the parser's help, else the docstring (most of xoxo's builtins have none). Why: the page is the builtins' one home and has every builtin.

## 188. A failure raises where its `Result` is dropped

A failed `Result` raises `CommandError` where the code drops it: the value of an expression statement (a U statement, `![…]`, `$[…]`, `j.wait()`, a call that returns one) and the last operand of a dropped `&&`, `||`, `and` or `or`. Not where it is tested (`if`, `while`, `not`, `! p`, an operand of a chain but the last) or used (assigned, passed, returned, stored). `$(…)`, `${ … }` and `@$(…)` always raise. The position is read from the text, the value checked when it runs. At the interactive top level the same rule applies: a failed `Result` is displayed, then raises; the prompt prints nothing more and skips the rest of the input.

Options: xonsh's (the last operand that ran decides, an assignment raises); only U statements; only where the text shows a `Result`. Why: one rule for every form; bash's `set -e` for chains; positions are lexical, so no `if myfunc` trap; a line runs as in a script. By: the PO.

## 196. No "feature ownership" rule

The docs and hints say what to write (`os.umask(0o22)`, `n = n + 1`), not that a feature "is Python's". Each form refused stays refused for its own entry's reason. By: the PO.

## 197. `<(L)` is a temp file

`<(L)` in a U word runs `L` to completion (as `$(…)`) with its stdout in a temp file, and stands for that file's path; the file is removed when the command that names it ends. A failed `L` raises as `$(…)` does, before the command runs. `>(…)` stays reserved. In `[[ … ]]` the file goes only with the session's temp dir.

Options: bash's stream (a FIFO fed by a thread from a background `L`: concurrent, `L`'s status lost); a refusal. Why: xoxo's failure rules need `L`'s status; xonsh passes no descriptor to a child.

## 198. `@name` in a word

`@name` and `@name(args)` are `@(name)` and `@(name(args))` at the start of a word or after a closing quote, and only when the word then ends or a quote opens. Text glued to them is an error (`@types/node`), not a literal. The first word of a statement stays literal.

Options: `.attr`, `[…]` and a second call after the name (`@x.y`): an error whose hint gives `@(…)`; bare text read as literal when it cannot be a name: refused, a word must not change meaning with its last character. By: the PO.

## 199. Glob qualifiers

A `(…)` glued to the end of a word is a list of zsh's qualifiers `N D . / @ * F ^ - n` (language reference, Expansion, step 4). It makes the word a glob, and a letter outside the set is an error that names it, so no `(…)` that worked changes meaning. `^` and `-` toggle, as in zsh. `n` is `natsort`'s default order on the code-point order (a new dependency, imported on the first `n`), whose leading zeros differ from zsh's.

Options: `os_sorted` (locale, case and platform dependent: refused); `*.(py|md)`, `o`/`O`, `[a,b]`, `e:…:`, `+func` (not done yet: the first is an error "not implemented yet", the others "not a glob qualifier"). By: the PO.

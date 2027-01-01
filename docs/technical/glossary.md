# Glossary

The words xoxo's docs, code and tests use, one meaning each. When a name in the code differs, it is given in parentheses. A new term, or a term used with a new meaning, is added here first.

## The language

**U, P**: the two kinds of text. U (Unix) is read like a shell; P (Python) is read like Python. Which one a piece of text is depends only on the text before it, never on what is defined (rule 1, "lexical modes").

**Mode**: whether the text being read is U or P.

**Default mode**: the mode of a statement that does not say: U at the top level, P inside a block. `@@` alone on the first line of a file makes it P at the top level.

**Statement start**: what decides the mode of a statement: `$ `, `@ `, a Python keyword, an assignment, a first word with a `(` in it, else the default mode.

**Sigil**: `$` introduces U, `@` introduces P, `!` asks for a process object (`![…]`, `!(…)`).

**Open form**: `$ ` or `@ ` with a space: switches the mode up to the end of what can follow. Only where an expression starts and nothing comes after it.

**Delimited form**: a form with brackets, used inside something else: `$(…)`, `${ … }`, `![…]`, `$[…]`, `!(…)`, `@(…)`.

**Command**: one program or builtin with its words and redirections, and optional `NAME=value` prefixes (`UCommand`).

**Word**: one argument of a command as written. After expansion a word can give zero, one or several arguments (globs, braces, lists).

**Expansion**: turning words into arguments: variables, `$(…)`, `@(…)`, `~`, globs, braces. Done when evaluation reaches the command.

**Pipeline**: commands, subshells or groups joined by `|` or `|&`, running at the same time (`UPipeline`). Its value is a `Result`.

**List**: pipelines joined by `&&` and `||` (`UList`). A U statement is a list.

**Operand**: one element of a list, between `&&` and `||`.

**Group**: `{ L }`: `L` run in the current context (`Compound`).

**Subshell**: `( L )` (`Compound`): changes to the working directory, the environment, the aliases and Python names do not outlive it. `$(…)`, `<(…)`, and a stage or job that runs Python code also run in one. xoxo does not fork for it.

**Shell**: the main shell or a subshell, where the difference with the session matters.

**Exported local**: a local of a function that the functions it calls and their commands see until the call ends (`local -x`, or `$x = v` or `export x` of a local).

**Shell variable**: `PATH`, `PWD`, `OLDPWD`, `CDPATH`, `HOME`: what decides what the shell does. No Python global holds it, and each shell has its own.

**Process variable**: `LANG`, `TZ`, `LC_…`: what decides what the process does. No Python global holds it, and the process has one value, the main shell's: `os.environ`, the locale and the time zone follow it.

**Body**: the statements inside a subshell, a group or a form (`Body`).

**Stream pipe**: `|` and `|&`: commands connected by OS pipes.

**Value pipe**: `|>`, `<|`, `|$`: the left side ends, its value is passed to the right side.

**Function side**: the P side of `|>` or `<|`: a callable, or `.attr` shorthand.

**Capture**: collecting output as text instead of letting it reach the current destination: `$(…)`, `${ … }`, capture flags (`![… |-oe]`).

**Capture flags**: a word like `-o`, `-e`, `-oe`, `-eO` after a `|`, last before the closing bracket of `$(`, `![`, `!(`: which streams are captured (lowercase adds a stream, uppercase removes it).

**Uncaptured form**: `$[L]`: `![L]` with its stdout and stderr on the shell's own, whatever captures or redirections surround it: output that no caller can capture.

**Current destination**: where the stdout of commands goes when nothing in the text says otherwise: the terminal, a capture buffer, or the file of a redirected subshell or group. Dynamically scoped: it also applies to commands run from functions called meanwhile.

**Wiring**: where the stdin, stdout and stderr of a pipeline go, as read from the operators around it.

**Process object**: a `Result` or a `Job`.

**`Result`**: the outcome of a finished pipeline or list: `.returncode`, `.pipestatus`, `.out`, `.err`; true when the return code is 0.

**`Job`**: a started pipeline that is not waited for (`!(p)`, `p &`); `.wait()` gives its `Result`.

**Converter**: a method of a process object that reads its captured stdout as a value (`.json()`); `@converter` adds one.

**Failure**: a `Result` whose return code is not 0. A failure raises `CommandError` when it is dropped (see **Dropped**), and a failed `$(…)` always raises; at the prompt too (silently at the top level).

**Dropped**: a `Result` that is the value of an expression statement, or of the last operand of a dropped `&&`, `||`, `and` or `or`; not tested (`if`, `not`, a non-last operand, `! p`) nor used (assigned, passed, returned, stored).

**`$?`**: the `Result` of the last pipeline that ended.

**Display**: printing the value of a statement at the prompt; only for P values that are not `None`.

**One-line block**: compound statements nested on one line: `for f in fs: if f.is_file(): $ wc -l @(f)`.

**Alias**: a command name that runs something else: a string alias (xoxo U-text), a list alias (words), or a function alias (a Python callable).

**Builtin**: a command run inside xoxo, not as a program (`cd`, `alias`, `exit`, …).

**p-string**: a Python string with a `p` prefix (`p"~/x"`, `pf"{d}/x"`), whose value is a `pathlib.Path` with `$NAME` and `~` expanded as Xonsh does. P only: in a word it is an error.

**g-string**: a glob in P (`g"*.py"`, `gp"…"`) whose content is a word: the list of the paths that match, `[]` when nothing does. P only: in a word it is an error.

**Session object `@.`**: access to the shell's state from P (`@.env`, `@.imp`, `@.lastcmd`).

**rc file**: `~/.config/xoxo/rc.xo`, run at the start of an interactive shell.

## Inside xoxo

**Scanner**: reads the text left to right and decides U and P, with a stack of frames (`syntax.scanner`, `ScanState`).

**Frame**: one level of nesting the scanner is in: a bracket, a quote, a form (`syntax.tokens`).

**Parser**: builds the xoxo AST from the tokens (`syntax.parser`, `syntax.nodes`).

**P region**: a stretch of P text in the AST, kept as source and parsed by Python's own parser (`PRegion`).

**Hole**: the place of a U form inside a P region (`Hole`).

**Lowering**: turning the xoxo AST into a Python AST (`compiler`). Generated code calls the runtime only through the `Ops` object.

**`Ops`**: the runtime's interface for generated code, named `__xoxo__` in every namespace and `O` in tests (`runtime.ops`).

**Backend**: what starts processes and holds the environment, aliases and builtins: an interface (`runtime.backend`) with one real implementation on Xonsh (`XonshBackend`) and a fake in tests.

**Session**: the state of one running shell: backend, `Ops`, `$?`, namespace (`runtime.session`). Not to be confused with a login session on the OS.

**Completion context**: what the cursor is in, as completion sees it (`completion.contexts`).

**Provider**: a source of completion candidates: paths, commands, carapace, Python names, jedi (`completion.providers`).

**Golden table**: the lowering cases of `../../tests/cases/` (`#=`): source text and the exact Python it lowers to, run by `../../tests/compiler/test_lowering.py`.

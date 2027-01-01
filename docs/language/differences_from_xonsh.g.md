# Differences from Xonsh

New to xoxo? Start with [Coming from Xonsh](coming_from_xonsh.md).

*Generated from `docs/language/differences_from_xonsh.toml` by `tools/gen_docs.py`; do not edit. Edit the TOML, then run `uv run python tools/gen_docs.py`.* The same rows can be grouped by reason and filtered in [differences_from_xonsh.g.html](differences_from_xonsh.g.html).

**Domains:** [Habit traps](#1-habit-traps) · [Modes: how a line is read](#2-modes-how-a-line-is-read) · [Running and capturing](#3-running-and-capturing) · [The result object](#the-result-object) · [Failures](#4-failures) · [Words and strings (U side)](#5-words-and-strings-u-side) · [Environment variables](#6-environment-variables) · [Pipes, lists, redirections](#7-pipes-lists-redirections) · [Python side (P)](#8-python-side-p) · [Shell, configuration, scripts](#9-shell-configuration-scripts)

**Reasons**, given in the **why** column (the links group the rows of the HTML page):

- [intent](differences_from_xonsh.g.html#reason-intent): what xoxo is for: lexical modes, left-to-right typing, predictable completion
- [robustness](differences_from_xonsh.g.html#reason-robustness): fail loudly instead of guessing
- [bash/zsh compatibility](differences_from_xonsh.g.html#reason-bashzsh-compatibility)
- [python](differences_from_xonsh.g.html#reason-python): Python's own rule, kept
- [runtime](differences_from_xonsh.g.html#reason-runtime): forced by (or kept from) running on the xonsh runtime
- [simplicity](differences_from_xonsh.g.html#reason-simplicity): one way where xonsh has several

What changes, for someone who knows Xonsh, in what they type and what they get back. xoxo runs on the Xonsh runtime (processes, environment, aliases, builtins, job control), so much of what happens after parsing is the same; the syntax in front of it is not. Xonsh behaviour was checked on Xonsh 0.25 with `xonsh --no-rc`.

**Decisions** gives the numbers (`#n`) of the decisions the row comes from.

A row that is not built starts its xoxo cell with its status: **[in the backlog]**, **[undecided]**, **[not planned]**.


## 1. Habit traps

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
|  | `x` to show a variable | `@ x`<br>`x` alone runs the command `x`; at the prompt only, `@x` and `$X` alone show the value too.<br>`print(x)`, `os.chdir(d)` work as typed: a `(` in the first word means Python. | intent |  |
|  | `!(cmd).out`, `![cmd].out` | `![cmd \|-o].out`<br>`![…]` captures nothing unless a flag asks (`-o`, `-e`, `-oe`); reading `.out` then is an error.<br>`!(…)` is a running `Job` that captures stdout and stderr (`\|-OE` for none), as Xonsh's. | robustness |  |
| output of `!(cmd)` that nothing has asked for | read into memory as it is written: the command never blocks | left in the pipes until `.wait()`, `.lines()` or `.chunks()`: the job blocks once one is full, as a bash coproc<br>`.lines()` and `.chunks()` keep nothing, so `.out` is then an error and a long stream takes constant memory.<br>On Linux a warning names a job that has been blocked for 5 s. | bash/zsh compatibility, robustness | #2 |
| split output into arguments | `@$(cmd)` | **[in the backlog]** Spelling not fixed (`@($(cmd).split())` meanwhile).<br>`@$(…)` at the start of a word is an error; `x@$(cmd)` is `x@` + `$(cmd)`. | intent, robustness |  |
|  | `echo "a\tb"` (tab) | `echo @("a\tb")`<br>Double quotes follow bash: `\t` stays two characters. | bash/zsh compatibility |  |
|  | `echo '$HOME'` (xonsh expands it!) | `echo "$HOME"`<br>Single quotes are literal, as in bash. | bash/zsh compatibility |  |
| `$x` and Python names | `$x` is the environment only: after `x = 1`, `echo $x` prints `$x` | `$x` is looked up as `x` is: locals, enclosing functions, exported locals, globals, then the environment; after `x = 1`, `echo $x` prints `1` (language reference, Variables) | intent, bash/zsh compatibility |  |
| a global named like a variable | after `EDITOR = "vim"`, commands still get the inherited `$EDITOR`: the global is Python's only | a global of an exported name is that variable: commands get `vim`.<br>Another global reaches them only after `$x = …` or `export x` | intent, bash/zsh compatibility |  |
| for one command | `$FOO='bar' cmd` (the value is a Python expression: `$FOO=bar cmd` is a `NameError`) | `FOO=bar cmd`; `$FOO=… cmd` is an error | bash/zsh compatibility |  |
|  | `cmd e> err.txt`, `a>`, `e>o` | `2> err.txt`, `&>`, `2>&1`<br>an error when the word before `>` is exactly `e o a err out all`; `e >f`, `'e'>f`, `x2> f` are ordinary. | bash/zsh compatibility |  |
| `&&`, `\|\|` | between commands; also `and`/`or`; in Python mode `&&` means `and` | between commands only; in P they are errors (write `and`/`or`); a Python operand only as the last one: `make && @ notify()`.<br>`cmd1 and cmd2` is not a chain: `and` and `or` are not operators between commands. | bash/zsh compatibility, robustness |  |
| decorator aliases | `@thread`, `@unthread`, `@error_raise`, `@lines`, `@json`, `@path`… | none (removed from the alias table too): capture is fixed, failures follow the failure rules, output formats are methods of a `Result` or a `Job` (`![cmd \|-o].json()`, `.lines()`, `.paths()`, etc.; your own with `@converter`).<br>`@name text` is an error. | simplicity, robustness | #58 |


## 2. Modes: how a line is read

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| Choosing Python vs subprocess | Per line, by context: if the names of an expression are not defined variables, try subprocess mode; fall back to Python (`ls = 44` turns `ls -l` into arithmetic). | Lexical, never depends on runtime state: top level is U (Unix), blocks are P (Python); `$ ` and `@ ` switch explicitly (language reference, Model and Statements). | intent |  |
| Python statement at top level | just works | Starts with a Python keyword (`import`, `for`, `if`, `def`, `with`, …), a decorator, `NAME = …` / `$NAME = …` / `d[k] += …`, or a first word containing `(` (`print(x)`, `$PATH.append(p)`) → P.<br>Anything else (`x`, `x + 1`, `[a, b]`) needs `@ `. | intent |  |
| Command inside a block | just works (`ls -l` in a `for` body) | needs `$ ` (`    $ ls -l`); a bare `ls -l` in a block is a compile error ("an expression statement must be a call"); also after a header colon on the same line: `for f in fs: $ rm @(f)` (Xonsh guesses there too: `if x: ls` runs `ls`). | intent |  |
| Commands named like keywords | `type`, `import`… guessed (`$XONSH_BUILTINS_TO_CMD`) | always P at statement start; run them with `$ type ls`.<br>`and as in is or` are not keywords there, so `as -o x.o x.s` runs. | intent |  |
| Explicit forms | `$(…)` `!(…)` `$[…]` `![…]` `@(…)` `@$(…)` `${…}` | `$(…)` `![…]` `$[…]` `!(…)` `@(…)`, with capture flags (`$(… \|-e)`, `![… \|-o]`); `${ L }` (bash 5.3's capture without subshell); open forms `$ L` and `@ X` (no closing bracket; only where nothing can follow, language reference, Where things end) | intent |  |
| Several statements on a line | Python rules | `;` separates statements; the next one starts in the mode of the previous one: `@ x = 3; x + 1` is P throughout, `ls; cd src` U throughout. | intent |  |
| `@` | the session object ("conch": `@.env`, `@.imp`, `@.lastcmd`), `@(…)`, matmul, decorators | `@ ` = Python mode, `@(…)` = Python value, `@name` = decorator at the start of a statement (a Python value in a word: see `@` inside a word), matmul after an operand, `@.` = xoxo's session object: `@.env`, `@.imp`, `@.lastcmd` only (not Xonsh's `XSH`: `@.ctx`, `@.shell`… are errors). | intent, runtime | #119 |
| Prompt | `@ ` | `xoxo$$ ` by default (configurable), the two characters saying the mode of the line and at the cursor; docs write examples after `$ `, which pastes as the U sigil | intent |  |

Copying from Xonsh's own documentation: its examples are written after a `@ ` prompt, and `@ expr` happens to be xoxo's Python form, so most Python-mode examples work as pasted.


## 3. Running and capturing

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
|  | `$[cmd]` | `$[cmd]`<br>Same form: the output goes to the shell's own stdout and stderr, even inside a capture.<br>The value is a `Result` (Xonsh: `None`), and it never raises.<br>No capture flags, no `&`.<br>In a U word it is an error (a `Result` is not an argument). | intent |  |
|  | runs a `#!` script as `INTERPRETER ARGS SCRIPT`, after rewriting the interpreter (`/usr/bin/env` dropped, `/bin/X` and `/usr/bin/X` looked up on `$PATH`), the `#!` line split with `shlex` | the kernel runs it, as from bash<br>Works from bash, breaks from Xonsh: `#!/usr/bin/env -S python3 -u` (Xonsh drops `/usr/bin/env` and keeps the rest, so it tries to run a command named `-S`); `#!/home/u/proj/.venv/bin/python` (any interpreter path ending in `python` is replaced by the `python` on `$PATH`, which may be another Python, without the venv's packages).<br>`#!/usr/bin/env python3 -u` fails on Linux, write `#!/usr/bin/env -S python3 -u`.<br>A file without `#!` still runs with `sh` (`.xsh`, `.py`: Xonsh). | bash/zsh compatibility |  |
| run, output to terminal | `cmd`, `$[cmd]` | `cmd`, `$ cmd`, `$[cmd]` | runtime |  |
| run, get a result object, output to terminal | `![cmd]` (`HiddenCommandPipeline`) | `![cmd]`, or `$ cmd` where a value is expected (`if $ git diff --quiet:`)<br>same spelling | runtime |  |
| run, capture stdout and stderr into an object | `!(cmd)` | `![cmd \|-oe]` (`-o` stdout only, `-e` stderr only); `!(cmd)` captures both<br>`![…]` captures only what flags ask, whatever the command (language reference, Capture flags): no threadable guessing, no `@thread`/`@unthread`. | intent, robustness |  |
| capture stdout and stderr as one text | `$(cmd 2>&1)` | `$(cmd \|-e)`; stderr only: `$(cmd \|-eO)` | simplicity |  |
| process substitution | none | `diff <(sort a) <(sort b)`, `cat < <(L)`: a temp file that holds `L`'s stdout, its path the word, removed when the command ends.<br>`L` ends before the command starts (`<(tail -f f)` waits until ^C); a failed `L` raises.<br>`>(…)` is reserved | bash/zsh compatibility, robustness | #197 |
| capture stdout as text | `$(cmd)` | `$(cmd)`<br>Xonsh strips the trailing newline only of single-line output (`'a\nb\n'` stays); xoxo strips all trailing newlines, like bash. | bash/zsh compatibility |  |
| lines of output | `$(cmd).splitlines()`, iterate over `!(cmd)` | `$(cmd).splitlines()`, `cmd \|> .splitlines()` or `![cmd \|-o].lines()`; `!(cmd).lines()` as they come<br>`Result` is not iterable. | simplicity |  |
| background | `cmd &` | `cmd &`; `j = !(cmd)`, `j.wait()`<br>`&` follows one pipeline of commands, subshell or group; `!(…)` holds one pipeline of commands.<br>At the prompt, `cmd &` prints bash's `[1] PID` and later `[1]+  Done …` instead of Xonsh's job dict.<br>A job that runs Python code (`( … ) &`, `f &`) is a thread: `[1]`, no pid; it keeps the stdout and stderr of its start and reads `/dev/null`. | bash/zsh compatibility | #8 |
| `cd` inside a capture | `$(cd /tmp)` changes the shell's cwd | `$(…)` and `( … )` are subshells: cwd, env, dirstack, umask restored (language reference, Subshells) | bash/zsh compatibility |  |
| subshell, group | – | `(cd src && make)`, `( … ) > log`, `( a; b ) \| c`, `a \| { b; c; }`, `( … ) &`, `!<br>( … )`, Python inside: `( x = 2; echo @(x) )` | bash/zsh compatibility |  |


### The result object

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| exit status | `.returncode`, `.rtn` | `.returncode` | runtime |  |
| every status of a pipeline | `.pipestatus` | `.pipestatus` | runtime |  |
| stdout / stderr | `.out` (stripped), `.err`, `.output`, `.errors`, `.lines` | `.out`, `.err` (not stripped; an error when not captured), `.lines()` (a method), `.raw_out`, `.raw_err` (Xonsh has them too) | robustness |  |
| streaming a command's output | iterate a `CommandPipeline` (`itercheck`) | `Job.lines()` and `.chunks()`: `!(tail -f log).lines()`; closing them early ends the job | runtime | #204 |
| structured output | none built in | `.parse()`: jc's parser for the command, or the one named; jc is optional | runtime | #204 |
| truth | true when status is 0 | same | runtime |  |
| `== 2` | equal to its return code | `TypeError` (write `.returncode == 2`) | robustness |  |
| iteration | lines of output | not iterable | robustness |  |
| non-blocking | `!(…)` returns before the end; attribute access waits | `!(…)` returns a `Job`; `.wait()` gives the `Result`; a `Job`'s truth and `Result` attributes are errors (no hidden wait).<br>`![…]` waits. | robustness |  |
| last command | `@.lastcmd`, `$LAST_RETURN_CODE` (interactive only); a Python statement leaves them as the last command set them | `$?` (a `Result`, in P), `$?` as text in U words (`echo $?`); `$LAST_RETURN_CODE` kept equal to `$?.returncode`, in scripts too; a top-level P statement that ends normally resets `$?` to 0 once it ended, as a bash assignment does (T21.11) | bash/zsh compatibility |  |


## 4. Failures

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| A failing command at the prompt | raises silently (`$XONSH_SUBPROC_RAISE_ERROR`, on by default); the rest of the input is skipped | the same: raises silently, `$?` holds the `Result`, the rest of the input is skipped; a displayed `Result` is shown first; a failure in a function keeps its message | bash/zsh compatibility |  |
| … in a script | raises if the *last executed* command of the statement failed: `test -f x && source x` raises when `x` is missing | raises if the *last operand* failed, statically, like bash `set -e`: the same line does not raise | bash/zsh compatibility |  |
| `$(failing)` | raises | raises `CommandError` | robustness |  |
| `![…]`, `!(…)` | `![…]` raises alone and in an assignment (`_SubprocChainRaiseWrapper`), `!(…)` never | a failed `![…]`, `$[…]` or `Job.wait()` raises where its `Result` is dropped (an expression statement); not when it is tested or used (`r = ![false]`, `if ![false]:`) | simplicity | #188 |
| exception type | `subprocess.CalledProcessError` | `CommandError`, a subclass of `subprocess.CalledProcessError`; `from xoxo import CommandError` to catch it by name | python |  |
| script exit status after a failure | 1 | the failed command's status | bash/zsh compatibility |  |
| killed by signal n | status `-n` | `128 + n` (bash) | bash/zsh compatibility |  |
| command not found | status 1; xonsh's message, suggestions, and the system's `command-not-found` | status 127 and one line `xoxo: NAME: command not found` (bash), written where the command's `2>` goes | bash/zsh compatibility, robustness |  |
| tuning | `$XONSH_SUBPROC_RAISE_ERROR`, `$XONSH_SUBPROC_CMD_RAISE_ERROR` | no option: a dropped failure always raises; xoxo pins Xonsh's own to off | runtime | #188 |


## 5. Words and strings (U side)

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| `'…'` | Python string; **`$VAR` expanded**; Python escapes (`'a\tb'` is a tab) | literal, as in bash<br>Matters for jq, awk, sed and regexes. | bash/zsh compatibility |  |
| `"…"` | Python string; `$VAR` expanded; `$(…)` and `@(…)` *not* substituted; Python escapes | bash rules: `$NAME`, `${NAME}`, `$?`, `$(…)`, `@(…)` substituted; only `\\ \" \$ \@` and backslash-newline are escapes | bash/zsh compatibility |  |
| `r"…"`, `f"…"`, `p"…"`, `g"…"` in a command | supported | an error: write `@(f"…")` for a Python string, `@(p"…")` for a path, the word without `g` and the quotes for a glob (at the start of a line: start the line with `@`) | bash/zsh compatibility | #152 |
| Bare `\` | always kept, except at the end of a line: `x\ y` is two words `x\` and `y` | escapes an ASCII character other than a letter or a digit; otherwise kept: `rg \bfoo\b` works | bash/zsh compatibility, intent |  |
| `$UNSET` in a command | left as the text `$UNSET` | error; `${UNSET:-default}` for optional values | robustness |  |
| `${expr}` | environment lookup by Python expression; `${...}` is the env object | `${NAME}` only; `${NAME:-default}`; `${ cmd }` with a space is bash 5.3's capture in the current context | bash/zsh compatibility |  |
| `@(x)` | `str(x)` for anything; a list gives several args; a callable in first position is an alias | str, path, bytes, numbers, iterables (language reference, Conversions); `None`, `Result` and other objects are errors; no callables | robustness |  |
| `pre@(['a','b'])post` | `preapost prebpost` | same | runtime |  |
| `@` inside a word | `user@host`, `@scope/pkg`, `@file` literal | literal except `@(`, a word starting with `@$(`, and `@name`, `@name(args)` at the start of a word or after a closing quote: `@(name)`, `@(name(args))`.<br>`user@host` stays literal; `@scope/pkg`, `@data.json` are errors (quote them), as is `@f"…"` | runtime |  |
| `#` | comment at the start of a word (`echo a#b` prints `a#b`); quirk: not after `;` (`a;#c` runs `#c`) | comment at the start of a word, after `;` too | bash/zsh compatibility |  |
| `=NAME` | literal text | a word that is `=` and a name is the path of that program on `$PATH` (`ls -l =git`), as zsh's; no such program is an error (quote the `=` to keep it).<br>`=`, `==`, `=-x`, `=/x` stay text.<br>`=(cmd)` is an error: write `<(cmd)`<br>zsh's `=cmd`. Aliases and builtins are skipped, as zsh. | bash/zsh compatibility, intent | #200 |
| `~`, `~user` | expanded at the start of a word and after any `=` (`x=~/y`, `--prefix=~/y`), not after `:`; `~nosuchuser` stays as typed | same, but `~name` at the start of a word, for a name that is no user, is an error (quote or escape the `~` to keep it).<br>After an `=` it stays text, and so do `~-`, `~+`, `~N`<br>bash expands `x=~/y` but not `--prefix=~/y`; zsh neither.<br>The error is OSH's `strict_tilde`: a typo in a user name is caught like an unset variable or a glob with no match. | bash/zsh compatibility, robustness |  |
| Globs `* ? [ ] **` | expanded; no match → the pattern is passed as is | expanded, sorted, dot files only with a leading `.`; **no match → error**, but in a word with braces a glob with no match is dropped, the word failing only when none matches; `config.failglob = False`: the pattern is passed as is<br>bash's `failglob` by default, bash's default as an option.<br>With braces, `*.{py,md}` stays usable where zsh fails on the missing `.md`. | bash/zsh compatibility, robustness |  |
| Glob qualifiers `*(.)`, `f(N)` | none (`(` in a word is part of the pattern or a syntax error) | zsh's: a `(…)` at the end of a word restricts and orders the matches (`.` `/` `@` `*` `F` `^` `-` `D` `N` `n`); the word is a glob even with no glob character; any other qualifier is an error<br>`n` is `natsort`'s order, not zsh's (leading zeros differ).<br>`*.(py\|md)` is not implemented yet. | bash/zsh compatibility, intent |  |
| Glob classes `[^a]`, `[[:alpha:]]` | Python's `glob`: `[^a]` is a class of `^` and `a`; `[[:alpha:]]` is no POSIX class | bash's, through wcmatch: `[^a]` is `[!a]`, POSIX classes (`[[:alpha:]]`, `[[:upper:]]*`) | bash/zsh compatibility |  |
| Glob options | `$DOTGLOB`; `**` follows links (Python's `glob`) | `shopt` names over `config`: `dotglob`, `nocaseglob` (bash's).<br>`**` does not follow links to directories (bash ≥ 4.3), `***` does (zsh).<br>No `extglob`: a run-time option cannot change how a line is read, and `@(` is Python | bash/zsh compatibility, intent | #139 |
| Regex / path globs | `` `re` ``, `` g`…` ``, `` p`…` `` | `g"…"` and `gp"…"` in P (a list of `str` or `Path`): the content is a word, with a word's rules for `$` and `~`, `[]` on no match whatever `failglob` says; no regex globs, no `f`, no search functions; backquotes reserved | simplicity, intent |  |
| Brace expansion `{a,b}` `{1..3}` | syntax error (xontrib) | as bash, via `bracex` (language reference, Expansion); a brace command name is an error | bash/zsh compatibility | #109 |
| Line continuation | backslash; brackets | backslash; after a trailing `\|`, `&&`, `\|\|`, `\|>`… (a comment may follow); inside quotes, `$(`, and brackets of a word (`[ -f x` then `]`) | bash/zsh compatibility |  |
| Brackets in commands | the lexer matches `( [ {` and the xonsh forms on one stack (Python's tokenizer): a closer of the wrong kind is a SyntaxError; `{a,b}` and `(a)` in `![…]` are SyntaxErrors; `\]` does not escape; `[ -f x ]` inside `![…]` becomes one word `[-fx]`; outside a form an unmatched `]` mangles the line | unquoted `( ) [ ] { }` match by kind, nested, within their command; `\]` and quotes escape; a glob class's content and a `${X:-…}` default do not count; matched brackets keep their bash roles (glob, `[ … ]`, braces, `{}`); an unmatched one is an error everywhere | bash/zsh compatibility, intent |  |
| `$((` | `$((1+2))` is a subshell running a command named `1+2` | an error: arithmetic is written `@(n + 1)`; a subshell right inside `$(` is written with a blank, `$( (…) )`<br>`$(L)` runs in a subshell already, so `$((cd d && ls))` equals `$(cd d && ls)`.<br>OSH also reads `$((` as arithmetic only. | bash/zsh compatibility, robustness |  |

`$NAME` in a word is one argument and is never split: `EDITOR="code -w"` needs `@(shlex.split($EDITOR)) file` in both shells.


## 6. Environment variables

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| read / assign / delete in Python | `$X`, `$X = …`, `del $X` | same (statement-start rule for `$X = …` at top level) | runtime |  |
| typed values (`$PATH` is a list, `*PATH`/`*DIRS` are `EnvPath`) | yes | same: the values live in Xonsh's `Env` | runtime |  |
| a path variable assigned a reference to itself | `$PATH = "/opt/bin:$PATH"` keeps the entry `$PATH`, expanded at each read: `RecursionError` in every later command | the entry stands for the old entries, as in bash | bash/zsh compatibility, robustness |  |
| unset in Python | `KeyError` | `KeyError` | python |  |
| a bare name that Python does not define | `print(HOME)` is a `NameError` | it also reads the environment | intent |  |
| a value with no text form | commands get `str()` of it: `<built-in function print>`, `[1, 2]` | an error, when it is assigned to the environment, in a word that reads it and, for a global that is a variable by its name, when a command starts (`*PATH` and `*DIRS` lists and the other types Xonsh knows have a text form) | robustness |  |
| `NAME=value` alone | – | assigns the string, as `NAME = v` would there (`x=3` gives `"3"`); with a pipe, `&` or a redirection it is an error | bash/zsh compatibility | #209 |
| temporary change | `with @.env.swap(FOO=1):` | `with @.env.swap(FOO=1):`, same spelling, xoxo's own object (restores the previous values on exit, also after an exception, and removes a name that was unset); `__xonsh__.env.swap(…)` still happens to work (Xonsh links `__xonsh__` into builtins; undocumented) | runtime | #119 |


## 7. Pipes, lists, redirections

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| stream pipes | `\|` (no `\|&`) | `\|`, `\|&` | bash/zsh compatibility |  |
| Python function in a pipeline | `cmd \| @(lambda args, stdin: …)`, callable aliases | value pipes: `cmd \|> f`, `cmd \|> x => x.upper()`, `data \|$ cmd`, `cmd <\| data` (language reference, The function side); callable *aliases* (named) still work | intent |  |
| when a pipeline ends | when its last command has ended and the others had 3 s more, then they are left running (`sleep 5 \| true` takes 3 s) | when all its stages have ended (`sleep 5 \| true` takes 5 s); ^C reaches them until then | bash/zsh compatibility, robustness |  |
| `!` negation | – (syntax error) | `! cmd` | bash/zsh compatibility |  |
| redirections | `> >> < 2> 2>&1 &>`; Xonsh-only `e> o> a> all> err> out> e>o …` | bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; the `e>` family is an error | bash/zsh compatibility |  |
| `2>&1` order | stderr follows stdout's final target whatever the order | same on commands (runtime); bash's order on subshells and groups | runtime | #28 |
| `a > f \| b`, `a \| b < f` | runtime error | compile error | robustness | #46 |
| here-string | – (syntax error) | `<<< word` | bash/zsh compatibility |  |
| heredoc | – | **[undecided]** none: `<<<` with a triple-quoted string, or `<\|` | simplicity |  |


## 8. Python side (P)

P is plain Python parsed by the running interpreter, plus `$NAME`, `$?`, `$(…)`, `![…]`, `!(…)`, `$ L` in a few positions (language reference, Where things end), the value pipes and arrow lambdas.

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| Python versions | xonsh's own parser | `ast.parse` of the running Python | python |  |
| `$ L` as a value | – | allowed after `return`, in `if`/`while`/`for … in`/`with` headers, as an operand of `not`/`and`/`or`/comparisons; not in an assignment value or inside brackets (use `![…]`) | intent |  |
| Path literals `p"…"` | yes: `p`, `pr`, `pf` and their orders; `XonshPathLiteral`, a `Path` with `.cd()`; `p"a" p"b"` is `p"ab"` | same expansion (Xonsh's own `expand_path`: `$NAME` and a leading `~`, not `${NAME}`), a plain `pathlib.Path` without `.cd()`; `p"a" p"b"` and `p"a" "b"` are errors; every order of `p`, `r`, `f` is a prefix (`prf`, `pfr`)<br>A plain `Path` because the backend gives data only, and `.cd()` would have to go through it to keep `$PWD` right.<br>In a word, `p"…"` is an error (see the row on prefixes in a command). | runtime, robustness | #152 |
| Help `x?`, `x??` | yes | **[not planned]** none (`help(x)`, `help NAME`) | simplicity |  |
| Macros `f!(…)`, `with! …` | yes | **[undecided]** none | simplicity |  |
| Inline import `@.imp.json` | yes | same (`@.imp.json.dumps(x)`); a submodule is imported when it is missing (`@.imp.xml.etree.ElementTree`) | intent | #119 |
| One-line nested blocks | a syntax error (one compound statement per line, as Python) | `with open(p) as fh: for line in fh: print(line)`.<br>A clause on the next line lines up with its header as in Python (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's; after `@ if`, at the column of `if`); on the same line it takes the innermost header that can (`if a: if b: x() else: y()`); a block after such a line is indented past its header's column, by any width; a compound statement may follow `;` too (`x(); if a: y()`) | intent |  |
| Arrow lambdas `x => …` | – | `lambda x: …`; `=> …` is `lambda _=None: …`; a stage of `\|>` needs no parentheses | intent | #39 |
| `map(f)`, `filter(f)` | Python's: `map(f)` is a `TypeError` | the function `xs => map(f, xs)`, for `\|>`: `@ xs \|> map(str.strip) \|> filter(None)`; any other call is Python's | intent |  |
| `&&`/`\|\|` in Python | `and`/`or` | syntax error | robustness |  |


## 9. Shell, configuration, scripts

|  | xonsh | xoxo | why | decisions |
|---|---|---|---|---|
| rc file | `~/.xonshrc`, `~/.config/xonsh/rc.xsh`, `rc.d/` | `~/.config/xoxo/rc.xo` (xoxo syntax), read by the interactive shell only, created from `src/xoxo/data/rc.xo` when missing; an error in it does not stop the shell; Xonsh rc files and xontribs are not loaded | simplicity |  |
| editor support | the third-party xonsh-language-server, with a TextMate grammar or tree-sitter for colours | `xoxo-lsp`, installed with xoxo: the scanner's classes as semantic tokens, the compiler's errors and Python's warnings, the prompt's completion, hover, definition, references, symbols and signature help through jedi; no grammar for the editor to keep in step (docs/xoxo-lsp.md) | intent | #123 |
| script extension | `.xsh` | `.xo` (no import hook yet) | simplicity |  |
| `__file__` and `__name__` in a file that runs | `__file__` is the path as typed; in a file run by `source`, `__name__` is its absolute path | `__file__` is the absolute path; `__name__` is always `__main__` | python | #214 |
| script arguments | `$ARGS`, `$ARG0`…, `sys.argv` | `sys.argv` | python |  |
| prompt | `$PROMPT` with `{fields}`, `$RIGHT_PROMPT`… | `config.prompt` and `config.right_prompt` (`from xoxo.config import config` in `rc.xo`), a string or a callable (starship: `lambda: $(starship prompt --status=@($?.returncode))`, `lambda: $(starship prompt --right --status=@($?.returncode))`); `{statement_mode}` and `{cursor_mode}` in the text are the only fields, replaced at each keystroke; commands the callable runs do not change `$?` | simplicity |  |
| auto-pairing | `$XONSH_AUTOPAIR`, off by default | `config.autopair`, on by default; Enter after a blank before closers, or in an empty pair of brackets, goes to a new line | intent |  |
| history | xonsh backends (json, sqlite), `history` command | prompt_toolkit's `FileHistory` (atuin recommended, loaded from the rc file with its own `atuin init xonsh`); an input that starts with a space is not stored (bash's `ignorespace`); no `history` command | simplicity |  |
| syntax highlighting | pygments styles (`$XONSH_COLOR_STYLE`), `$XONSH_STYLE_OVERRIDES` | lexical coloring of the line by mode and token kind (Unix command, word, string, variable, Python keyword, name, …); ANSI color names; `config.highlight`, `config.style` | intent |  |
| completion | xonsh completers, xontribs | own engine; carapace for arguments; Xonsh completers are not used | intent |  |
| completion display, other prompt_toolkit settings | `$COMPLETIONS_DISPLAY` (`single`, `multi`, `readline`), `$COMPLETIONS_MENU_ROWS`, `$MOUSE_SUPPORT`… | `config.prompt_toolkit`, keyword arguments of ptk's `PromptSession`: `{"complete_style": CompleteStyle.READLINE_LIKE}` is `readline`, `MULTI_COLUMN` is `multi`; no xoxo-specific names yet | runtime |  |
| Enter inside an open bracket or form | the next line keeps the line's indentation (`$INDENT` only after a colon); a closer stays where it is typed | after a line that ends with an opener (`$(`, `@(`, `![`, `(`, `[`…) the next line is indented four more; a `)`, `]` or `}` typed on a line of blanks goes back to its opener's line | intent |  |
| Backspace in the indentation | deletes one character | goes back to the nearest smaller indentation of the lines above | intent |  |
| aliases | `aliases[…] = …`; a string alias is xonsh code (`ExecAlias`) or a list split by xonsh's lexer | same mapping. **A string alias is xoxo U**, compiled when it is set (a syntax error is raised there, located in `<alias NAME>`), whoever sets it (also a `.xsh` file) | intent | #135 |
| string alias: arguments and kinds | a list alias gets the arguments appended; an `ExecAlias` gets them as `$args`, `$arg0`… only; any alias runs anywhere (an `ExecAlias` as a callable, in a thread) | arguments appended to the alias's last command (a text ending in `\|`, `&&`, `;`… takes them as its last command; a trailing blank makes the next word an alias too, as in bash), no `$args`.<br>A one-command alias replaces the command; a pipeline alias is spliced into the user's pipeline (`psg x \| wc -l` is `ps aux \| grep x \| wc -l`); an alias of several commands (`cd .. && ls`) runs alone as a group in the current context, as a stage of a pipeline in a subshell, and with `&` or in `!(…)` it is an error<br>bash reads an alias's text into the line, so `up \| wc` is `cd .. && ls \| wc`; xoxo keeps bash's meaning where it is clear, and `up \| wc` is `(cd .. && ls) \| wc`. | bash/zsh compatibility, robustness | #135 |
| list aliases `["ls", "-la"]` | resolved by xonsh, whose `expand_path` expands `$NAME` and `~` in the alias's words | resolved by xoxo, the words literal (`["echo", "$HOME"]` prints `$HOME`).<br>An alias that `source-bash` splits into words is compiled from bash's text instead (`alias l='ls \| less'`, `$EDITOR`, `~` work) | robustness, bash/zsh compatibility | #135 |
| `alias`, `unalias` | no `alias` command | bash's `alias NAME=TEXT…`, `alias`, `alias -p`, `alias NAME`, `unalias NAME…` (builtins refused, no `-a`), so a file of bash aliases runs with `source-xoxo` | bash/zsh compatibility |  |
| function aliases | `aliases[k] = f`: always run as a callable in a thread; `print` follows the pipe, the commands it runs do not, and a program it starts has no terminal; an exception prints `Exception in thread {…}` | same protocol (`args`, `stdin`, `stdout`, … ; return values).<br>Alone (`f a`, `f > log`, `$(f)`), called on the main thread like a group: its commands, programs and `cd` behave as at the prompt, an exception is a Python exception; `spec` and `stack` are `None`.<br>In a pipeline or with `&`: Xonsh's thread, in a subshell of its own (its `cd` and variables do not reach the shell), an exception reported by xoxo in one line (`xoxo: NAME: Type: message`; `$XONSH_DEBUG` keeps Xonsh's); its commands and `sys.stdin` read, and its commands write, the stage's streams, and a capture or a redirected subshell or group inside it applies to it only. ^C also stops its Python code, when it is a stage of the foreground pipeline | robustness | #137 #176 |
| builtin `source FILE` | runs a xonsh file; `source-bash`, `source-zsh` | runs files in the language of their extension, else of their `#!` line, the same for all or nothing runs: xoxo, or `source-xonsh -e` (Xonsh's `source`), `source-bash`, `source-zsh`, `source-sh`; no arguments for the files.<br>`.sh` with no `#!` is sh, any other file xoxo.<br>`source-xoxo` runs xoxo files, `source-xonsh` is Xonsh's `source`, untouched | intent |  |
| other builtins (`pushd`, `exit`, …) | xonsh's | the same, run by Xonsh; settings they read (`$AUTO_PUSHD`, `$CDPATH`, …) apply.<br>As a stage of a pipeline or with `&`, `cd`, `pushd`, `popd`, `exit` and `source…` stay in it, as in bash | runtime |  |
| builtin `cd -` | goes back, prints nothing; before any `cd`, stays in place with status 0 | goes back and prints the directory, as bash; before any `cd` it fails with `cd: OLDPWD not set` and status 1 (Xonsh stays in place); `cd` otherwise Xonsh's | bash/zsh compatibility |  |
| builtin `disown` | prints `Removed job 1 (running)`; `-c` or `$AUTO_CONTINUE` continues a stopped job | bash's: prints nothing, `%N`, `%+`, `%%`, `%-` accepted, no option; warns for a stopped job and for a job that is threads (leaving xoxo still waits for it); `$AUTO_CONTINUE` is not read | bash/zsh compatibility |  |
| builtin `cd` with ancestor names | no such form: `\src` is a file name | (to be split out of xoxo's core)  `cd \src\me` is `cd ../..` when `src` and `me` are the names of `$PWD`'s parent and grandparent (the root is `/`), else an error | intent |  |
| builtins `jobs`, `fg`, `bg` | xonsh's: `jobs` prints job dicts, `fg`/`bg` take a number or `+`/`-` | bash's words: `[1]+  Stopped                 sleep 30`, `fg` prints the command, `bg` prints `[1]+ cmd &`; `%N`, `%+`, `%%`, `%-` accepted; `fg` gives the job's status (130 after ^C, 148 if stopped again); `fg: %9: no such job`, `fg: no current job` with status 1; `bg` on a job that runs: `bg: job 1 already in background`; `fg` also waits for a job that is threads (`( … ) &`) | bash/zsh compatibility |  |
| events | the shell fires many events (`on_precommand`, `on_postcommand`, `on_ptk_create`, `on_pre_prompt`, `on_chdir`, …) and an rc snippet registers handlers for any | the REPL fires `on_precommand`, `on_postcommand` and `on_ptk_create` as Xonsh does; Xonsh's runtime still fires its own (`on_chdir`, `on_envvar_new`, `on_envvar_change`, `on_pre_spec_run`, `on_post_spec_run`); the shell's other events (`on_pre_prompt`, `on_post_prompt`, `on_transform_command`, `on_command_not_found`, `on_post_init`, `on_exit`, …) are never fired: a handler for one registers and never runs<br>These three are what atuin's own Xonsh script needs (`atuin init xonsh`, run from the rc file with `XSH.builtins.execx`). | simplicity |  |
| xoxo builtin `shopt` | no `shopt`: options are `$` variables (`$XONSH_…`) | bash's `shopt` over the boolean fields of `config`: `shopt`, `-s`, `-u`, `-q`, `-p`; `shopt -u failglob` is `config.failglob = False`; `set -o NAME` is `shopt -s NAME`, `set -x` is `trace on`<br>A shortcut, so that switching an option at the prompt needs no `from xoxo.config import config`. | bash/zsh compatibility |  |
| `trace on` without a file | traces the calling script file; at the prompt it finds no file, and in `-c` it prints no line text | at the prompt, in `-c` and on standard input, traces every line typed or given there, functions defined before included, until `trace off` (or `set +x`)<br>In a script file it is Xonsh's. | bash/zsh compatibility |  |
| the trace of `trace on` | goes to standard output, so `$(…)` of a traced script holds it | goes to standard error | bash/zsh compatibility |  |
| xoxo builtin `command` | no `command` | `command NAME ARGS…` runs NAME with no alias in the way (a builtin as itself, else the file in `$PATH`); `command -v NAME…` and `-V` say how a name runs, in bash's words; `-p` is an error<br>xoxo already replaces `jobs`, `fg`, `bg`, `source` and wraps `cd` the same way.<br>An alias text can hold `command NAME …` (`alias l='command ls -d /'`). | bash/zsh compatibility |  |
| xoxo builtin `help` | `help` is Python's; `help ls` runs a command `help`; `x?` and `x??` describe a Python object | `help NAME`: `type -a`'s lines, then the documentation of what runs (alias target, docstring, the builtins page, `man` or `--help`); `help(obj)` is Python's own help | bash/zsh compatibility | #185 |
| builtin `completer` | adds, removes and lists xonsh completers | not available: `xoxo: completer: command not found`, status 127<br>xoxo's completion uses none of Xonsh's completers, so `completer add` changed nothing. | simplicity |  |
| builtin `source-cmd` | runs a `cmd.exe` batch file | not available: `xoxo: source-cmd: command not found`, status 127<br>The Windows part of Xonsh; never tested here. | simplicity |  |
| builtin `timeit` | times a string of xonsh syntax | not available: `xoxo: timeit: command not found`, status 127<br>The string is Xonsh syntax, not xoxo's.<br>`time CMD` is the file `/usr/bin/time`. | intent |  |
| builtin `xonfig` | `wizard`, `web`, `styles`, `colors`, `info`: configures and describes xonsh | not available: `xoxo: xonfig: command not found`, status 127<br>It writes Xonsh's rc, which xoxo does not read, and `xonfig info` described Xonsh (`shell type: best`, `history backend: json`): misleading here. | simplicity |  |
| builtin `xreset` | empties the session's namespace (`XSH.ctx.clear()`) | not available: `xoxo: xreset: command not found`, status 127<br>That namespace holds xoxo's own handle, `__xoxo__`: after `xreset` every command line failed with `NameError: name '__xoxo__' is not defined`.<br>`__xonsh__.ctx.clear()` still does the same and cannot be told apart from a legitimate use: unsupported, not removed. | robustness |  |
| builtin `xxonsh` | starts xonsh, built from `sys.argv[0]` | not available: `xoxo: xxonsh: command not found`, status 127<br>In xoxo it started xoxo (`xxonsh --version` printed `xoxo 0.1.0`): a name that lied. | robustness |  |
| builtins `execx`, `evalx`, `compilex` | Python names in `builtins`: run a string as xonsh syntax | removed from `builtins`: a `NameError`. **Probational**: restore them if something breaks for lack of them (a xontrib, a macro)<br>They run Xonsh syntax, not xoxo's, and nothing in `src/xoxo` uses them.<br>Xonsh's own code reaches them through `XSH.builtins`, a separate object, so `source-xonsh` keeps working. | intent, simplicity |  |
| settings of Xonsh's shell (`$XONSH_SHOW_TRACEBACK`, `$PROMPT`, `$XONSH_HISTORY_*`, `$COMPLETIONS_*`) | yes | no effect: xoxo has its own REPL | simplicity |  |
| `$XONSH_SUBPROC_*RAISE_ERROR`, `$XONSH_CAPTURE_ALWAYS` | yes | pinned by xoxo, do not change them | runtime |  |
| `xonsh -c` | yes | `xoxo -c` | runtime |  |
| Python-heavy file | – | `@@` as the first line makes top-level statements P | intent |  |
| display of values | IPython's `pretty` (`$PRETTY_PRINT_RESULTS`), colors by `$COLOR_RESULTS` | rich's layout to the terminal's width, a table for a list of rows; `config.pretty = False` is `repr` | intent | #201 |

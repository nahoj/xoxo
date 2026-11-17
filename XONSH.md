# xoxo for xonsh users

What changes, for someone who knows xonsh, in what they type and what they get back.
xoxo runs on the xonsh runtime (processes, environment, aliases, builtins, job control),
so much of what happens *after* parsing is the same; the syntax in front of it is not.

Status: written 2026-11-17 against `SPEC.md` draft 0.4, `ARCHITECTURE.md` (decisions
§17) and the implementation after T6.3. xonsh behaviour was checked on xonsh 0.25.0-12
(`../xonsh`) with `xonsh --no-rc`. Tags: **[MVP]** in the first version, **[later]**
planned, **[open]** decision not taken yet (tag or decision number given), **[no]** not
planned.

Reasons in the "why" column: **need** = the reason xoxo exists (lexical modes, left-to-right
typing, predictable completion, `NOTES/INTENT.md`); **bash** = bash compatibility in U
parts; **safety** = fail loudly instead of guessing; **runtime** = forced by running on
xonsh.


## 1. The ten things to unlearn

| You type (xonsh habit) | In xoxo | Notes |
|---|---|---|
| `print(x)`, `len(l)`, `os.chdir(d)` at the prompt | `@ print(x)` | A top-level line is a command unless it starts with a Python keyword, `@ `, a decorator or `NAME = …`. [open] decision 41 would make `print(x)` work too. |
| `x` to show a variable | `@ x` | `x` alone runs the command `x`. |
| `echo "a\tb"` (tab) | `echo @("a\tb")` | Double quotes follow bash: `\t` stays two characters. |
| `echo '$HOME'` (xonsh expands it!) | `echo "$HOME"` | Single quotes are literal, as in bash. |
| `$[cmd]`, `![cmd]` | `cmd`, or `?(cmd)` for the result object | |
| `!(cmd)` | `?(cmd &>)` | `?(…)` captures nothing unless asked with a target-less `>`, `2>`, `&>`. |
| `@$(cmd)` | not yet: `@($(cmd).split())` | **Today `@$(cmd)` is silently read as `@` + `$(cmd)`**; decision 52 makes it an error. |
| `$FOO=bar cmd` | `FOO=bar cmd` | bash spelling. `$FOO=bar cmd` is an error (decision 52). |
| `cmd e> err.txt`, `a>`, `e>o` | `2> err.txt`, `&>`, `2>&1` | **Today `e> f` is silently "argument `e`, stdout to `f`"** (as in bash). |
| `cmd1 and cmd2` | `cmd1 && cmd2` | `and`/`or` are not operators between commands. |


## 2. Modes: how a line is read

| | xonsh | xoxo | Why |
|---|---|---|---|
| Choosing Python vs subprocess | Per line, by context: if the names of an expression are not defined variables, try subprocess mode; fall back to Python (`ls = 44` turns `ls -l` into arithmetic). | Lexical, never depends on runtime state: top level is U (Unix), blocks are P (Python); `$ ` and `@ ` switch explicitly (SPEC §1–§2). | need |
| Python statement at top level | just works | Starts with a Python keyword (`import`, `for`, `if`, `def`, `with`, …), a decorator, or `NAME = …` / `$NAME = …` / `d[k] += …` → P. Anything else needs `@ `. | need |
| Command inside a block | just works (`ls -l` in a `for` body) | needs `$ ` (`    $ ls -l`); a bare `ls -l` in a block is a compile error ("statement without effect"). | need |
| Commands named like keywords | `type`, `import`… guessed (`$XONSH_BUILTINS_TO_CMD`) | always P at statement start; run them with `$ type ls`. `and as in is or` are not keywords there (decision 20), so `as -o x.o x.s` runs. | need |
| Explicit forms | `$(…)` `!(…)` `$[…]` `![…]` `@(…)` `@$(…)` `${…}` | `$(…)` `?(…)` `@(…)`, open forms `$ L` and `@ X` (no closing bracket; only where nothing can follow, SPEC §7) | need |
| Several statements on a line | Python rules | `;` separates statements and each one starts again in the default mode: `@ x = 3; print(x)` fails at the top level (write `@ x = 3; @ print(x)`, or `x = 3; @ print(x)`). | need |
| `@` | the session object ("conch": `@.env`, `@.imp`, `@.lastcmd`), `@(…)`, matmul, decorators | `@ ` = Python mode, `@(…)` = Python value, `@name` = decorator, matmul after an operand. No conch [open, notes]. | need |
| Prompt symbol in the docs | `@ ` | `$ ` by default (configurable) | – |

Copying from xonsh's own documentation: its examples are written after a `@ ` prompt, and
`@ expr` happens to be xoxo's Python form, so most Python-mode examples work as pasted.


## 3. Running and capturing

| Want | xonsh | xoxo | Notes |
|---|---|---|---|
| run, output to terminal | `cmd`, `$[cmd]` | `cmd`, `$ cmd` | |
| run, get a result object, output to terminal | `![cmd]` (`HiddenCommandPipeline`) | `?(cmd)` or `$ cmd` where a value is expected (`if $ git diff --quiet:`) | |
| run, capture stdout and stderr into an object | `!(cmd)` | `?(cmd &>)` (`>` for stdout only, `2>` for stderr only) | xoxo captures only what is asked (SPEC §4.3). |
| capture stdout as text | `$(cmd)` | `$(cmd)` | xonsh strips the trailing newline only of single-line output (`'a\nb\n'` stays); xoxo strips all trailing newlines, like bash. |
| split output into arguments | `@$(cmd)` | [later], spelling not fixed (`@($(cmd).split())` meanwhile) | |
| lines of output | `$(cmd).splitlines()`, iterate over `!(cmd)` | `$(cmd).splitlines()`, or `cmd \|> .splitlines()` | `Result` is not iterable. |
| background | `cmd &` | `cmd &`; `j = ?(cmd &)`, `j.wait()` | `&` only on a single pipeline (decision 8). |
| `cd` inside a capture | `$(cd /tmp)` changes the shell's cwd | `$(…)` and `( … )` are subshells: cwd, env, dirstack, umask restored (SPEC §4.4) | bash |
| subshell group | – | `(cd src && make)`, `( … ) > log` | bash |

### The result object

| | xonsh `CommandPipeline` | xoxo `Result` |
|---|---|---|
| exit status | `.returncode`, `.rtn` | `.rc` [open, notes] |
| every status of a pipeline | `.pipestatus` | `.rcs` [open, notes] |
| stdout / stderr | `.out` (stripped), `.err`, `.output`, `.errors`, `.lines` | `.out`, `.err` (not stripped; `None` when not captured) |
| truth | true when status is 0 | same |
| `== 2` | equal to its return code | `TypeError` (write `.rc == 2`) | 
| iteration | lines of output | not iterable |
| non-blocking | `!(…)` returns before the end, `.end()` | `?(…)` waits; use `?(cmd &)` for a job |
| last command | `@.lastcmd`, `$LAST_RETURN_CODE` (interactive only) | `$?` (a `Result`, in P), `$?` as text in U words (`echo $?`); `$LAST_RETURN_CODE` is not updated [open, notes] |


## 4. Failures

| | xonsh | xoxo (decision 18, [open]) |
|---|---|---|
| A failing command at the prompt | raises silently (`$XONSH_SUBPROC_RAISE_ERROR`, on by default); the rest of the input is skipped | sets `$?`, never raises |
| … in a script | raises if the *last executed* command of the statement failed: `test -f x && source x` raises when `x` is missing | raises if the *last operand* failed, statically, like bash `set -e`: the same line does not raise |
| `$(failing)` | raises | raises `CommandError` |
| `?(…)`, `!(…)` | never raise | `?(…)` never raises |
| exception type | `subprocess.CalledProcessError` | `CommandError`, a subclass of `subprocess.CalledProcessError` (decision 51) |
| script exit status after a failure | 1 | the failed command's status (decision 49) |
| killed by signal n | status `-n` | `128 + n` (decision 24, bash) |
| command not found | status 1 | status 127 (bash) |
| tuning | `$XONSH_SUBPROC_RAISE_ERROR`, `$XONSH_SUBPROC_CMD_RAISE_ERROR` | no option; xoxo pins xonsh's own to off |


## 5. Words and strings (U side)

| | xonsh | xoxo | Why |
|---|---|---|---|
| `'…'` | Python string; **`$VAR` expanded**; Python escapes (`'a\tb'` is a tab) | literal, as in bash | bash (jq, awk, sed, regexes) |
| `"…"` | Python string; `$VAR` expanded; `$(…)` and `@(…)` *not* substituted; Python escapes | bash rules: `$NAME`, `${NAME}`, `$?`, `$(…)`, `@(…)` substituted; only `\\ \" \$ \@` and backslash-newline are escapes | bash |
| `r"…"`, `f"…"`, `p"…"` in a command | supported | error with hint `@(f"…")` | bash |
| Bare `\` | – | escapes a U-special character; otherwise kept: `rg \bfoo\b` works (decision 14) | bash, need |
| `$UNSET` in a command | left as the text `$UNSET` | error; `${UNSET:-default}` for optional values | safety |
| `${expr}` | environment lookup by Python expression; `${...}` is the env object | `${NAME}` only; `${NAME:-default}` | bash |
| `@(x)` | `str(x)` for anything; a list gives several args; a callable in first position is an alias | str, path, bytes, numbers, iterables (SPEC §8.1); `None`, `Result` and other objects are errors; no callables | safety |
| `pre@(['a','b'])post` | `preapost prebpost` | same | – |
| `@` inside a word | `user@host` literal | literal except `@(` (and a word starting with `@$(`, decision 52) | – |
| `#` | comment | comment at the start of a word | – |
| `~`, `~user` | expanded | expanded at the start of a word or of a `NAME=` value | – |
| Globs `* ? [ ] **` | expanded; no match → the pattern is passed as is | expanded, sorted, dot files only with a leading `.`; **no match → error** (an option later) | safety (zsh) |
| Regex / path globs | `` `re` ``, `` g`…` ``, `` p`…` `` | backquotes reserved; Python's `glob`/`Path.glob` in P | – |
| Brace expansion `{a,b}` `{1..3}` | syntax error (xontrib) | [later]; error until then | bash |
| Line continuation | backslash; brackets | backslash; after a trailing `\|`, `&&`, `\|\|`, `\|>`…; inside quotes and `$(` | bash |

`$NAME` in a word is one argument and is never split: `EDITOR="code -w"` needs
`@(shlex.split($EDITOR)) file` in both shells ([open] OPEN-M for a shorter form).


## 6. Environment variables

| | xonsh | xoxo |
|---|---|---|
| read / assign / delete in Python | `$X`, `$X = …`, `del $X` | same (statement-start rule for `$X = …` at top level) |
| typed values (`$PATH` is a list, `*PATH`/`*DIRS` are `EnvPath`) | yes | same: the values live in xonsh's `Env` |
| unset in Python | `KeyError` | `KeyError` |
| for one command | `$FOO=bar cmd` | `FOO=bar cmd`; `$FOO=bar cmd` is an error with a hint (decision 52) |
| `NAME=value` alone | – | error: write `$NAME = "value"` |
| temporary change | `with @.env.swap(FOO=1):` | no syntax; `__xonsh__.env.swap(…)` works because xonsh links `__xonsh__` into builtins [open, notes] |
| documentation | `$VAR?`, `@.env.help(…)` | shown by completion after `$` |


## 7. Pipes, lists, redirections

| | xonsh | xoxo |
|---|---|---|
| stream pipes | `\|` (no `\|&`) | `\|`, `\|&` |
| `&&`, `\|\|` | between commands; also `and`/`or`; in Python mode `&&` means `and` | between commands only; in P they are errors with a hint for `and`/`or`; a Python operand only as the last one: `make && @ notify()` (decision 7) |
| Python function in a pipeline | `cmd \| @(lambda args, stdin: …)`, callable aliases | value pipes: `cmd \|> f`, `cmd \|> it.upper()`, `data \|$ cmd`, `cmd <\| data` (SPEC §6.2); callable *aliases* (named) still work |
| `!` negation | – (syntax error) | `! cmd` |
| redirections | `> >> < 2> 2>&1 &>`; xonsh-only `e> o> a> all> err> out> e>o …` | bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; no `e>` family |
| `2>&1` order | stderr follows stdout's final target whatever the order | same on commands (runtime, decision 28); bash's order on groups (decision 50) |
| `a > f \| b`, `a \| b < f` | runtime error | compile error until xoxo has its own runtime (decision 46) |
| here-string | – (syntax error) | `<<< word` |
| heredoc | – | – (`<<<` with a triple-quoted string, or `<\|`) |


## 8. Python side (P)

P is plain Python parsed by the running interpreter, plus `$NAME`, `$?`, `$(…)`,
`?(…)`, `$ L` in a few positions (SPEC §7), the value pipes and `it`.

| | xonsh | xoxo |
|---|---|---|
| Python versions | xonsh's own parser | `ast.parse` of the running Python, ≥ 3.12 |
| `$ L` as a value | – | allowed after `return`, in `if`/`while`/`for … in`/`with` headers, as an operand of `not`/`and`/`or`/comparisons; not in an assignment value or inside brackets (use `?(…)`) |
| Path literals `p"…"` | yes | [no] for now (`Path("…")`) |
| Help `x?`, `x??` | yes | [no] |
| Macros `f!(…)`, `with! …` | yes | [no] |
| Inline import `@.imp.json` | yes | [open, notes] |
| One-line nested blocks | Python rules | `with …: for …: …` [later] (decision 38) |
| Arrow lambdas `x => …` | – | [later] (decision 39) |
| `&&`/`\|\|` in Python | `and`/`or` | syntax error with hint |


## 9. Shell, configuration, scripts

| | xonsh | xoxo |
|---|---|---|
| rc file | `~/.xonshrc`, `~/.config/xonsh/rc.xsh`, `rc.d/` | `~/.config/xoxo/rc.xo` (xoxo syntax); xonsh rc files and xontribs are not loaded (decision 36) |
| script extension | `.xsh` | `.xo` (no import hook yet) |
| script arguments | `$ARGS`, `$ARG0`…, `sys.argv` | `sys.argv` (decision 37) |
| prompt | `$PROMPT` with `{fields}`, `$RIGHT_PROMPT`… | `xoxo.config.prompt`, a string or a callable (starship: `lambda: $(starship prompt --status=@($?.rc))`) |
| history | xonsh backends (json, sqlite), `history` command | prompt_toolkit's `FileHistory` (atuin recommended); no `history` command |
| completion | xonsh completers, xontribs | own engine; carapace for arguments; xonsh completers are not used |
| aliases | `aliases[…] = …`, `alias` | same mapping. **String aliases and `source` are run by xonsh, in xonsh syntax** [open, notes] |
| decorator aliases | `@thread cmd` | `$ @thread cmd` (a line starting with `@name` is a decorator) |
| builtins (`cd`, `pushd`, `jobs`, `fg`, `exit`, …) | xonsh's | the same, run by xonsh; settings they read (`$AUTO_PUSHD`, `$CDPATH`, …) apply |
| settings of xonsh's shell (`$AUTO_CD`, `$XONSH_SHOW_TRACEBACK`, `$PROMPT`, `$XONSH_HISTORY_*`, `$COMPLETIONS_*`) | yes | no effect: xoxo has its own REPL |
| `$XONSH_SUBPROC_*RAISE_ERROR`, `$XONSH_CAPTURE_ALWAYS` | yes | pinned by xoxo, do not change them |
| `xonsh -c` | yes | `xoxo -c` |
| Python-heavy file | – | `@@` as the first line makes top-level statements P (decision 15) |

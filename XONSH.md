# xoxo for xonsh users

What changes, for someone who knows xonsh, in what they type and what they get back.
xoxo runs on the xonsh runtime (processes, environment, aliases, builtins, job control),
so much of what happens *after* parsing is the same; the syntax in front of it is not.

Status: written 2026-11-17 against `SPEC.md` draft 0.4, `ARCHITECTURE.md` (decisions
§17) and the implementation after T7.0; updated the same day with the author's
decisions 41 and 53–61, and on 2026-11-18 after M6 (decisions 64–70). Rows describe the
decided language: decisions 41, 51–55, 58, 59 and 61 are implemented (T7.0c–e). xonsh behaviour was
checked on xonsh 0.25.0-12 (`../xonsh`) with `xonsh --no-rc`. Tags: **[MVP]** in the
first version, **[later]** planned, **[open]** decision not taken yet (tag or decision
number given), **[no]** not planned.

Reasons in the "why" column: **need** = the reason xoxo exists (lexical modes, left-to-right
typing, predictable completion, `NOTES/INTENT.md`); **bash** = bash's way, judged better
than xonsh's for that case (bash has no priority by default: SPEC rule 5); **safety** = fail loudly instead of guessing; **runtime** = forced by running on
xonsh.


## 1. The things to unlearn

| You type (xonsh habit) | In xoxo | Notes |
|---|---|---|
| `x` to show a variable | `@ x` | `x` alone runs the command `x`. `print(x)`, `os.chdir(d)` work as typed: a `(` in the first word means Python (decision 41). |
| `echo "a\tb"` (tab) | `echo @("a\tb")` | Double quotes follow bash: `\t` stays two characters. |
| `echo '$HOME'` (xonsh expands it!) | `echo "$HOME"` | Single quotes are literal, as in bash. |
| `$[cmd]` | `cmd`, or `$ cmd` | `$[…]` at the start of a word is an error: "`$[…]` is xonsh's form", hint "write the command alone, or `$ cmd` where a value is expected". |
| `!(cmd).out`, `![cmd].out` | `![-o cmd].out` | `![…]` and `!(…)` capture nothing unless a flag asks (`-o`, `-e`, `-oe`); reading `.out` then is an error with the hint. `!(…)` is a running `Job` (decision 57). |
| `@$(cmd)` | not yet: `@($(cmd).split())` | `@$(…)` at the start of a word is an error with this hint (decision 52); `x@$(cmd)` is `x@` + `$(cmd)`. |
| `$FOO='bar' cmd` | `FOO=bar cmd` | bash spelling. `$FOO=… cmd` is an error with the hint "write `FOO=value cmd`, without the `$`" (decision 52). |
| `cmd e> err.txt`, `a>`, `e>o` | `2> err.txt`, `&>`, `2>&1` | an error with the bash spelling as hint, when the word before `>` is exactly `e o a err out all` (decision 61); `e >f`, `'e'>f`, `x2> f` are ordinary. |
| `@thread cmd`, `@json curl …` | `cmd`, `curl … \|> json.loads` | no decorator aliases; `@name text` is an error with a hint (decision 58). |
| `cmd1 and cmd2` | `cmd1 && cmd2` | `and`/`or` are not operators between commands. |


## 2. Modes: how a line is read

| | xonsh | xoxo | Why |
|---|---|---|---|
| Choosing Python vs subprocess | Per line, by context: if the names of an expression are not defined variables, try subprocess mode; fall back to Python (`ls = 44` turns `ls -l` into arithmetic). | Lexical, never depends on runtime state: top level is U (Unix), blocks are P (Python); `$ ` and `@ ` switch explicitly (SPEC §1–§2). | need |
| Python statement at top level | just works | Starts with a Python keyword (`import`, `for`, `if`, `def`, `with`, …), a decorator, `NAME = …` / `$NAME = …` / `d[k] += …`, or a first word containing `(` (`print(x)`, `$PATH.append(p)`, decision 41) → P. Anything else (`x`, `x + 1`, `[a, b]`) needs `@ `. | need |
| Command inside a block | just works (`ls -l` in a `for` body) | needs `$ ` (`    $ ls -l`); a bare `ls -l` in a block is a compile error ("an expression statement must be a call", hint `$ `); also after a header colon on the same line: `for f in fs: $ rm @(f)` (xonsh guesses there too: `if x: ls` runs `ls`). Decision 94 (interim, to confirm): the mode after a colon is P, as on the next line. | need |
| Commands named like keywords | `type`, `import`… guessed (`$XONSH_BUILTINS_TO_CMD`) | always P at statement start; run them with `$ type ls`. `and as in is or` are not keywords there (decision 20), so `as -o x.o x.s` runs. | need |
| Explicit forms | `$(…)` `!(…)` `$[…]` `![…]` `@(…)` `@$(…)` `${…}` | `$(…)` `![…]` `!(…)` `@(…)`, with capture flags (`$(-e …)`, `![-o …]`); open forms `$ L` and `@ X` (no closing bracket; only where nothing can follow, SPEC §7) | need |
| Several statements on a line | Python rules | `;` separates statements; the next one starts in the mode of the previous one (decision 53): `@ x = 3; x + 1` is P throughout, `ls; cd src` U throughout. | need |
| `@` | the session object ("conch": `@.env`, `@.imp`, `@.lastcmd`), `@(…)`, matmul, decorators | `@ ` = Python mode, `@(…)` = Python value, `@name` = decorator, matmul after an operand. No conch [open, notes]. | need |
| Prompt | `@ ` | `xoxo$ ` by default (configurable, decision 60); docs write examples after `$ `, which pastes as the U sigil | – |

Copying from xonsh's own documentation: its examples are written after a `@ ` prompt, and
`@ expr` happens to be xoxo's Python form, so most Python-mode examples work as pasted.


## 3. Running and capturing

| Want | xonsh | xoxo | Notes |
|---|---|---|---|
| run, output to terminal | `cmd`, `$[cmd]` | `cmd`, `$ cmd` | |
| run, get a result object, output to terminal | `![cmd]` (`HiddenCommandPipeline`) | `![cmd]`, or `$ cmd` where a value is expected (`if $ git diff --quiet:`) | same spelling |
| run, capture stdout and stderr into an object | `!(cmd)` | `![-oe cmd]` (`-o` stdout only, `-e` stderr only) | xoxo captures only what flags ask, whatever the command (SPEC §4.3): no threadable guessing, no `@thread`/`@unthread`. |
| capture stdout and stderr as one text | `$(cmd 2>&1)` | `$(-e cmd)`; stderr only: `$(-eO cmd)` | |
| capture stdout as text | `$(cmd)` | `$(cmd)` | xonsh strips the trailing newline only of single-line output (`'a\nb\n'` stays); xoxo strips all trailing newlines, like bash. |
| split output into arguments | `@$(cmd)` | [later], spelling not fixed (`@($(cmd).split())` meanwhile) | |
| lines of output | `$(cmd).splitlines()`, iterate over `!(cmd)` | `$(cmd).splitlines()`, or `cmd \|> .splitlines()` | `Result` is not iterable. |
| background | `cmd &` | `cmd &`; `j = !(cmd)`, `j.wait()` | `&` and `!(…)` only on a single pipeline (decision 8). At the prompt, `cmd &` prints bash's `[1] PID` and later `[1]+  Done …` instead of xonsh's job dict (decision 66). |
| `cd` inside a capture | `$(cd /tmp)` changes the shell's cwd | `$(…)` and `( … )` are subshells: cwd, env, dirstack, umask restored (SPEC §4.4) | bash |
| subshell group | – | `(cd src && make)`, `( … ) > log` | bash |

### The result object

| | xonsh `CommandPipeline` | xoxo `Result` |
|---|---|---|
| exit status | `.returncode`, `.rtn` | `.returncode` (decision 54) |
| every status of a pipeline | `.pipestatus` | `.pipestatus` (decision 54) |
| stdout / stderr | `.out` (stripped), `.err`, `.output`, `.errors`, `.lines` | `.out`, `.err` (not stripped; an error when not captured) |
| truth | true when status is 0 | same |
| `== 2` | equal to its return code | `TypeError` (write `.returncode == 2`) |
| iteration | lines of output | not iterable |
| non-blocking | `!(…)` returns before the end; attribute access waits | `!(…)` returns a `Job`; `.wait()` gives the `Result`; a `Job`'s truth and `Result` attributes are errors (no hidden wait). `![…]` waits. |
| last command | `@.lastcmd`, `$LAST_RETURN_CODE` (interactive only) | `$?` (a `Result`, in P), `$?` as text in U words (`echo $?`); `$LAST_RETURN_CODE` kept equal to `$?.returncode`, in scripts too (decision 55) |


## 4. Failures

| | xonsh | xoxo (decision 18, [open]) |
|---|---|---|
| A failing command at the prompt | raises silently (`$XONSH_SUBPROC_RAISE_ERROR`, on by default); the rest of the input is skipped | sets `$?`, never raises |
| … in a script | raises if the *last executed* command of the statement failed: `test -f x && source x` raises when `x` is missing | raises if the *last operand* failed, statically, like bash `set -e`: the same line does not raise |
| `$(failing)` | raises | raises `CommandError` |
| `![…]`, `!(…)` | never raise | `![…]` and `Job.wait()` never raise |
| exception type | `subprocess.CalledProcessError` | `CommandError`, a subclass of `subprocess.CalledProcessError` (decision 51); `from xoxo import CommandError` to catch it by name (decision 99) |
| script exit status after a failure | 1 | the failed command's status (decision 49) |
| killed by signal n | status `-n` | `128 + n` (decision 24, bash) |
| command not found | status 1; xonsh's message, suggestions, and the system's `command-not-found` | status 127 and one line `xoxo: NAME: command not found` (bash; decision 70), written where the command's `2>` goes, plus one `hint:` line for a Python name (`x \|> len`) and for `export`, `unset`, `alias`, `history`, `type` (decision 73) |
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
| `#` | comment at the start of a word (`echo a#b` prints `a#b`); quirk: not after `;` (`a;#c` runs `#c`) | comment at the start of a word, after `;` too | bash |
| `~`, `~user` | expanded at the start of a word and after any `=` (`x=~/y`, `--prefix=~/y`), not after `:` | same (decision 59) | bash expands `x=~/y` but not `--prefix=~/y`; zsh neither |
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
| for one command | `$FOO='bar' cmd` (the value is a Python expression: `$FOO=bar cmd` is a `NameError`) | `FOO=bar cmd`; `$FOO=… cmd` is an error with a hint (decision 52) |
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
| redirections | `> >> < 2> 2>&1 &>`; xonsh-only `e> o> a> all> err> out> e>o …` | bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; the `e>` family is an error with a hint (decision 61) |
| `2>&1` order | stderr follows stdout's final target whatever the order | same on commands (runtime, decision 28); bash's order on groups (decision 50) |
| `a > f \| b`, `a \| b < f` | runtime error | compile error (decision 46) |
| here-string | – (syntax error) | `<<< word` |
| heredoc | – | – (`<<<` with a triple-quoted string, or `<\|`) |


## 8. Python side (P)

P is plain Python parsed by the running interpreter, plus `$NAME`, `$?`, `$(…)`,
`![…]`, `!(…)`, `$ L` in a few positions (SPEC §7), the value pipes and `it`.

| | xonsh | xoxo |
|---|---|---|
| Python versions | xonsh's own parser | `ast.parse` of the running Python, ≥ 3.14 |
| `$ L` as a value | – | allowed after `return`, in `if`/`while`/`for … in`/`with` headers, as an operand of `not`/`and`/`or`/comparisons; not in an assignment value or inside brackets (use `![…]`) |
| Path literals `p"…"` | yes | [no] for now (`Path("…")`) |
| Help `x?`, `x??` | yes | [no] |
| Macros `f!(…)`, `with! …` | yes | [no] |
| Inline import `@.imp.json` | yes | [open, notes] |
| One-line nested blocks | a syntax error (one compound statement per line, as Python) | `with open(p) as fh: for line in fh: print(line)` [M9]. A clause on the next line lines up with its header as in Python (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's; after `@ if`, at the column of `if`); on the same line it takes the innermost header that can (`if a: if b: x() else: y()`); a block after such a line is indented past its header's column (S§2, decisions 91, 92, 102–105) [M12] |
| Arrow lambdas `x => …` | – | [later] (decision 39) |
| `&&`/`\|\|` in Python | `and`/`or` | syntax error with hint |


## 9. Shell, configuration, scripts

| | xonsh | xoxo |
|---|---|---|
| rc file | `~/.xonshrc`, `~/.config/xonsh/rc.xsh`, `rc.d/` | `~/.config/xoxo/rc.xo` (xoxo syntax), read by the interactive shell only; an error in it does not stop the shell; xonsh rc files and xontribs are not loaded (decisions 36, 65) |
| script extension | `.xsh` | `.xo` (no import hook yet) |
| script arguments | `$ARGS`, `$ARG0`…, `sys.argv` | `sys.argv` (decision 37) |
| prompt | `$PROMPT` with `{fields}`, `$RIGHT_PROMPT`… | `config.prompt` (`from xoxo.config import config` in `rc.xo`), a string or a callable (starship: `lambda: $(starship prompt --status=@($?.returncode))`); commands the callable runs do not change `$?` |
| history | xonsh backends (json, sqlite), `history` command | prompt_toolkit's `FileHistory` (atuin recommended); no `history` command: `history` is a command not found whose hint says where the history is (decision 72) |
| syntax highlighting | pygments styles (`$XONSH_COLOR_STYLE`), `$XONSH_STYLE_OVERRIDES` | lexical coloring of the line by mode and token kind (Unix command, word, string, variable, Python keyword, name, …); ANSI color names; `config.highlight`, `config.style` (decision 84). A command that does not exist is not marked |
| completion | xonsh completers, xontribs | own engine; carapace for arguments; xonsh completers are not used |
| completion display, other prompt_toolkit settings | `$COMPLETIONS_DISPLAY` (`single`, `multi`, `readline`), `$COMPLETIONS_MENU_ROWS`, `$MOUSE_SUPPORT`… | `config.prompt_toolkit`, keyword arguments of ptk's `PromptSession`: `{"complete_style": CompleteStyle.READLINE_LIKE}` is `readline`, `MULTI_COLUMN` is `multi`; no xoxo-specific names yet |
| aliases | `aliases[…] = …`, `alias` | same mapping. **String aliases are run by xonsh, in xonsh syntax** [open, notes] |
| `source FILE` | runs a xonsh file; `source-bash`, `source-zsh` | runs a xoxo file in the session (decisions 56, 100); `source-xonsh` for xonsh files, `source-bash` as in xonsh. A syntax error in a file not named `.xo` hints at both |
| decorator aliases | `@thread`, `@unthread`, `@error_raise`, `@lines`, `@json`, `@path`… | none (decisions 58, 64: removed from the alias table too): capture is fixed (decision 57), failures follow decision 18, conversions are value pipes (`\|> json.loads`, `\|> .splitlines()`, `\|> Path`) |
| builtins (`cd`, `pushd`, `exit`, …) | xonsh's | the same, run by xonsh; settings they read (`$AUTO_PUSHD`, `$CDPATH`, …) apply |
| `cd -` | goes back, prints nothing; before any `cd`, stays in place with status 0 | goes back and prints the directory, as bash (decision 75); before any `cd` it fails with `cd: OLDPWD not set` and status 1 (xonsh stays in place); `cd` otherwise xonsh's |
| `jobs`, `fg`, `bg` | xonsh's: `jobs` prints job dicts, `fg`/`bg` take a number or `+`/`-` | bash's words: `[1]+  Stopped                 sleep 30`, `fg` prints the command, `bg` prints `[1]+ cmd &`; `%N`, `%+`, `%%`, `%-` accepted; `fg` gives the job's status (130 after ^C, 148 if stopped again); `fg: %9: no such job`, `fg: no current job` with status 1 (decision 74) |
| settings of xonsh's shell (`$AUTO_CD`, `$XONSH_SHOW_TRACEBACK`, `$PROMPT`, `$XONSH_HISTORY_*`, `$COMPLETIONS_*`) | yes | no effect: xoxo has its own REPL |
| `$XONSH_SUBPROC_*RAISE_ERROR`, `$XONSH_CAPTURE_ALWAYS` | yes | pinned by xoxo, do not change them |
| `xonsh -c` | yes | `xoxo -c` |
| Python-heavy file | – | `@@` as the first line makes top-level statements P (decision 15) |

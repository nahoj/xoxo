# xoxo for xonsh users

*Generated from `docs/xonsh.toml` by `tools/gen_docs.py`; do not edit. Edit the TOML, then run `uv run python tools/gen_docs.py`.* The same rows can be sorted by reason and filtered in [xonsh.html](xonsh.html).

What changes, for someone who knows xonsh, in what they type and what they get back. xoxo runs on the xonsh runtime (processes, environment, aliases, builtins, job control), so much of what happens after parsing is the same; the syntax in front of it is not. xonsh behaviour was checked on xonsh 0.25 with `xonsh --no-rc`.

**Why** gives the reasons, then the decisions (`#n`, in `ARCHITECTURE.md` section 17):

- **intent**: what xoxo is for: lexical modes, left-to-right typing, predictable completion
- **robustness**: fail loudly instead of guessing
- **bash**: bash's or POSIX's way, judged better than xonsh's for that case
- **python**: Python's own rule, kept
- **runtime**: forced by (or kept from) running on the xonsh runtime
- **simplicity**: one way where xonsh has several

**Tag** says who decided; no tag means xonsh's or Python's behaviour kept, or a detail:

- **[author]**: the author wrote or chose it
- **[author-via-agent]**: an agent proposed it, the author said yes or chose among options
- **[agent]**: an agent's decision the author has not confirmed
- **[open]**: waits for the author (the text gives the interim)

A row marked `[later]`, `[no]` or `[open]` in its text is not built.


## 1. Things to unlearn

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
|  | `x` to show a variable | `@ x`<br>`x` alone runs the command `x`. `print(x)`, `os.chdir(d)` work as typed: a `(` in the first word means Python (decision 41). | intent #41 | [author] |
|  | `$[cmd]` | `cmd`, or `$ cmd`<br>`$[…]` at the start of a word is an error: "`$[…]` is xonsh's form", hint "write the command alone, or `$ cmd` where a value is expected". | simplicity |  |
|  | `!(cmd).out`, `![cmd].out` | `![-o cmd].out`<br>`![…]` and `!(…)` capture nothing unless a flag asks (`-o`, `-e`, `-oe`); reading `.out` then is an error with the hint. `!(…)` is a running `Job` (decision 57). | robustness #57 | [author] |
| split output into arguments | `@$(cmd)` | [later], spelling not fixed (`@($(cmd).split())` meanwhile). `@$(…)` at the start of a word is an error with this hint (decision 52); `x@$(cmd)` is `x@` + `$(cmd)`. | intent, robustness #52 | [agent] |
|  | `echo "a\tb"` (tab) | `echo @("a\tb")`<br>Double quotes follow bash: `\t` stays two characters. | bash |  |
|  | `echo '$HOME'` (xonsh expands it!) | `echo "$HOME"`<br>Single quotes are literal, as in bash. | bash |  |
| for one command | `$FOO='bar' cmd` (the value is a Python expression: `$FOO=bar cmd` is a `NameError`) | `FOO=bar cmd`; `$FOO=… cmd` is an error with a hint (decision 52) | bash #52 | [agent] |
|  | `cmd e> err.txt`, `a>`, `e>o` | `2> err.txt`, `&>`, `2>&1`<br>an error with the bash spelling as hint, when the word before `>` is exactly `e o a err out all` (decision 61); `e >f`, `'e'>f`, `x2> f` are ordinary. | bash #61 | [author] |
| `&&`, `\|\|` | between commands; also `and`/`or`; in Python mode `&&` means `and` | between commands only; in P they are errors with a hint for `and`/`or`; a Python operand only as the last one: `make && @ notify()` (decision 7). `cmd1 and cmd2` is not a chain: `and` and `or` are not operators between commands. | bash, robustness #7 | [agent] |
| decorator aliases | `@thread`, `@unthread`, `@error_raise`, `@lines`, `@json`, `@path`… | none (decisions 58, 64: removed from the alias table too): capture is fixed (decision 57), failures follow decision 18, conversions are value pipes (`\|> json.loads`, `\|> .splitlines()`, `\|> Path`). `@name text` is an error with a hint (decision 58). | simplicity, robustness #18 #57 #58 #64 | [agent] |


## 2. Modes: how a line is read

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| Choosing Python vs subprocess | Per line, by context: if the names of an expression are not defined variables, try subprocess mode; fall back to Python (`ls = 44` turns `ls -l` into arithmetic). | Lexical, never depends on runtime state: top level is U (Unix), blocks are P (Python); `$ ` and `@ ` switch explicitly (SPEC §1–§2). | intent |  |
| Python statement at top level | just works | Starts with a Python keyword (`import`, `for`, `if`, `def`, `with`, …), a decorator, `NAME = …` / `$NAME = …` / `d[k] += …`, or a first word containing `(` (`print(x)`, `$PATH.append(p)`, decision 41) → P. Anything else (`x`, `x + 1`, `[a, b]`) needs `@ `. | intent #41 | [author] |
| Command inside a block | just works (`ls -l` in a `for` body) | needs `$ ` (`    $ ls -l`); a bare `ls -l` in a block is a compile error ("an expression statement must be a call", hint `$ `); also after a header colon on the same line: `for f in fs: $ rm @(f)` (xonsh guesses there too: `if x: ls` runs `ls`). Decision 94 (interim, to confirm): the mode after a colon is P, as on the next line. | intent #94 | [open] |
| Commands named like keywords | `type`, `import`… guessed (`$XONSH_BUILTINS_TO_CMD`) | always P at statement start; run them with `$ type ls`. `and as in is or` are not keywords there (decision 20), so `as -o x.o x.s` runs. | intent #20 | [agent] |
| Explicit forms | `$(…)` `!(…)` `$[…]` `![…]` `@(…)` `@$(…)` `${…}` | `$(…)` `![…]` `!(…)` `@(…)`, with capture flags (`$(-e …)`, `![-o …]`); open forms `$ L` and `@ X` (no closing bracket; only where nothing can follow, SPEC §7) | intent |  |
| Several statements on a line | Python rules | `;` separates statements; the next one starts in the mode of the previous one (decision 53): `@ x = 3; x + 1` is P throughout, `ls; cd src` U throughout. | intent #53 | [author] |
| `@` | the session object ("conch": `@.env`, `@.imp`, `@.lastcmd`), `@(…)`, matmul, decorators | `@ ` = Python mode, `@(…)` = Python value, `@name` = decorator, matmul after an operand. No conch [open, notes]. | intent | [open] |
| Prompt | `@ ` | `xoxo$ ` by default (configurable, decision 60); docs write examples after `$ `, which pastes as the U sigil | intent #60 | [author] |

Copying from xonsh's own documentation: its examples are written after a `@ ` prompt, and `@ expr` happens to be xoxo's Python form, so most Python-mode examples work as pasted.


## 3. Running and capturing

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| run, output to terminal | `cmd`, `$[cmd]` | `cmd`, `$ cmd` | runtime |  |
| run, get a result object, output to terminal | `![cmd]` (`HiddenCommandPipeline`) | `![cmd]`, or `$ cmd` where a value is expected (`if $ git diff --quiet:`)<br>same spelling | runtime |  |
| run, capture stdout and stderr into an object | `!(cmd)` | `![-oe cmd]` (`-o` stdout only, `-e` stderr only)<br>xoxo captures only what flags ask, whatever the command (SPEC §4.3): no threadable guessing, no `@thread`/`@unthread`. | intent, robustness |  |
| capture stdout and stderr as one text | `$(cmd 2>&1)` | `$(-e cmd)`; stderr only: `$(-eO cmd)` | simplicity |  |
| capture stdout as text | `$(cmd)` | `$(cmd)`<br>xonsh strips the trailing newline only of single-line output (`'a\nb\n'` stays); xoxo strips all trailing newlines, like bash. | bash |  |
| lines of output | `$(cmd).splitlines()`, iterate over `!(cmd)` | `$(cmd).splitlines()`, or `cmd \|> .splitlines()`<br>`Result` is not iterable. | simplicity |  |
| background | `cmd &` | `cmd &`; `j = !(cmd)`, `j.wait()`<br>`&` and `!(…)` only on a single pipeline (decision 8). At the prompt, `cmd &` prints bash's `[1] PID` and later `[1]+  Done …` instead of xonsh's job dict (decision 66). | bash #8 #66 | [agent] |
| `cd` inside a capture | `$(cd /tmp)` changes the shell's cwd | `$(…)` and `( … )` are subshells: cwd, env, dirstack, umask restored (SPEC §4.4)<br>bash | bash |  |
| subshell group | – | `(cd src && make)`, `( … ) > log`<br>bash | bash |  |


### The result object

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| exit status | `.returncode`, `.rtn` | `.returncode` (decision 54) | runtime #54 | [author] |
| every status of a pipeline | `.pipestatus` | `.pipestatus` (decision 54) | runtime #54 | [author] |
| stdout / stderr | `.out` (stripped), `.err`, `.output`, `.errors`, `.lines` | `.out`, `.err` (not stripped; an error when not captured) | robustness |  |
| truth | true when status is 0 | same | runtime |  |
| `== 2` | equal to its return code | `TypeError` (write `.returncode == 2`) | robustness |  |
| iteration | lines of output | not iterable | robustness |  |
| non-blocking | `!(…)` returns before the end; attribute access waits | `!(…)` returns a `Job`; `.wait()` gives the `Result`; a `Job`'s truth and `Result` attributes are errors (no hidden wait). `![…]` waits. | robustness |  |
| last command | `@.lastcmd`, `$LAST_RETURN_CODE` (interactive only) | `$?` (a `Result`, in P), `$?` as text in U words (`echo $?`); `$LAST_RETURN_CODE` kept equal to `$?.returncode`, in scripts too (decision 55) | bash #55 | [author] |


## 4. Failures

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| A failing command at the prompt | raises silently (`$XONSH_SUBPROC_RAISE_ERROR`, on by default); the rest of the input is skipped | sets `$?`, never raises | bash #18 | [agent] |
| … in a script | raises if the *last executed* command of the statement failed: `test -f x && source x` raises when `x` is missing | raises if the *last operand* failed, statically, like bash `set -e`: the same line does not raise | bash #18 | [agent] |
| `$(failing)` | raises | raises `CommandError` | robustness #18 | [agent] |
| `![…]`, `!(…)` | never raise | `![…]` and `Job.wait()` never raise | simplicity #18 | [agent] |
| exception type | `subprocess.CalledProcessError` | `CommandError`, a subclass of `subprocess.CalledProcessError` (decision 51); `from xoxo import CommandError` to catch it by name (decision 99) | python #51 #99 | [agent] |
| script exit status after a failure | 1 | the failed command's status (decision 49) | bash #49 | [agent] |
| killed by signal n | status `-n` | `128 + n` (decision 24, bash) | bash #24 | [agent] |
| command not found | status 1; xonsh's message, suggestions, and the system's `command-not-found` | status 127 and one line `xoxo: NAME: command not found` (bash; decision 70), written where the command's `2>` goes, plus one `hint:` line for a Python name (`x \|> len`) and for `export`, `unset`, `alias`, `history`, `type` (decision 73) | bash, robustness #18 #70 #73 | [agent] |
| tuning | `$XONSH_SUBPROC_RAISE_ERROR`, `$XONSH_SUBPROC_CMD_RAISE_ERROR` | no option; xoxo pins xonsh's own to off | runtime |  |


## 5. Words and strings (U side)

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| `'…'` | Python string; **`$VAR` expanded**; Python escapes (`'a\tb'` is a tab) | literal, as in bash<br>Matters for jq, awk, sed and regexes. | bash |  |
| `"…"` | Python string; `$VAR` expanded; `$(…)` and `@(…)` *not* substituted; Python escapes | bash rules: `$NAME`, `${NAME}`, `$?`, `$(…)`, `@(…)` substituted; only `\\ \" \$ \@` and backslash-newline are escapes | bash |  |
| `r"…"`, `f"…"`, `p"…"` in a command | supported | error with hint `@(f"…")` | bash |  |
| Bare `\` | – | escapes a U-special character; otherwise kept: `rg \bfoo\b` works (decision 14) | bash, intent #14 | [agent] |
| `$UNSET` in a command | left as the text `$UNSET` | error; `${UNSET:-default}` for optional values | robustness |  |
| `${expr}` | environment lookup by Python expression; `${...}` is the env object | `${NAME}` only; `${NAME:-default}` | bash |  |
| `@(x)` | `str(x)` for anything; a list gives several args; a callable in first position is an alias | str, path, bytes, numbers, iterables (SPEC §8.1); `None`, `Result` and other objects are errors; no callables | robustness |  |
| `pre@(['a','b'])post` | `preapost prebpost` | same | runtime |  |
| `@` inside a word | `user@host` literal | literal except `@(` (and a word starting with `@$(`, decision 52) | runtime #52 | [agent] |
| `#` | comment at the start of a word (`echo a#b` prints `a#b`); quirk: not after `;` (`a;#c` runs `#c`) | comment at the start of a word, after `;` too | bash |  |
| `~`, `~user` | expanded at the start of a word and after any `=` (`x=~/y`, `--prefix=~/y`), not after `:` | same (decision 59)<br>bash expands `x=~/y` but not `--prefix=~/y`; zsh neither. | bash #59 | [author] |
| Globs `* ? [ ] **` | expanded; no match → the pattern is passed as is | expanded, sorted, dot files only with a leading `.`; **no match → error** (an option later)<br>Same choice as zsh. | robustness |  |
| Regex / path globs | `` `re` ``, `` g`…` ``, `` p`…` `` | backquotes reserved; Python's `glob`/`Path.glob` in P | simplicity |  |
| Brace expansion `{a,b}` `{1..3}` | syntax error (xontrib) | as bash, via `bracex` (S§5.3); a brace command name is an error | bash #109 |  |
| Line continuation | backslash; brackets | backslash; after a trailing `\|`, `&&`, `\|\|`, `\|>`…; inside quotes and `$(` | bash |  |

`$NAME` in a word is one argument and is never split: `EDITOR="code -w"` needs `@(shlex.split($EDITOR)) file` in both shells.


## 6. Environment variables

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| read / assign / delete in Python | `$X`, `$X = …`, `del $X` | same (statement-start rule for `$X = …` at top level) | runtime |  |
| typed values (`$PATH` is a list, `*PATH`/`*DIRS` are `EnvPath`) | yes | same: the values live in xonsh's `Env` | runtime |  |
| unset in Python | `KeyError` | `KeyError` | python |  |
| `NAME=value` alone | – | error: write `$NAME = "value"` | robustness |  |
| temporary change | `with @.env.swap(FOO=1):` | no syntax; `__xonsh__.env.swap(…)` works because xonsh links `__xonsh__` into builtins [open, notes] | runtime | [open] |
| documentation | `$VAR?`, `@.env.help(…)` | shown by completion after `$` | intent |  |


## 7. Pipes, lists, redirections

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| stream pipes | `\|` (no `\|&`) | `\|`, `\|&` | bash |  |
| Python function in a pipeline | `cmd \| @(lambda args, stdin: …)`, callable aliases | value pipes: `cmd \|> f`, `cmd \|> it.upper()`, `data \|$ cmd`, `cmd <\| data` (SPEC §6.2); callable *aliases* (named) still work | intent |  |
| `!` negation | – (syntax error) | `! cmd` | bash |  |
| redirections | `> >> < 2> 2>&1 &>`; xonsh-only `e> o> a> all> err> out> e>o …` | bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; the `e>` family is an error with a hint (decision 61) | bash #61 | [author] |
| `2>&1` order | stderr follows stdout's final target whatever the order | same on commands (runtime, decision 28); bash's order on groups (decision 50) | runtime #28 #50 | [agent] |
| `a > f \| b`, `a \| b < f` | runtime error | compile error (decision 46) | robustness #46 | [agent] |
| here-string | – (syntax error) | `<<< word` | bash |  |
| heredoc | – | – (`<<<` with a triple-quoted string, or `<\|`) | simplicity |  |


## 8. Python side (P)

P is plain Python parsed by the running interpreter, plus `$NAME`, `$?`, `$(…)`, `![…]`, `!(…)`, `$ L` in a few positions (SPEC §7), the value pipes and `it`.

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| Python versions | xonsh's own parser | `ast.parse` of the running Python | python |  |
| `$ L` as a value | – | allowed after `return`, in `if`/`while`/`for … in`/`with` headers, as an operand of `not`/`and`/`or`/comparisons; not in an assignment value or inside brackets (use `![…]`) | intent |  |
| Path literals `p"…"` | yes | [no] for now (`Path("…")`) | simplicity |  |
| Help `x?`, `x??` | yes | [no] | simplicity |  |
| Macros `f!(…)`, `with! …` | yes | [no] | simplicity |  |
| Inline import `@.imp.json` | yes | [open, notes] | simplicity | [open] |
| One-line nested blocks | a syntax error (one compound statement per line, as Python) | `with open(p) as fh: for line in fh: print(line)`. A clause on the next line lines up with its header as in Python (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's; after `@ if`, at the column of `if`); on the same line it takes the innermost header that can (`if a: if b: x() else: y()`); a block after such a line is indented past its header's column (S§2, decisions 91, 92, 102–105) | intent #91 #92 #102 #103 #104 #105 | [open] |
| Arrow lambdas `x => …` | – | [later] (decision 39) | intent #39 |  |
| `&&`/`\|\|` in Python | `and`/`or` | syntax error with hint | robustness |  |


## 9. Shell, configuration, scripts

|  | xonsh | xoxo | why | tag |
|---|---|---|---|---|
| rc file | `~/.xonshrc`, `~/.config/xonsh/rc.xsh`, `rc.d/` | `~/.config/xoxo/rc.xo` (xoxo syntax), read by the interactive shell only; an error in it does not stop the shell; xonsh rc files and xontribs are not loaded (decisions 36, 65) | simplicity #36 #65 | [agent] |
| script extension | `.xsh` | `.xo` (no import hook yet) | simplicity |  |
| script arguments | `$ARGS`, `$ARG0`…, `sys.argv` | `sys.argv` (decision 37) | python #37 |  |
| prompt | `$PROMPT` with `{fields}`, `$RIGHT_PROMPT`… | `config.prompt` (`from xoxo.config import config` in `rc.xo`), a string or a callable (starship: `lambda: $(starship prompt --status=@($?.returncode))`); commands the callable runs do not change `$?` | simplicity |  |
| history | xonsh backends (json, sqlite), `history` command | prompt_toolkit's `FileHistory` (atuin recommended); an input that starts with a space is not stored (bash's `ignorespace`); no `history` command: `history` is a command not found whose hint says where the history is (decision 72) | simplicity #72 | [agent] |
| syntax highlighting | pygments styles (`$XONSH_COLOR_STYLE`), `$XONSH_STYLE_OVERRIDES` | lexical coloring of the line by mode and token kind (Unix command, word, string, variable, Python keyword, name, …); ANSI color names; `config.highlight`, `config.style` (decision 84). A command that does not exist is not marked | intent #84 | [agent] |
| completion | xonsh completers, xontribs | own engine; carapace for arguments; xonsh completers are not used | intent |  |
| completion display, other prompt_toolkit settings | `$COMPLETIONS_DISPLAY` (`single`, `multi`, `readline`), `$COMPLETIONS_MENU_ROWS`, `$MOUSE_SUPPORT`… | `config.prompt_toolkit`, keyword arguments of ptk's `PromptSession`: `{"complete_style": CompleteStyle.READLINE_LIKE}` is `readline`, `MULTI_COLUMN` is `multi`; no xoxo-specific names yet | runtime |  |
| aliases | `aliases[…] = …`, `alias` | same mapping. **String aliases are run by xonsh, in xonsh syntax** [open, notes] | runtime | [open] |
| `source FILE` | runs a xonsh file; `source-bash`, `source-zsh` | runs a xoxo file in the session (decisions 56, 100); `source-xonsh` for xonsh files, `source-bash` as in xonsh. A syntax error in a file not named `.xo` hints at both | intent #56 #100 | [agent] |
| builtins (`cd`, `pushd`, `exit`, …) | xonsh's | the same, run by xonsh; settings they read (`$AUTO_PUSHD`, `$CDPATH`, …) apply | runtime |  |
| `cd -` | goes back, prints nothing; before any `cd`, stays in place with status 0 | goes back and prints the directory, as bash (decision 75); before any `cd` it fails with `cd: OLDPWD not set` and status 1 (xonsh stays in place); `cd` otherwise xonsh's | bash #75 | [agent] |
| `jobs`, `fg`, `bg` | xonsh's: `jobs` prints job dicts, `fg`/`bg` take a number or `+`/`-` | bash's words: `[1]+  Stopped                 sleep 30`, `fg` prints the command, `bg` prints `[1]+ cmd &`; `%N`, `%+`, `%%`, `%-` accepted; `fg` gives the job's status (130 after ^C, 148 if stopped again); `fg: %9: no such job`, `fg: no current job` with status 1 (decision 74) | bash #74 | [agent] |
| settings of xonsh's shell (`$AUTO_CD`, `$XONSH_SHOW_TRACEBACK`, `$PROMPT`, `$XONSH_HISTORY_*`, `$COMPLETIONS_*`) | yes | no effect: xoxo has its own REPL | simplicity |  |
| `$XONSH_SUBPROC_*RAISE_ERROR`, `$XONSH_CAPTURE_ALWAYS` | yes | pinned by xoxo, do not change them | runtime |  |
| `xonsh -c` | yes | `xoxo -c` | runtime |  |
| Python-heavy file | – | `@@` as the first line makes top-level statements P (decision 15) | intent #15 | [agent] |

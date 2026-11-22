# xoxo for xonsh users

*Generated from `docs/differences_from_xonsh.toml` by `tools/gen_docs.py`; do not edit. Edit the TOML, then run `uv run python tools/gen_docs.py`.* The same rows can be sorted by reason and filtered in [differences_from_xonsh.html](differences_from_xonsh.html).

What changes, for someone who knows xonsh, in what they type and what they get back. xoxo runs on the xonsh runtime (processes, environment, aliases, builtins, job control), so much of what happens after parsing is the same; the syntax in front of it is not. xonsh behaviour was checked on xonsh 0.25 with `xonsh --no-rc`.

**Decisions** gives the numbers (`#n`) of the decisions the row comes from.

**Why** gives the reasons:

- **intent**: what xoxo is for: lexical modes, left-to-right typing, predictable completion
- **robustness**: fail loudly instead of guessing
- **bash**: bash's or POSIX's way, judged better than xonsh's for that case
- **python**: Python's own rule, kept
- **runtime**: forced by (or kept from) running on the xonsh runtime
- **simplicity**: one way where xonsh has several

**Tag** says who decided; no tag means xonsh's or Python's behaviour kept, or a detail:

- **[PO]**: the PO wrote or chose it
- **[PO-via-agent]**: an agent proposed it, the PO said yes or chose among options
- **[agent]**: an agent's decision the PO has not confirmed
- **[open]**: waits for the PO (the text gives the interim)

A row marked `[later]`, `[no]` or `[open]` in its text is not built.


## 1. Things to unlearn

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
|  | `x` to show a variable | `@ x`<br>`x` alone runs the command `x`. `print(x)`, `os.chdir(d)` work as typed: a `(` in the first word means Python. | intent | #41 | [PO] |
|  | `$[cmd]` | `cmd`, or `$ cmd`<br>`$[…]` at the start of a word is an error: "`$[…]` is xonsh's form", hint "write the command alone, or `$ cmd` where a value is expected". | simplicity |  |  |
|  | `!(cmd).out`, `![cmd].out` | `![-o cmd].out`<br>`![…]` and `!(…)` capture nothing unless a flag asks (`-o`, `-e`, `-oe`); reading `.out` then is an error with the hint. `!(…)` is a running `Job`. | robustness | #57 | [PO] |
| split output into arguments | `@$(cmd)` | [later], spelling not fixed (`@($(cmd).split())` meanwhile). `@$(…)` at the start of a word is an error with this hint; `x@$(cmd)` is `x@` + `$(cmd)`. | intent, robustness | #52 | [agent] |
|  | `echo "a\tb"` (tab) | `echo @("a\tb")`<br>Double quotes follow bash: `\t` stays two characters. | bash |  |  |
|  | `echo '$HOME'` (xonsh expands it!) | `echo "$HOME"`<br>Single quotes are literal, as in bash. | bash |  |  |
| for one command | `$FOO='bar' cmd` (the value is a Python expression: `$FOO=bar cmd` is a `NameError`) | `FOO=bar cmd`; `$FOO=… cmd` is an error with a hint | bash | #52 | [agent] |
|  | `cmd e> err.txt`, `a>`, `e>o` | `2> err.txt`, `&>`, `2>&1`<br>an error with the bash spelling as hint, when the word before `>` is exactly `e o a err out all`; `e >f`, `'e'>f`, `x2> f` are ordinary. | bash | #61 | [PO] |
| `&&`, `\|\|` | between commands; also `and`/`or`; in Python mode `&&` means `and` | between commands only; in P they are errors with a hint for `and`/`or`; a Python operand only as the last one: `make && @ notify()`. `cmd1 and cmd2` is not a chain: `and` and `or` are not operators between commands. | bash, robustness | #7 | [agent] |
| decorator aliases | `@thread`, `@unthread`, `@error_raise`, `@lines`, `@json`, `@path`… | none (removed from the alias table too): capture is fixed, failures follow the failure rules, conversions are value pipes (`\|> json.loads`, `\|> .splitlines()`, `\|> Path`). `@name text` is an error with a hint. | simplicity, robustness | #18 #57 #58 #64 | [agent] |


## 2. Modes: how a line is read

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| Choosing Python vs subprocess | Per line, by context: if the names of an expression are not defined variables, try subprocess mode; fall back to Python (`ls = 44` turns `ls -l` into arithmetic). | Lexical, never depends on runtime state: top level is U (Unix), blocks are P (Python); `$ ` and `@ ` switch explicitly (SPEC §1–§2). | intent |  |  |
| Python statement at top level | just works | Starts with a Python keyword (`import`, `for`, `if`, `def`, `with`, …), a decorator, `NAME = …` / `$NAME = …` / `d[k] += …`, or a first word containing `(` (`print(x)`, `$PATH.append(p)`) → P. Anything else (`x`, `x + 1`, `[a, b]`) needs `@ `. | intent | #41 | [PO] |
| Command inside a block | just works (`ls -l` in a `for` body) | needs `$ ` (`    $ ls -l`); a bare `ls -l` in a block is a compile error ("an expression statement must be a call", hint `$ `); also after a header colon on the same line: `for f in fs: $ rm @(f)` (xonsh guesses there too: `if x: ls` runs `ls`). | intent | #94 | [PO] |
| Commands named like keywords | `type`, `import`… guessed (`$XONSH_BUILTINS_TO_CMD`) | always P at statement start; run them with `$ type ls`. `and as in is or` are not keywords there, so `as -o x.o x.s` runs. | intent | #20 | [agent] |
| Explicit forms | `$(…)` `!(…)` `$[…]` `![…]` `@(…)` `@$(…)` `${…}` | `$(…)` `![…]` `!(…)` `@(…)`, with capture flags (`$(-e …)`, `![-o …]`); `${ L }` (bash 5.3's capture without subshell); open forms `$ L` and `@ X` (no closing bracket; only where nothing can follow, SPEC §7) | intent |  |  |
| Several statements on a line | Python rules | `;` separates statements; the next one starts in the mode of the previous one: `@ x = 3; x + 1` is P throughout, `ls; cd src` U throughout. | intent | #53 | [PO] |
| `@` | the session object ("conch": `@.env`, `@.imp`, `@.lastcmd`), `@(…)`, matmul, decorators | `@ ` = Python mode, `@(…)` = Python value, `@name` = decorator, matmul after an operand, `@.` = xoxo's session object: `@.env`, `@.imp`, `@.lastcmd` only (not xonsh's `XSH`: `@.ctx`, `@.shell`… are errors). | intent, runtime | #119 | [PO-via-agent] |
| Prompt | `@ ` | `xoxo$ ` by default (configurable); docs write examples after `$ `, which pastes as the U sigil | intent | #60 | [PO] |

Copying from xonsh's own documentation: its examples are written after a `@ ` prompt, and `@ expr` happens to be xoxo's Python form, so most Python-mode examples work as pasted.


## 3. Running and capturing

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| run, output to terminal | `cmd`, `$[cmd]` | `cmd`, `$ cmd` | runtime |  |  |
| run, get a result object, output to terminal | `![cmd]` (`HiddenCommandPipeline`) | `![cmd]`, or `$ cmd` where a value is expected (`if $ git diff --quiet:`)<br>same spelling | runtime |  |  |
| run, capture stdout and stderr into an object | `!(cmd)` | `![-oe cmd]` (`-o` stdout only, `-e` stderr only)<br>xoxo captures only what flags ask, whatever the command (SPEC §4.3): no threadable guessing, no `@thread`/`@unthread`. | intent, robustness |  |  |
| capture stdout and stderr as one text | `$(cmd 2>&1)` | `$(-e cmd)`; stderr only: `$(-eO cmd)` | simplicity |  |  |
| capture stdout as text | `$(cmd)` | `$(cmd)`<br>xonsh strips the trailing newline only of single-line output (`'a\nb\n'` stays); xoxo strips all trailing newlines, like bash. | bash |  |  |
| lines of output | `$(cmd).splitlines()`, iterate over `!(cmd)` | `$(cmd).splitlines()`, or `cmd \|> .splitlines()`<br>`Result` is not iterable. | simplicity |  |  |
| background | `cmd &` | `cmd &`; `j = !(cmd)`, `j.wait()`<br>`&` and `!(…)` only on a single pipeline. At the prompt, `cmd &` prints bash's `[1] PID` and later `[1]+  Done …` instead of xonsh's job dict. | bash | #8 #66 | [agent] |
| `cd` inside a capture | `$(cd /tmp)` changes the shell's cwd | `$(…)` and `( … )` are subshells: cwd, env, dirstack, umask restored (SPEC §4.4)<br>bash | bash |  |  |
| subshell group | – | `(cd src && make)`, `( … ) > log`<br>bash | bash |  |  |


### The result object

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| exit status | `.returncode`, `.rtn` | `.returncode` | runtime | #54 | [PO] |
| every status of a pipeline | `.pipestatus` | `.pipestatus` | runtime | #54 | [PO] |
| stdout / stderr | `.out` (stripped), `.err`, `.output`, `.errors`, `.lines` | `.out`, `.err` (not stripped; an error when not captured) | robustness |  |  |
| truth | true when status is 0 | same | runtime |  |  |
| `== 2` | equal to its return code | `TypeError` (write `.returncode == 2`) | robustness |  |  |
| iteration | lines of output | not iterable | robustness |  |  |
| non-blocking | `!(…)` returns before the end; attribute access waits | `!(…)` returns a `Job`; `.wait()` gives the `Result`; a `Job`'s truth and `Result` attributes are errors (no hidden wait). `![…]` waits. | robustness |  |  |
| last command | `@.lastcmd`, `$LAST_RETURN_CODE` (interactive only) | `$?` (a `Result`, in P), `$?` as text in U words (`echo $?`); `$LAST_RETURN_CODE` kept equal to `$?.returncode`, in scripts too | bash | #55 | [PO] |


## 4. Failures

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| A failing command at the prompt | raises silently (`$XONSH_SUBPROC_RAISE_ERROR`, on by default); the rest of the input is skipped | sets `$?`, never raises | bash | #18 | [agent] |
| … in a script | raises if the *last executed* command of the statement failed: `test -f x && source x` raises when `x` is missing | raises if the *last operand* failed, statically, like bash `set -e`: the same line does not raise | bash | #18 | [agent] |
| `$(failing)` | raises | raises `CommandError` | robustness | #18 | [agent] |
| `![…]`, `!(…)` | never raise | `![…]` and `Job.wait()` never raise | simplicity | #18 | [agent] |
| exception type | `subprocess.CalledProcessError` | `CommandError`, a subclass of `subprocess.CalledProcessError`; `from xoxo import CommandError` to catch it by name | python | #51 #99 | [agent] |
| script exit status after a failure | 1 | the failed command's status | bash | #49 | [agent] |
| killed by signal n | status `-n` | `128 + n` (bash) | bash | #24 | [agent] |
| command not found | status 1; xonsh's message, suggestions, and the system's `command-not-found` | status 127 and one line `xoxo: NAME: command not found` (bash), written where the command's `2>` goes, plus one `hint:` line for a Python name (`x \|> len`) and for `export`, `unset`, `alias`, `history`, `type` | bash, robustness | #18 #70 #73 | [agent] |
| tuning | `$XONSH_SUBPROC_RAISE_ERROR`, `$XONSH_SUBPROC_CMD_RAISE_ERROR` | no option; xoxo pins xonsh's own to off | runtime |  |  |


## 5. Words and strings (U side)

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| `'…'` | Python string; **`$VAR` expanded**; Python escapes (`'a\tb'` is a tab) | literal, as in bash<br>Matters for jq, awk, sed and regexes. | bash |  |  |
| `"…"` | Python string; `$VAR` expanded; `$(…)` and `@(…)` *not* substituted; Python escapes | bash rules: `$NAME`, `${NAME}`, `$?`, `$(…)`, `@(…)` substituted; only `\\ \" \$ \@` and backslash-newline are escapes | bash |  |  |
| `r"…"`, `f"…"`, `p"…"` in a command | supported | error with hint `@(f"…")` | bash |  |  |
| Bare `\` | – | escapes a U-special character; otherwise kept: `rg \bfoo\b` works | bash, intent | #14 | [agent] |
| `$UNSET` in a command | left as the text `$UNSET` | error; `${UNSET:-default}` for optional values | robustness |  |  |
| `${expr}` | environment lookup by Python expression; `${...}` is the env object | `${NAME}` only; `${NAME:-default}`; `${ cmd }` with a space is bash 5.3's capture in the current context | bash |  |  |
| `@(x)` | `str(x)` for anything; a list gives several args; a callable in first position is an alias | str, path, bytes, numbers, iterables (SPEC §8.1); `None`, `Result` and other objects are errors; no callables | robustness |  |  |
| `pre@(['a','b'])post` | `preapost prebpost` | same | runtime |  |  |
| `@` inside a word | `user@host` literal | literal except `@(` (and a word starting with `@$(`) | runtime | #52 | [agent] |
| `#` | comment at the start of a word (`echo a#b` prints `a#b`); quirk: not after `;` (`a;#c` runs `#c`) | comment at the start of a word, after `;` too | bash |  |  |
| `~`, `~user` | expanded at the start of a word and after any `=` (`x=~/y`, `--prefix=~/y`), not after `:`; `~nosuchuser` stays as typed | same, but `~name` at the start of a word, for a name that is no user, is an error (quote or escape the `~` to keep it). After an `=` it stays text, and so do `~-`, `~+`, `~N`<br>bash expands `x=~/y` but not `--prefix=~/y`; zsh neither. The error is OSH's `strict_tilde`: a typo in a user name is caught like an unset variable or a glob with no match. | bash, robustness | #59 #110 | [PO-via-agent] |
| Globs `* ? [ ] **` | expanded; no match → the pattern is passed as is | expanded, sorted, dot files only with a leading `.`; **no match → error**, but in a word with braces a glob with no match is dropped, the word failing only when none matches; `config.failglob = False`: the pattern is passed as is<br>bash's `failglob` by default, bash's default as an option. With braces, `*.{py,md}` stays usable where zsh fails on the missing `.md`. | bash, robustness | #116 | [PO] |
| Glob classes `[^a]`, `[[:alpha:]]` | Python's `glob`: `[^a]` is a class of `^` and `a`; `[[:alpha:]]` is no POSIX class | bash's, through wcmatch: `[^a]` is `[!a]`, POSIX classes (`[[:alpha:]]`, `[[:upper:]]*`) [later]; until then Python's, and `[[:alpha:]]` is an unmatched `]` | bash | #138 | [agent] |
| Glob options | `$DOTGLOB`; `**` follows links (Python's `glob`) | `shopt` names over `config`: `dotglob`, `nocaseglob` (bash's), `globfollow` (`**` follows links to directories; on by default, bash ≥ 4.3 never does) [later]. No `extglob`: a run-time option cannot change how a line is read, and `@(` is Python | bash, intent | #138 #139 | [open] |
| Regex / path globs | `` `re` ``, `` g`…` ``, `` p`…` `` | backquotes reserved; Python's `glob`/`Path.glob` in P | simplicity |  |  |
| Brace expansion `{a,b}` `{1..3}` | syntax error (xontrib) | as bash, via `bracex` (S§5.3); a brace command name is an error | bash | #109 |  |
| Line continuation | backslash; brackets | backslash; after a trailing `\|`, `&&`, `\|\|`, `\|>`… (a comment may follow); inside quotes, `$(`, and brackets of a word (`[ -f x` then `]`) | bash | #134 |  |
| Brackets in commands | the lexer matches `( [ {` and the xonsh forms on one stack (Python's tokenizer): a closer of the wrong kind is a SyntaxError; `{a,b}` and `(a)` in `![…]` are SyntaxErrors; `\]` does not escape; `[ -f x ]` inside `![…]` becomes one word `[-fx]`; outside a form an unmatched `]` mangles the line | unquoted `( ) [ ] { }` match by kind, nested, within their command; `\]` and quotes escape; a glob class's content and a `${X:-…}` default do not count; matched brackets keep their bash roles (glob, `[ … ]`, braces, `{}`); an unmatched one is an error everywhere | bash, intent | #134 |  |
| `$((` | `$((1+2))` is a subshell running a command named `1+2` | an error: arithmetic is Python's (`@(n + 1)`); a group right inside `$(` is written with a blank, `$( (…) )`<br>`$(L)` is a subshell already, so `$((cd d && ls))` equals `$(cd d && ls)`. OSH also reads `$((` as arithmetic only. | bash, robustness | #111 | [PO-via-agent] |

`$NAME` in a word is one argument and is never split: `EDITOR="code -w"` needs `@(shlex.split($EDITOR)) file` in both shells.


## 6. Environment variables

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| read / assign / delete in Python | `$X`, `$X = …`, `del $X` | same (statement-start rule for `$X = …` at top level) | runtime |  |  |
| typed values (`$PATH` is a list, `*PATH`/`*DIRS` are `EnvPath`) | yes | same: the values live in xonsh's `Env` | runtime |  |  |
| unset in Python | `KeyError` | `KeyError` | python |  |  |
| `NAME=value` alone | – | error: write `$NAME = "value"` | robustness |  |  |
| temporary change | `with @.env.swap(FOO=1):` | `with @.env.swap(FOO=1):`, same spelling, xoxo's own object (restores the previous values on exit, also after an exception, and removes a name that was unset); `__xonsh__.env.swap(…)` still happens to work (xonsh links `__xonsh__` into builtins; undocumented) | runtime | #119 | [PO] |
| documentation | `$VAR?`, `@.env.help(…)` | shown by completion after `$` | intent |  |  |


## 7. Pipes, lists, redirections

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| stream pipes | `\|` (no `\|&`) | `\|`, `\|&` | bash |  |  |
| Python function in a pipeline | `cmd \| @(lambda args, stdin: …)`, callable aliases | value pipes: `cmd \|> f`, `cmd \|> it.upper()`, `data \|$ cmd`, `cmd <\| data` (SPEC §6.2); callable *aliases* (named) still work | intent |  |  |
| `!` negation | – (syntax error) | `! cmd` | bash |  |  |
| redirections | `> >> < 2> 2>&1 &>`; xonsh-only `e> o> a> all> err> out> e>o …` | bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; the `e>` family is an error with a hint | bash | #61 | [PO] |
| `2>&1` order | stderr follows stdout's final target whatever the order | same on commands (runtime); bash's order on groups | runtime | #28 #50 | [agent] |
| `a > f \| b`, `a \| b < f` | runtime error | compile error | robustness | #46 | [agent] |
| here-string | – (syntax error) | `<<< word` | bash |  |  |
| heredoc | – | – (`<<<` with a triple-quoted string, or `<\|`) | simplicity |  |  |


## 8. Python side (P)

P is plain Python parsed by the running interpreter, plus `$NAME`, `$?`, `$(…)`, `![…]`, `!(…)`, `$ L` in a few positions (SPEC §7), the value pipes and `it`.

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| Python versions | xonsh's own parser | `ast.parse` of the running Python | python |  |  |
| `$ L` as a value | – | allowed after `return`, in `if`/`while`/`for … in`/`with` headers, as an operand of `not`/`and`/`or`/comparisons; not in an assignment value or inside brackets (use `![…]`) | intent |  |  |
| Path literals `p"…"` | yes | [no] for now (`Path("…")`) | simplicity |  |  |
| Help `x?`, `x??` | yes | [no] | simplicity |  |  |
| Macros `f!(…)`, `with! …` | yes | [no] | simplicity |  |  |
| Inline import `@.imp.json` | yes | same (`@.imp.json.dumps(x)`); a submodule is imported when it is missing (`@.imp.xml.etree.ElementTree`) | intent | #119 | [PO] |
| One-line nested blocks | a syntax error (one compound statement per line, as Python) | `with open(p) as fh: for line in fh: print(line)`. A clause on the next line lines up with its header as in Python (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's; after `@ if`, at the column of `if`); on the same line it takes the innermost header that can (`if a: if b: x() else: y()`); a block after such a line is indented past its header's column, by any width (S§2) | intent | #91 #92 #102 #103 #104 #105 | [PO-via-agent] |
| Arrow lambdas `x => …` | – | [later] | intent | #39 |  |
| `&&`/`\|\|` in Python | `and`/`or` | syntax error with hint | robustness |  |  |


## 9. Shell, configuration, scripts

|  | xonsh | xoxo | why | decisions | tag |
|---|---|---|---|---|---|
| rc file | `~/.xonshrc`, `~/.config/xonsh/rc.xsh`, `rc.d/` | `~/.config/xoxo/rc.xo` (xoxo syntax), read by the interactive shell only; an error in it does not stop the shell; xonsh rc files and xontribs are not loaded | simplicity | #36 #65 | [agent] |
| editor support | the third-party xonsh-language-server, with a TextMate grammar or tree-sitter for colours | `xoxo-lsp`, installed with xoxo: the scanner's classes as semantic tokens, the compiler's errors, the prompt's completion; no grammar for the editor to keep in step (docs/xoxo-lsp.md) | intent | #123 #124 #125 | [agent] |
| script extension | `.xsh` | `.xo` (no import hook yet) | simplicity |  |  |
| script arguments | `$ARGS`, `$ARG0`…, `sys.argv` | `sys.argv` | python | #37 |  |
| prompt | `$PROMPT` with `{fields}`, `$RIGHT_PROMPT`… | `config.prompt` (`from xoxo.config import config` in `rc.xo`), a string or a callable (starship: `lambda: $(starship prompt --status=@($?.returncode))`); commands the callable runs do not change `$?` | simplicity |  |  |
| history | xonsh backends (json, sqlite), `history` command | prompt_toolkit's `FileHistory` (atuin recommended, loaded from the rc file with its own `atuin init xonsh`); an input that starts with a space is not stored (bash's `ignorespace`); no `history` command: `history` is a command not found whose hint says where the history is | simplicity | #72 | [agent] |
| syntax highlighting | pygments styles (`$XONSH_COLOR_STYLE`), `$XONSH_STYLE_OVERRIDES` | lexical coloring of the line by mode and token kind (Unix command, word, string, variable, Python keyword, name, …); ANSI color names; `config.highlight`, `config.style`. A command that does not exist is not marked | intent | #84 | [agent] |
| completion | xonsh completers, xontribs | own engine; carapace for arguments; xonsh completers are not used | intent |  |  |
| completion display, other prompt_toolkit settings | `$COMPLETIONS_DISPLAY` (`single`, `multi`, `readline`), `$COMPLETIONS_MENU_ROWS`, `$MOUSE_SUPPORT`… | `config.prompt_toolkit`, keyword arguments of ptk's `PromptSession`: `{"complete_style": CompleteStyle.READLINE_LIKE}` is `readline`, `MULTI_COLUMN` is `multi`; no xoxo-specific names yet | runtime |  |  |
| aliases | `aliases[…] = …`; a string alias is xonsh code (`ExecAlias`) or a list split by xonsh's lexer | same mapping. **A string alias is xoxo U** [later], compiled when it is set (a syntax error is raised there, located in `<alias NAME>`), whoever sets it (also a `.xsh` file); until then string aliases run in xonsh syntax | intent | #135 | [PO] |
| string alias: arguments and kinds | a list alias gets the arguments appended; an `ExecAlias` gets them as `$args`, `$arg0`… only; any alias runs anywhere (an `ExecAlias` as a callable, in a thread) | arguments always appended to the alias's last command, no `$args` [later]. A one-command alias replaces the command; a pipeline alias is spliced into the user's pipeline (`psg x \| wc -l` is `ps aux \| grep x \| wc -l`); an alias of several commands (`cd .. && ls`) runs alone as a group in the current context, and as a stage of a pipeline, with `&` or in `!(…)` it is an error (interim) [later]<br>bash reads an alias's text into the line, so `up \| wc` is `cd .. && ls \| wc`; xoxo keeps bash's meaning where it is clear and its rule that a group is a whole pipeline where it is not. | bash, robustness | #135 | [open] |
| list aliases `["ls", "-la"]` | resolved by xonsh, whose `expand_path` expands `$NAME` and `~` in the alias's words | resolved by xoxo, the words literal (`["echo", "$HOME"]` prints `$HOME`) [later] | robustness | #135 | [agent] |
| `alias`, `unalias` | no `alias` command | bash's `alias NAME=TEXT…`, `alias`, `alias -p`, `alias NAME`, `unalias NAME…` (builtins refused, no `-a`), so a file of bash aliases runs with `source-xoxo` [later]; until then `alias` is not found, with the hint `aliases["name"] = "cmd args"` | bash | #136 | [agent] |
| function aliases | `aliases[k] = f`: always run as a callable in a thread; `print` follows the pipe, the commands it runs do not, and a program it starts has no terminal; an exception prints `Exception in thread {…}` | same protocol (`args`, `stdin`, `stdout`, … ; return values). Alone (`f a`, `f > log`, `$(f)`), called on the main thread like a group: its commands, programs and `cd` behave as at the prompt, an exception is a Python exception; `spec` and `stack` are `None` [later]. In a pipeline: xonsh's thread, an exception reported by xoxo [later] | robustness | #137 | [open] |
| builtin `source FILE` | runs a xonsh file; `source-bash`, `source-zsh` | runs files in the language of their extension, else of their `#!` line, the same for all or nothing runs: xoxo, or `source-xonsh -e` (xonsh's `source`), `source-bash`, `source-zsh`, `source-sh`; no arguments for the files. `.sh` with no `#!` is bash, any other file xoxo. `source-xoxo` runs xoxo files, `source-xonsh` is xonsh's `source`, untouched | intent | #56 #100 #118 | [PO] |
| other builtins (`pushd`, `exit`, …) | xonsh's | the same, run by xonsh; settings they read (`$AUTO_PUSHD`, `$CDPATH`, …) apply | runtime |  |  |
| builtin `cd -` | goes back, prints nothing; before any `cd`, stays in place with status 0 | goes back and prints the directory, as bash; before any `cd` it fails with `cd: OLDPWD not set` and status 1 (xonsh stays in place); `cd` otherwise xonsh's | bash | #75 | [agent] |
| builtins `jobs`, `fg`, `bg` | xonsh's: `jobs` prints job dicts, `fg`/`bg` take a number or `+`/`-` | bash's words: `[1]+  Stopped                 sleep 30`, `fg` prints the command, `bg` prints `[1]+ cmd &`; `%N`, `%+`, `%%`, `%-` accepted; `fg` gives the job's status (130 after ^C, 148 if stopped again); `fg: %9: no such job`, `fg: no current job` with status 1 | bash | #74 | [agent] |
| events | the shell fires many events (`on_precommand`, `on_postcommand`, `on_ptk_create`, `on_pre_prompt`, `on_chdir`, …) and an rc snippet registers handlers for any | the REPL fires `on_precommand`, `on_postcommand` and `on_ptk_create` as xonsh does; xonsh's runtime still fires its own (`on_chdir`, `on_envvar_new`, `on_envvar_change`, `on_pre_spec_run`, `on_post_spec_run`); the shell's other events (`on_pre_prompt`, `on_post_prompt`, `on_transform_command`, `on_command_not_found`, `on_post_init`, `on_exit`, …) are never fired: a handler for one registers and never runs<br>These three are what atuin's own xonsh script needs (`atuin init xonsh`, run from the rc file with `XSH.builtins.execx`). | simplicity | #120 | [PO-via-agent] |
| xoxo builtin `shopt` | no `shopt`: options are `$` variables (`$XONSH_…`) | bash's `shopt` over the boolean fields of `config`: `shopt`, `-s`, `-u`, `-q`, `-p`; `shopt -u failglob` is `config.failglob = False`; no `set -o`<br>A shortcut, so that switching an option at the prompt needs no `from xoxo.config import config`. | bash | #117 | [PO-via-agent] |
| xoxo builtin `command` | no `command` | `command NAME ARGS…` runs NAME with no alias in the way (a builtin as itself, else the file in `$PATH`); `command -v NAME…` and `-V` say how a name runs, in bash's words; `-p` is an error<br>xoxo already replaces `jobs`, `fg`, `bg`, `source` and wraps `cd` the same way. An alias text cannot hold `command NAME …` (it can once string aliases are xoxo U [later]). | bash | #114 | [PO-via-agent] |
| builtin `completer` | adds, removes and lists xonsh completers | not available: `xoxo: completer: command not found`, `hint: this xonsh builtin is not available in xoxo`, status 127<br>xoxo's completion uses none of xonsh's completers, so `completer add` changed nothing. | simplicity |  | [PO] |
| builtin `source-cmd` | runs a `cmd.exe` batch file | not available: `xoxo: source-cmd: command not found`, `hint: this xonsh builtin is not available in xoxo`, status 127<br>The Windows part of xonsh; never tested here. | simplicity |  | [PO] |
| builtin `timeit` | times a string of xonsh syntax | not available: `xoxo: timeit: command not found`, `hint: this xonsh builtin is not available in xoxo`, status 127<br>The string is xonsh syntax, not xoxo's. `time CMD` is the file `/usr/bin/time`. | intent |  | [PO] |
| builtin `xonfig` | `wizard`, `web`, `styles`, `colors`, `info`: configures and describes xonsh | not available: `xoxo: xonfig: command not found`, `hint: this xonsh builtin is not available in xoxo`, status 127<br>It writes xonsh's rc, which xoxo does not read, and `xonfig info` described xonsh (`shell type: best`, `history backend: json`): misleading here. | simplicity |  | [PO] |
| builtin `xreset` | empties the session's namespace (`XSH.ctx.clear()`) | not available: `xoxo: xreset: command not found`, `hint: this xonsh builtin is not available in xoxo`, status 127<br>That namespace holds xoxo's own handle, `__xoxo__`: after `xreset` every command line failed with `NameError: name '__xoxo__' is not defined`. `__xonsh__.ctx.clear()` still does the same and cannot be told apart from a legitimate use: unsupported, not removed. | robustness |  | [PO] |
| builtin `xxonsh` | starts xonsh, built from `sys.argv[0]` | not available: `xoxo: xxonsh: command not found`, `hint: this xonsh builtin is not available in xoxo`, status 127<br>In xoxo it started xoxo (`xxonsh --version` printed `xoxo 0.1.0`): a name that lied. | robustness |  | [PO] |
| builtins `execx`, `evalx`, `compilex` | Python names in `builtins`: run a string as xonsh syntax | removed from `builtins`: a `NameError`. **Probational**: restore them if something breaks for lack of them (a xontrib, a macro)<br>They run xonsh syntax, not xoxo's, and nothing in `src/xoxo` uses them. xonsh's own code reaches them through `XSH.builtins`, a separate object, so `source-xonsh` keeps working. | intent, simplicity |  | [PO] |
| settings of xonsh's shell (`$AUTO_CD`, `$XONSH_SHOW_TRACEBACK`, `$PROMPT`, `$XONSH_HISTORY_*`, `$COMPLETIONS_*`) | yes | no effect: xoxo has its own REPL | simplicity |  |  |
| `$XONSH_SUBPROC_*RAISE_ERROR`, `$XONSH_CAPTURE_ALWAYS` | yes | pinned by xoxo, do not change them | runtime |  |  |
| `xonsh -c` | yes | `xoxo -c` | runtime |  |  |
| Python-heavy file | – | `@@` as the first line makes top-level statements P | intent | #15 | [agent] |

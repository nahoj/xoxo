# xoxo for bash and zsh users

What changes for someone who knows bash or zsh, grouped by why. Every line was checked with `xoxo -c` on 2026-11-20, and against zsh 5.9 (`zsh -f -c`, `zsh -f -i -c` for prompt behaviours) on 2026-12-03; the rules are in [the language reference](language_reference.md). Most errors below come with a hint giving the xoxo form.

`(same as OSH)` marks a rule that OSH, the bash-compatible shell of the Oils project, takes too against bash (its `known-differences` list); `(same as OSH `strict_x`)`, one that OSH has as a strict option, named. It is evidence that bash's behaviour was not worth keeping, not a promise to follow OSH.

## The same as bash and zsh

Pipes `|` `|&`; `&&` `||` `!` `;` `&`; the redirections `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; `'…'` literal and `"…"` expanding `$NAME`, `$(…)`, `$?`; `\` escapes; `~`; globs `* ? [ ] **`; `NAME=value cmd`; `( … )` subshells; `{ …; }` groups; `$(…)`; `${ cmd; }` (bash 5.3; not zsh 5.9); `${NAME}`, `${NAME:-default}`; `[ … ]` and `test`; `cmd &`, ^Z; a leading space keeps a line out of history (bash's `HISTCONTROL=ignorespace`, zsh's `setopt hist_ignore_space`).

| bash and zsh                             | xoxo                                                                                             |
|------------------------------------------|--------------------------------------------------------------------------------------------------|
| `cd -` prints the directory              | same                                                                                             |
| bash: `jobs`, `fg`, `bg` and their lines | same words and `%N`, `%+`, `%-`                                                                  |
| zsh: `jobs` says `[1]  + running …`      | bash's lines; same `%N`, `%+`, `%-`                                                              |
| command not found: status 127, one line  | same                                                                                             |
| `command NAME`, `command -v`, `-V`       | same words; `-p` is an error                                                                     |
| bash: `help cd`                          | same for builtins; also aliases, functions and programs (`man`)                                  |
| bash: `shopt -s/-u/-q/-p NAME`, `shopt`  | same, over `config`'s booleans; `set -o/+o NAME`, `set -x`                                       |
| zsh: `setopt NAME`, `unsetopt NAME`      | `shopt -s NAME`, `shopt -u NAME`; `set -o/+o NAME`, `set -x`                                     |
| `source script.sh`                       | bash runs it (even a zsh script), its environment and functions come back                        |
| bash: `{ a; b }`, `{ a; b}`              | the `;` before `}` is optional: the matching `}` closes                                          |
| zsh: `{ a; b }`                          | same as xoxo; `{ a; b}` too                                                                      |
| `[[ -f a && $x == y* ]]`                 | same: bash runs it on xoxo's values ([reference](language_reference.md#conditional-expressions)) |
| bash: `${ pwd; }/x`                      | same                                                                                             |
| bash, zsh: `diff <(sort a) <(sort b)`    | same, as a temp file: `L` ends first, `<(tail -f f)` waits until ^C                              |
| zsh: `${ pwd; }/x`                       | zsh 5.9 says "bad substitution"; xoxo runs it as bash does                                       |

zsh's glob qualifiers, a `(…)` at the end of a word, work with these letters: `N D . / @ * F ^ - n`.

- `ls *(.)`, `f(N)`
  - bash: `*(…)` is an extended glob (`extglob`), which xoxo does not have
  - xoxo: as zsh; the word is a glob even without a glob character; any other qualifier is an error (no `o`/`O`, `[a,b]`, `e:…:`, `+func`)
  - `n` is `natsort`'s order: it differs from zsh's on leading zeros (`a1b` before `a01c`)

## Control flow, variables, arithmetic, strings

xoxo is Python with commands in it: these are written as in Python. A statement that starts like Python (a keyword, `NAME = …`, a call) is Python.

- `if cmd; then …; fi`, `for … do … done`, `while`, `case`
  - xoxo: `if $ cmd: …`, `for i in xs: $ echo @(i)`, `while`, `match`

- `f() { …; }`
  - xoxo: `def f(): $ …`

- `x=3` (a shell variable)
  - xoxo: `x = 3`

- `export X=1`, `unset X`, `local`, `declare`
  - xoxo: `$X = "1"`, `del $X`; Python variables are local to functions already

- `cmd=ls; $cmd`
  - xoxo: `cmd = "ls"`, then `@(cmd)` on its own line (after `;` the line stays Python)

- `a=(1 2)`, `"${a[@]}"`
  - xoxo: `a = [1, 2]`, `@(a)` (one argument per element)

- `$((n + 1))`
  - xoxo: `@(n + 1)`

- `((i++))`, `(( n > 3 ))`
  - xoxo: `i += 1`, `if n > 3:`; `((…))` at the start of a command is an error with the hint `@(…)`

- `${x#pre}`, `${x%.c}`, `${#x}`, `${x/a/b}`
  - xoxo: `@(x.removeprefix("pre"))`, `@(x.removesuffix(".c"))`, `@(len(x))`, `@(x.replace("a", "b"))`

- `$1`, `$@`, `$#`, `$0`
  - xoxo: `sys.argv[1]`, `@(sys.argv[1:])`, `len(sys.argv) - 1`, `sys.argv[0]`

- `$$`, `$RANDOM`
  - xoxo: `os.getpid()`, `random.randint(…)`

- `read x <<< hi`; `cmd | read x`
  - zsh: `cmd | read x` sets `x` too (the last stage runs in the shell)
  - xoxo: `x = $(cmd)`

- `alias ll='ls -l'`
  - xoxo: the same (`alias` and `unalias` are builtins), or `aliases["ll"] = "ls -l"`; the text is xoxo ([language reference](language_reference.md#aliases))

- `print(x)` as a command name
  - xoxo: a `(` in the first word makes the line Python

- `type ls`, `import`: commands named like a Python keyword
  - xoxo (same as OSH, where a keyword shadows a command and `command func` runs it): `$ type ls`: the keyword would start Python

- `$?` is the status
  - xoxo: a status string in a command word; a `Result` in Python: `if $?:` means success, `$? == 0` is a `TypeError`

## Fail loudly instead of guessing

bash quietly does something when a line is probably wrong; xoxo stops with an error.

- `echo $NOPE` is empty
  - xoxo: an error; `${NOPE:-}` for an optional value

- `echo *.nomatch` passes the pattern
  - zsh: "no matches found", status 1, as xoxo
  - xoxo: an error (`config.failglob = False` for bash's behaviour); in a word with braces, `*.{py,md}` drops the `*.md` that matches nothing and fails only when no glob matches

- `***` is `**`
  - zsh, xoxo: `***` also descends into symbolic links to directories, which `**` does not

- `echo ~nosuchuser` passes `~nosuchuser` as typed
  - zsh: "no such user or named directory", as xoxo
  - xoxo (same as OSH `strict_tilde`): an error; quote or escape the `~` to keep it. After an `=`, and for `~-`, `~+`, `~N`, the text stays as typed

- `=cmd` (zsh)
  - zsh, xoxo: the path of the program `cmd` on `$PATH`, aliases and builtins skipped; no program is an error. Only a whole word: `=`, `==` and `[ a == b ]` are text

- `$VAR` and `$(…)` are split on spaces and globbed
  - zsh: `$VAR` is neither split nor globbed (as xoxo); `$(…)` is split
  - xoxo: never, one value is one argument
  - split on purpose: `@($(cmd).split())`, `@(shlex.split($EDITOR))`

- `$` before a non-name is literal (`$1`, `$$`, `$'…'`)
  - xoxo: an error: write `\$` or quote it

- `$((a && b))` is arithmetic or a group in `$(`, whichever the text parses as
  - zsh: `$((` is arithmetic only (as OSH)
  - xoxo (same as OSH, where `$((` is only ever arithmetic): an error with the hint `@(1 + 2)`. A group right inside `$(` is written with a blank: `$( (cd d) )`

- `((cd d && ls))` is arithmetic whenever the text ends in `))`; `((a || b) && c)` is nested groups
  - zsh: `((…))` is arithmetic only: `((cd d && ls))` is a "bad math expression"
  - xoxo (bash's rule, as an error instead of arithmetic): `((…))` is an error with the hint `@(1 + 2)`. A group in a group is written with a blank, `( (cd d) )`, or does not end in `))`

- `x=3` alone sets a shell variable
  - xoxo: an error, so a Python assignment without spaces does not silently do the wrong thing

- `{a,b}`, `{1..5}`
  - xoxo: same (the `bracex` library), but a brace command name and more than 1000 words are errors
  - `$x{a,b}` reads `$x`, then the braces (`1a 1b` with `x=1`); bash expands the braces first and reads `$xa` and `$xb`; zsh reads `$x` first, as xoxo

- a glob as the command name
  - xoxo: an error

- an unmatched bracket in a word is literal (`echo }`, `tr { [`, `echo a]`)
  - zsh: `echo }` is a parse error too; `tr { [` and `echo a]` are literal
  - xoxo: unquoted `( ) [ ] { }` must match within their command, as in Xonsh: an error; write `\}`, `'['`. A newline inside an open bracket continues the line. A glob class's content is not counted (`*.[(]`, `[]a]`), nor a `${X:-…}` default

- a script goes on after a failure (without `set -e`)
  - xoxo: a script stops at a failed statement, by `set -e`'s rule; `set -e` and `set -u` are accepted and do nothing, `set +e` and `set +u` are errors. A dropped `![…]`, `$[…]` or `j.wait()` stops it too

- `x=$(false)` gives an empty string
  - xoxo: `$(…)` raises `CommandError`; `![cmd]` raises only where its `Result` is dropped (`r = ![cmd]` does not)

- `[[ $a -eq $b ]]` evaluates the operands as arithmetic (`[[ 1+1 -eq 2 ]]`, `a[$(cmd)]` runs a command)
  - zsh: the same
  - xoxo: an operand of `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge` that is not an integer is an error, before bash

- `[[ -o noclobber ]]` tests a bash option
  - zsh: `-o` tests a zsh option
  - xoxo: an error; `shopt -q NAME` for an xoxo option

- `[[ $s =~ re ]]` sets `BASH_REMATCH`
  - zsh: sets `$MATCH` and `$match` (`BASH_REMATCH` with `setopt bash_rematch`)
  - xoxo: runs in its own bash: it is not kept; `re.match` in Python for the groups

- `if found && size > limit`
  - xoxo: in Python text, `&&` and `||` are errors with the hint `and`/`or`

- a script file that is not UTF-8 is read as bytes
  - xoxo: one error line with the line and the byte (`xoxo: f.xo: line 3: not valid UTF-8 (byte 0xff)`), status 2; no traceback

## One way to do it

Forms that are left out because another one already covers them.

| bash and zsh                         | xoxo                                                                    |
|--------------------------------------|-------------------------------------------------------------------------|
| `` `cmd` ``                          | `$(cmd)`; backquotes are reserved                                       |
| `cat <<EOF … EOF`                    | `cat <<< """…"""` (triple quotes span lines), or `cmd <\| value`        |
| `$'a\tb'` (C escapes)                | `@("a\tb")`; `"…"` keeps bash's rule (`"\d"` stays two characters)      |
| bash: `*.@(py\|md)` (extended globs) | none: `*.{py,md}`, a glob per pattern, or `Path.glob`; an error says so |
| zsh: `*.(py\|md)` (no option needed) | none yet ("not implemented yet"): the same ways                         |
| zsh: `=(cmd)` (a temp file)          | `<(cmd)`: it is a temp file already; `=(cmd)` is an error that says so  |
| `history`                            | none: atuin, or the file `~/.local/state/xoxo/history`                  |
| `!!`, `!$` (history expansion)       | none: `!!` is a literal word; Up and atuin recall lines                 |

## Not built yet

| bash and zsh                                | status                                                |
|---------------------------------------------|-------------------------------------------------------|
| `>(cmd)`                                    | reserved, "not implemented yet"                       |
| `( a; b ) \| c` (a group in a pipeline)     | an error in the first version                         |
| bash: `nullglob`                            | planned, as a `shopt` name; `(N)` till then           |
| zsh: `setopt null_glob`                     | planned, as a `shopt` name; `(N)` till then           |
| xoxo as a login shell                       | not recommended; set the terminal's command to `xoxo` |

## Neither bash nor zsh

Things bash has no form for: value pipes (`ls |> .splitlines() |> len`, `@ rows |> json.dumps |$ jq .`), `![…]` and `!(…)` returning a `Result` or a `Job` with capture flags, Python values in words (`@(expr)`), `$PATH` as a list in Python. See [language.md](language_tour.md).

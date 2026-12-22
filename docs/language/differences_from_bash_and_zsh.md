# xoxo for bash and zsh users

What changes for someone who knows bash or zsh, grouped by why. Every line was checked with `xoxo -c` on 2026-11-20, and against zsh 5.9 (`zsh -f -c`, `zsh -f -i -c` for prompt behaviours) on 2026-12-03 (the lines on variables: 2026-12-22); the rules are in [the language reference](reference.md). Most errors below come with a hint giving the xoxo form.

"(same as OSH)" marks a rule that OSH, the bash-compatible shell of the Oils project, takes too against bash (its `known-differences` list); "(same as OSH `strict_x`)", one that OSH has as a strict option, named. It is evidence that bash's behaviour was not worth keeping, not a promise to follow OSH.

## The ~~elephant~~ Python in the room

Obviously, the main difference between xoxo and other shells is that xoxo contains all of Python. xoxo fundamentally *is* Python, except for the fact that you can write commands in it and combine both syntaxes.

However, xoxo only implements a subset of traditional Bourne/POSIX-shell syntax (and some non-POSIX constructs from bash and zsh).



## Mostly-similar features

| bash and zsh                            | xoxo                                                                                          |
|-----------------------------------------|-----------------------------------------------------------------------------------------------|
| `jobs`, `fg`, `bg`                      | same words with bash output: `%N`, `%+`, `%-`                                                 |
| `command NAME`, `command -v`, `-V`      | same words; `-p` is an error                                                                  |
| bash: `help cd`                         | xoxo's also covers aliases, functions and programs (`man`)                                    |
| bash: `shopt -s/-u/-q/-p NAME`, `shopt` | same, over `config`'s booleans; `set -o/+o NAME`, `set -x`                                    |
| zsh: `setopt NAME`, `unsetopt NAME`     | `shopt -s NAME`, `shopt -u NAME`; `set -o/+o NAME`, `set -x`                                  |
| bash: `$CDPATH`; zsh: `cdpath`          | a list, `$CDPATH = [p"~/src"]`; the current directory is tried first, as zsh does, bash does not |
| `source script.sh`                      | run with the `#!` shell or `sh` by default, its environment and functions come back           |
| `{ a; b }`, `{ a; b}` (bash only)       | both                                                                                          |
| `[[ -f a && $x == y* ]]`                | compatibility construct, see the ([reference](reference.md#conditional-expressions)) |
| bash, zsh: `diff <(sort a) <(sort b)`   | same, as a temp file: `L` ends first, `<(tail -f f)` waits until ^C                           |
| zsh: `${ pwd; }/x`                      | zsh 5.9 says "bad substitution"; xoxo runs it as bash does                                    |

zsh's glob qualifiers, a `(…)` at the end of a word, work with these letters: `N D . / @ * F ^ - n`.

- `ls *(.)`, `f(N)`
  - bash: `*(…)` is an extended glob (`extglob`), which xoxo does not have
  - xoxo: as zsh; the word is a glob even without a glob character; any other qualifier is an error (no `o`/`O`, `[a,b]`, `e:…:`, `+func`)
  - `n` is `natsort`'s order: it differs from zsh's on leading zeros (`a1b` before `a01c`)

## Control flow, variables, arithmetic, strings

xoxo is Python with commands in it: the following are written as in Python. A statement that starts like Python (a keyword, `NAME = …`, a call) is Python.

- `if cmd; then …; fi`, `for … do … done`, `while`, `case`
  - xoxo: `if $ cmd: …`, `for i in xs: $ echo @(i)`, `while`, `match`

- `f() { …; }`
  - xoxo: `def f(): $ …`

- `x=3` (a variable that is not exported)
  - xoxo: `x=3`, the string, or `x = 3`, an `int`. In a function either is a local, which commands do not receive, and the global stays (bash assigns the global unless the name is `local`)

- `export X=1`, `local`, `declare`
  - xoxo: `export X=1` and `export X` as in bash, or `$X = "1"`. No `local` without `-x`, since an assignment in a function makes a local already; `local -x X=1` is an exported local. No `declare`, `typeset`, `readonly` or `export -n`

- `unset X`
  - bash: of a caller's local, the variable under it shows
  - zsh: it stays unset until that caller returns
  - xoxo: `del $X`, as bash

- in a function, `local X=2` or `X=2` where `X` is exported
  - bash: commands receive `2`
  - zsh: with `local`, commands receive no `X`
  - xoxo: `X=2` is a plain local, which commands do not see: they still receive the outer value. `local -x X=2` or `$X = "2"` for them to receive `2`. For `PATH`, `HOME`, `LANG`, etc. a warning says so

- `( for f in a b; do echo $f; done )`
  - xoxo: `( for f in ["a", "b"]: $ echo $f )`: after a header's colon the line is Python, in a subshell too, and a command there needs `$ `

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
  - xoxo: the same (`alias` and `unalias` are builtins), or `aliases["ll"] = "ls -l"`; the text is xoxo ([language reference](reference.md#aliases))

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

- in a function, `$y` before `local y=…` reads the outer `y`
  - xoxo: `UnboundLocalError`, as in Python

- `x=1; (x=$x+1)` reads the outer `x`
  - xoxo: `UnboundLocalError`: a name that a subshell assigns is its own from its start. `$x = …` changes the inherited one; `PATH`, `HOME`, `LANG`, etc. work as in bash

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

- `((cd d && ls))`, `$((a && b))`: arithmetic, or (bash) a subshell in `$( )` `( )`,
  - xoxo: an error with the hint `@(1 + 2)`.
    - A subshell right inside `$(` is written with a blank: `$( (cd d) )`
    - A subshell in a subshell is either written with a blank: `( (cd d) )`, or does not end in `))`: `((a || b) && c)`

- `x==3` assigns `=3`
  - xoxo: an error

- `{a,b}`, `{1..5}`
  - xoxo: very similar to bash (the [bracex](https://facelessuser.github.io/bracex/) library), but a brace command name and more than 1000 words are errors

- `$x{a,b}`: bash expands the braces first and reads `$xa` and `$xb`
  - xoxo, like zsh: reads `$x`, then the braces (`1a 1b` with `x=1`)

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

| bash and zsh            | status                                                |
|-------------------------|-------------------------------------------------------|
| `>(cmd)`                | reserved, "not implemented yet"                       |
| `nullglob` option        | planned; `(N)` till then           |
| xoxo as a login shell   | not recommended; set the terminal's command to `xoxo` |

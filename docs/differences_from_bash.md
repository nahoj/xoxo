# xoxo for bash users

What changes for someone who knows bash, grouped by why. Every line was checked with `xoxo -c` on 2026-11-20; the rules are in [SPEC.md](../project/SPEC.md). Most errors below come with a hint giving the xoxo form.

A tag says who decided (see the [index](README.md#tags)); no tag means the rule is the spec's and settled. `(same as OSH)` marks a rule that OSH, the bash-compatible shell of the Oils project, takes too against bash (its `known-differences` list); `(same as OSH `strict_x`)`, one that OSH has as a strict option, named. It is evidence that bash's behaviour was not worth keeping, not a promise to follow OSH.

## The same as bash

Pipes `|` `|&`; `&&` `||` `!` `;` `&`; the redirections `< > >> 2> 2>> &> &>> 2>&1 1>&2 >&2 <<<`; `'…'` literal and `"…"` expanding `$NAME`, `$(…)`, `$?`; `\` escapes; `~`; globs `* ? [ ] **`; `NAME=value cmd`; `( … )` subshells; `{ …; }` groups; `$(…)`; `${ cmd; }` (bash 5.3); `${NAME}`, `${NAME:-default}`; `[ … ]` and `test`; `cmd &`, ^Z; a leading space keeps a line out of history (`HISTCONTROL=ignorespace`).

| bash                                    | xoxo                                                  | tag            |
|-----------------------------------------|-------------------------------------------------------|----------------|
| `cd -` prints the directory             | same                                                  | [PO]           |
| `jobs`, `fg`, `bg` and their lines      | same words and `%N`, `%+`, `%-`                       | [agent]        |
| command not found: status 127, one line | same                                                  | [PO]           |
| `command NAME`, `command -v`, `-V`      | same words; `-p` is an error                          | [PO-via-agent] |
| `shopt -s/-u/-q/-p NAME`, `shopt`       | same, over `config`'s booleans                        | [PO]           |
| `source script.sh`                      | bash runs it, its environment and functions come back | [PO]           |
| `{ a; b }`, `{ a; b}`                   | the `;` before `}` is optional: the matching `}` closes | [PO]         |
| `${ pwd; }/x`                           | same                                                  | [PO]           |

## Python owns it

xoxo is Python with commands in it, so whatever Python already does is written the Python way: control flow, variables, arithmetic, strings. A statement that starts like Python (a keyword, `NAME = …`, a call) is Python.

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

- `${x#pre}`, `${x%.c}`, `${#x}`, `${x/a/b}`
  - xoxo: `@(x.removeprefix("pre"))`, `@(x.removesuffix(".c"))`, `@(len(x))`, `@(x.replace("a", "b"))`

- `$1`, `$@`, `$#`, `$0`
  - xoxo: `sys.argv[1]`, `@(sys.argv[1:])`, `len(sys.argv) - 1`, `sys.argv[0]`

- `$$`, `$RANDOM`
  - xoxo: `os.getpid()`, `random.randint(…)`

- `read x <<< hi`; `cmd | read x`
  - xoxo: `x = $(cmd)`

- `[[ -f a && $x == y ]]`
  - xoxo: `[ -f a ]` or `test -f a`; comparisons in Python: `if x == "y":`

- `alias ll='ls -l'`
  - xoxo (provisional): `aliases["ll"] = "ls -l"` (xonsh's mapping); a string alias is read as xonsh, will be read as xoxo later

- `print(x)` as a command name
  - xoxo [PO]: a `(` in the first word makes the line Python

- `type ls`, `import`: commands named like a Python keyword
  - xoxo [agent] (same as OSH, where a keyword shadows a command and `command func` runs it): `$ type ls`: the keyword would start Python

- `$?` is the status
  - xoxo [PO]: a status string in a command word; a `Result` in Python: `if $?:` means success, `$? == 0` is a `TypeError`

## Fail loudly instead of guessing

bash quietly does something when a line is probably wrong; xoxo stops with an error.

- `echo $NOPE` is empty
  - xoxo: an error; `${NOPE:-}` for an optional value

- `echo *.nomatch` passes the pattern
  - xoxo [PO]: an error (`config.failglob = False` for bash's behaviour); in a word with braces, `*.{py,md}` drops the `*.md` that matches nothing and fails only when no glob matches

- `**` does not follow symbolic links to directories (bash ≥ 4.3)
  - xoxo [agent]: it does, as Python's `glob` did; `config.globfollow = False` (or `shopt -u globfollow`) for bash's behaviour

- `echo ~nosuchuser` passes `~nosuchuser` as typed
  - xoxo [PO-via-agent] (same as OSH `strict_tilde`): an error; quote or escape the `~` to keep it. After an `=`, and for `~-`, `~+`, `~N`, the text stays as typed

- `$VAR` and `$(…)` are split on spaces and globbed
  - xoxo: never, one value is one argument
  - split on purpose: `@($(cmd).split())`, `@(shlex.split($EDITOR))`

- `$` before a non-name is literal (`$1`, `$$`, `$'…'`)
  - xoxo: an error: write `\$` or quote it

- `$((a && b))` is arithmetic or a group in `$(`, whichever the text parses as
  - xoxo [PO-via-agent] (same as OSH, where `$((` is only ever arithmetic): an error with the hint `@(1 + 2)`. A group right inside `$(` is written with a blank: `$( (cd d) )`

- `x=3` alone sets a shell variable
  - xoxo: an error, so a Python assignment without spaces does not silently do the wrong thing

- `{a,b}`, `{1..5}`
  - xoxo: same (the `bracex` library), but a brace command name and more than 1000 words are errors
  - `$x{a,b}` reads `$x`, then the braces (`1a 1b` with `x=1`); bash expands the braces first and reads `$xa` and `$xb`

- a glob as the command name
  - xoxo: an error

- an unmatched bracket in a word is literal (`echo }`, `tr { [`, `echo a]`)
  - xoxo [PO]: unquoted `( ) [ ] { }` must match within their command, as in xonsh: an error; write `\}`, `'['`. A newline inside an open bracket continues the line. A glob class's content is not counted (`*.[(]`, `[]a]`), nor a `${X:-…}` default

- `[^a]`, `[[:alpha:]]` in a glob
  - xoxo: not known yet (Python's `fnmatch`): `[!a]`, and spell the class out

- a script goes on after a failure (without `set -e`)
  - xoxo [agent]: a script stops at a failed statement, by `set -e`'s rule; `set` does not exist

- `x=$(false)` gives an empty string
  - xoxo [agent]: `$(…)` raises `CommandError`; `![cmd]` never raises

- `if found && size > limit`
  - xoxo [agent]: in Python text, `&&` and `||` are errors with the hint `and`/`or`

- a script file that is not UTF-8 is read as bytes
  - xoxo [PO-via-agent]: one error line with the line and the byte (`xoxo: f.xo: line 3: not valid UTF-8 (byte 0xff)`), status 2; no traceback

## One way to do it

Forms that are left out because another one already covers them.

| bash                           | xoxo                                                                    | tag            |
|--------------------------------|-------------------------------------------------------------------------|----------------|
| `` `cmd` ``                    | `$(cmd)`; backquotes are reserved                                       |                |
| `cat <<EOF … EOF`              | `cat <<< """…"""` (triple quotes span lines), or `cmd <\| value`        |                |
| `$'a\tb'` (C escapes)          | `@("a\tb")`; `"…"` keeps bash's rule (`"\d"` stays two characters)      |                |
| `*.@(py\|md)` (extended globs) | none: `*.{py,md}`, a glob per pattern, or `Path.glob`; an error says so | [PO-via-agent] |
| `history`                      | none: atuin, or the file `~/.local/state/xoxo/history`                  | [agent]        |
| `!!`, `!$` (history expansion) | none: `!!` is a literal word; Up and atuin recall lines                 | [agent]        |

## Not built yet

| bash                                    | status                                                  | tag |
|-----------------------------------------|---------------------------------------------------------|-----|
| `<(cmd)`, `>(cmd)`                      | reserved, "not implemented yet"                         |     |
| `( a; b ) \| c` (a group in a pipeline) | an error in the first version                           |     |
| `nullglob`, `pipefail`                  | planned, as `shopt` names (no `set -o`)                 | PO  |
| xoxo as a login shell                   | not recommended; set the terminal's command to `xoxo`   | PO  |

## Not bash at all

Things bash has no form for: value pipes (`ls |> .splitlines() |> len`, `@ rows |> json.dumps |$ jq .`), `![…]` and `!(…)` returning a `Result` or a `Job` with capture flags, Python values in words (`@(expr)`), `$PATH` as a list in Python. See [language.md](language.md).

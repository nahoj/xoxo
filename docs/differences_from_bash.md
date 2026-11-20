# xoxo for bash users

What changes for someone who knows bash, grouped by why. Every line was checked with
`xoxo -c` on 2026-11-20; the rules are in [SPEC.md](../SPEC.md). Most errors below
come with a hint giving the xoxo form.

The last column says who decided (see the [index](README.md#tags)); no tag means the
rule is the spec's and settled.

## The same as bash

Pipes `|` `|&`; `&&` `||` `!` `;` `&`; the redirections `< > >> 2> 2>> &> &>> 2>&1
1>&2 >&2 <<<`; `'…'` literal and `"…"` expanding `$NAME`, `$(…)`, `$?`; `\` escapes;
`~`; globs `* ? [ ] **`; `NAME=value cmd`; `( … )` subshells; `$(…)`; `${NAME}`,
`${NAME:-default}`; `[ … ]` and `test`; `cmd &`, ^Z; a leading space keeps a line out
of history (`HISTCONTROL=ignorespace`).

| bash | xoxo | tag |
|---|---|---|
| `cd -` prints the directory | same (decision 75) | [agent] |
| `jobs`, `fg`, `bg` and their lines | same words and `%N`, `%+`, `%-` (decision 74) | [agent] |
| command not found: status 127, one line | same (decisions 70, 73) | [agent] |

## Python owns it

xoxo is Python with commands in it, so whatever Python already does is written the
Python way: control flow, variables, arithmetic, strings. A statement that starts like
Python (a keyword, `NAME = …`, a call) is Python.

| bash | xoxo | tag |
|---|---|---|
| `if cmd; then …; fi`, `for … do … done`, `while`, `case` | `if $ cmd: …`, `for i in xs: $ echo @(i)`, `while`, `match` | |
| `f() { …; }` | `def f(): $ …` | |
| `x=3` (a shell variable) | `x = 3` | |
| `export X=1`, `unset X`, `local`, `declare` | `$X = "1"`, `del $X`; Python variables are local to functions already | |
| `cmd=ls; $cmd` | `cmd = "ls"`, then `@(cmd)` on its own line (after `;` the line stays Python) | |
| `a=(1 2)`, `"${a[@]}"` | `a = [1, 2]`, `@(a)` (one argument per element) | |
| `$((n + 1))` | `@(n + 1)` | |
| `${x#pre}`, `${x%.c}`, `${#x}`, `${x/a/b}` | `@(x.removeprefix("pre"))`, `@(x.removesuffix(".c"))`, `@(len(x))`, `@(x.replace("a", "b"))` | |
| `$1`, `$@`, `$#`, `$0` | `sys.argv[1]`, `@(sys.argv[1:])`, `len(sys.argv) - 1`, `sys.argv[0]` | |
| `$$`, `$RANDOM` | `os.getpid()`, `random.randint(…)` | |
| `read x <<< hi`; `cmd \| read x` | `x = $(cmd)` | |
| `[[ -f a && $x == y ]]` | `[ -f a ]` or `test -f a`; comparisons in Python: `if x == "y":` | |
| `alias ll='ls -l'` | `aliases["ll"] = "ls -l"` (xonsh's mapping); a string alias is read as xonsh, not xoxo | [open] |
| `print(x)` as a command name | a `(` in the first word makes the line Python (decision 41) | [author] |
| `type ls`, `import`: commands named like a Python keyword | `$ type ls`: the keyword would start Python (decision 20) | [agent] |
| `$?` is the status | a status string in a command word; a `Result` in Python: `if $?:` means success, `$? == 0` is a `TypeError` (decision 55) | [author] |

## Fail loudly instead of guessing

bash quietly does something when a line is probably wrong; xoxo stops with an error.

| bash | xoxo | tag |
|---|---|---|
| `echo $NOPE` is empty | an error; `${NOPE:-}` for an optional value | |
| `echo *.nomatch` passes the pattern | an error (an option for bash's behaviour is planned) | |
| `$VAR` and `$(…)` are split on spaces and globbed | never: one value is one argument. Split on purpose: `@($(cmd).split())`, `@(shlex.split($EDITOR))` | |
| `$` before a non-name is literal (`$1`, `$$`, `$'…'`) | an error: write `\$` or quote it | |
| `x=3` alone sets a shell variable | an error, so a Python assignment without spaces does not silently do the wrong thing | |
| `{a,b}`, `{1..5}` | same (the `bracex` library), but a brace command name, `*.{py,md}` without a match and more than 1000 words are errors | |
| a glob as the command name | an error | |
| a script goes on after a failure (without `set -e`) | a script stops at a failed statement, by `set -e`'s rule; `set` does not exist (decision 18) | [agent] |
| `x=$(false)` gives an empty string | `$(…)` raises `CommandError`; `![cmd]` never raises (decision 18) | [agent] |
| `if found && size > limit` | in Python text, `&&` and `\|\|` are errors with the hint `and`/`or` (decision 7) | [agent] |

## One way to do it

Forms that are left out because another one already covers them.

| bash | xoxo | tag |
|---|---|---|
| `` `cmd` `` | `$(cmd)`; backquotes are reserved | |
| `cat <<EOF … EOF` | `cat <<< """…"""` (triple quotes span lines), or `cmd <\| value` | |
| `$'a\tb'` (C escapes) | `@("a\tb")`; `"…"` keeps bash's rule (`"\d"` stays two characters) | |
| `source script.sh` | `source-bash script.sh` loads its environment; `source` runs xoxo files (decisions 56, 100) | [agent] |
| `history` | none: atuin, or the file `~/.local/state/xoxo/history` (decision 72) | [agent] |
| `!!`, `!$` (history expansion) | none: `!!` is a literal word; Up and atuin recall lines | [agent] |

## Not built yet

| bash | status | tag |
|---|---|---|
| `<(cmd)`, `>(cmd)` | reserved, "not implemented yet" | |
| `{ a; b; }` | reserved | |
| `( a; b ) \| c` (a group in a pipeline) | an error in the first version | |
| `${ cmd; }` (bash 5.3) | post-MVP | |
| `shopt -s nullglob`, `set -o pipefail` | planned as runtime options | |
| xoxo as a login shell | not supported yet; set the terminal's command to `xoxo` | |

## Not bash at all

Things bash has no form for: value pipes (`ls |> .splitlines() |> len`,
`@ rows |> json.dumps |$ jq .`), `![…]` and `!(…)` returning a `Result` or a `Job`
with capture flags, Python values in words (`@(expr)`), `$PATH` as a list in Python.
See [language.md](language.md).

# The language

xoxo reads each statement as Unix (U) or as Python (P), by how it starts, never by what is defined. This page is the tour; the exact rules are in [the reference](reference.md).

Examples are lines typed at the prompt, shown without it.

## Modes

### A statement is Unix or Python by its start

At the top level a line is Unix unless it plainly starts like Python: a keyword (`import`, `for`, `def`, …), an assignment (`x = 1`, `$EDITOR = "vim"`), or a first word with a `(` in it (`print(x)`). Inside a block, the default is Python.

```xoxo
ls -la | grep py          # Unix
x = 5                     # Python: an assignment
print(x * 2)              # Python: a call
for f in files:           # Python
    n = len(f)
```

Reference: [statements](reference.md#statements-and-the-default-mode).

### `$ ` and `@ ` choose explicitly

`$ ` at the start of a statement says Unix, `@ ` says Python, wherever the statement is. They are how a command goes in a block and an expression gets shown.

```xoxo
@ x + 1                   # Python: shows 6
for f in files:
    $ wc -l @(f)          # Unix, in a block
$ echo hi; echo there     # after `;` the mode stays the same
```

Reference: [model](reference.md#model), [statements](reference.md#statements-and-the-default-mode).

### Several statements on a line

`;` separates statements. The next one starts in the mode of the previous one: `@ x = 3; x + 1` is Python throughout, `ls; cd src` is Unix throughout.

```xoxo
echo a; echo b            # Unix throughout
@ x = 3; x + 1            # Python throughout: shows 4
```

## Commands

### Words and quotes

Words follow bash. `'…'` is literal; `"…"` expands `$NAME`, `${NAME}`, `$?`, `$(…)` and `@(…)`; a bare `\` escapes a special character. `~` and globs expand (globs: [their own section](#globs)). An unset `$NAME` is an error: write `${NAME:-default}` for an optional value. Braces expand as in bash (`cp f{,.bak}`, `mkdir -p src/{a,b}`, `{1..5}`, `{a..e}`), before everything else, so `*.{py,md}` is two globs.

```xoxo
echo "Hello $USER" '$USER' ~/src/*.py
rg \bfoo\b src
echo ${NOPE:-default}     # prints default; plain $NOPE is an error: xoxo: $NOPE is not set
echo {1..5} f{,.bak}      # prints 1 2 3 4 5 f f.bak
```

Reference: [words](words.md).

### Brackets match

Unquoted `( ) [ ] { }` come in pairs within their command, as in Xonsh: `echo }`, `echo a]` and `tr { [` are errors, so write `\}` or `'['`. A newline inside an open bracket continues the line. A glob class's content does not count (`*.[(]`, `[]a]`), and neither does a `${X:-…}` default. Matched, a bracket does what its place says: a glob, the command `[ … ]`, a brace expansion, a literal `{}` or `HEAD@{1}`, a subshell, a group.

```xoxo
find . -name '*.orig' -exec rm {} \;
[ -f x ] && echo HEAD@{1} *.[ch]
echo }                    # error: unmatched `}`
```

Reference: [parts of a word](words.md#parts).

### Python values in a word

`@(expr)` puts a Python value into a command. One value is one argument and is never split or globbed; a list is several arguments. At the start of a word or after a closing quote, `@name` is `@(name)` and `@name(args)` is `@(name(args))`.

```xoxo
echo "wip @(n + 1)"
rm @($(fd -e pyc).splitlines())
echo @("x*y")             # prints x*y: the value is not globbed
git add @files            # `@(files)`: a name alone needs no parentheses
cp @src(1) @dir"/out"     # `@(src(1))`, `@(dir)"/out"`
```

Reference: [conversions](reference.md#value-to-arguments).

### Variables

`$x` in a command and `x` in Python are looked up the same way, and a name that Python does not define is read from the environment. `NAME=word` alone assigns a string. A global is the shell's own: commands receive it after `export x` or `$x = …`, except that a global named like a variable that they already receive is that variable.

```xoxo
x = 1
echo $x                       # prints 1
n=3                           # the string "3"; `n = 3` is the int 3
export x                      # commands receive x=1 from now on
export GREETING=hello         # or `$GREETING = "hello"`
EDITOR = "vim"                # EDITOR was inherited: commands get vim
@ print(HOME)                 # the environment's HOME
$PATH.append("/opt/bin")      # or `PATH = "/bin:/usr/bin"`: command lookup uses it at once
```

`NAME=value cmd` sets a variable for that command only.

```xoxo
EDITOR=vim git rebase -i HEAD~3
FOO=bar sh -c 'echo $FOO'     # prints bar
echo ${FOO:-unset}            # prints unset: it was set for that command only
```

In a function an assignment makes a local, which commands do not see. `local -x` exports one: the functions that this call runs and their commands see it until the call returns.

```xoxo
def sorted_c():
    local -x LC_ALL = "C"     # `sort` gets it, and nothing after the call does
    local -x PATH="$PATH:/opt/x/bin"   # in the value, `PATH` is the one outside
    $ sort data.txt
```

Reference: [variables](reference.md#variables).

### Redirections

bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 <<<`. Xonsh's `e>` family is an error that shows the bash spelling. Subshells and groups take redirections too.

```xoxo
make 2> err.log
(cd src && make) > build.log
echo a > o.txt; echo b >> o.txt; cat o.txt    # prints a, then b
cat <<< hi                                      # prints hi
```

Reference: [redirections](reference.md#redirections).

## Globs

### Glob patterns

In an unquoted word, `*`, `?`, `[…]` and `**` expand to the paths that match, sorted. A class reads as bash reads it: `[abc]`, `[a-z]`, `[!a]` or `[^a]` (not `a`), `[]a]` (a `]` first is a member), the POSIX classes `[[:alpha:]]`, `[[:upper:]]`, `[[:alpha:][:digit:]]`; `/` is never in a class. `**` matches any number of directories (`src/**/*.py`), with no option to turn on. A name that starts with `.` matches only a pattern that starts with `.` (see `dotglob` below). Only glob characters typed in the source are active: a quoted or escaped `*` is literal, and the value of a `$NAME`, `$(…)` or `@(…)` is never globbed (`@("x*y")` names the file `x*y`). A glob as the command name is an error.

```xoxo
ls src/**/*.py [[:upper:]]* '*literal*' rm @(name)*.bak
ls [!a]*.py               # the .py files that do not start with a
```

Reference: [parts of a word](words.md#parts), [expansion](words.md#expansion).

### In Python: g-strings

In Python text, `g"…"` is a glob that gives a list: `list[str]`, or `list[Path]` for `gp"…"`. Its content is a word, so `$NAME`, `~`, braces and `@(…)` work as in a command; no match gives `[]` whatever `failglob` says.

```xoxo
for f in gp"src/**/*.py": print(f.stem)
if not g"*.lock": print("no lock file")
print(g"$HOME/*.{py,md}")
```

Reference: [glob strings](reference.md#glob-strings).

### Glob qualifiers

zsh's qualifiers: a `(…)` glued to the end of a glob restricts and orders its matches. `.` regular files, `/` directories, `@` symbolic links, `*` executable files, `F` non-empty directories, `^` negates, `-` looks through links, `D` includes dotfiles, `n` sorts numerically, `N` gives nothing instead of an error when there is no match. The word is a glob even with no glob character (`f(N)`). Any other qualifier is an error; `*.(py|md)` is not implemented yet (use braces, `*.{py,md}(.)`).

```xoxo
ls *(.)                   # files only
rm -r build*(/N)          # directories, and no error if there are none
echo **/*.log(.n)         # numeric order: log2 before log10
echo *(-@)                # broken links
```

Reference: [Expansion](words.md#expansion), step 5.

### A glob with no match

It is an error, as an unset variable is: `echo *.nomatch` stops with `no match for '*.nomatch'`. `config.failglob = False` (or `shopt -u failglob`) passes the pattern as typed, as bash does. In a word with braces, a glob with no match is dropped and the word fails only when none matches: `ls *.{py,md}` with no `.md` file lists the `.py` files.

```xoxo
echo *.nomatch            # error, $? is 1: xoxo: no match for '*.nomatch'
ls *.{py,nomatch}         # lists the .py files
shopt -u failglob
echo *.nomatch            # prints *.nomatch
```

### Glob options

Three `config` fields, also set with `shopt -s NAME` and `shopt -u NAME` (see [config](../config.md)):

- `failglob` (on): a glob with no match is an error.
- `dotglob` (off): globs also match names that start with `.`, never `.` and `..`.
- `nocaseglob` (off): globs ignore case.

    shopt -s dotglob
    echo *                    # also lists .hidden, not . or ..

### No extended globs

bash's `extglob` patterns (`?(…)`, `*(…)`, `+(…)`, `@(…)`, `!(…)`) do not exist, and no option turns them on (a `(…)` at the end of a word is a [glob qualifier list](#glob-qualifiers), `*(.)`, as in zsh): an option cannot change how a line is read, and `@(…)` is Python (decision 139, confirmed 2026-11-23). `ls *.@(py|md)` fails. Write `*.{py,md}`, a glob per pattern, or `Path.glob` in Python.

```xoxosession
$ ls *.@(py|md)
NameError: name 'py' is not defined
```

### Globs in bash, zsh and Xonsh

- A glob with no match
  - bash: passed as typed (`failglob` makes it an error, `nullglob` removes it)
  - zsh: an error, `no matches found` (option `NOMATCH`); `*.{py,md}` fails when there is no `.md` file
  - Xonsh: passed as typed
  - xoxo: an error; with braces, only when no alternative matches; `failglob = False` for bash's default
- `**`
  - bash: only after `shopt -s globstar` (otherwise it is `*`); never follows links (bash ≥ 4.3)
  - zsh: always; `**/` does not follow links, `***/` does
  - Xonsh: always; follows links
  - xoxo: as zsh
- Names that start with `.`
  - bash: `shopt -s dotglob`; zsh: `setopt GLOB_DOTS` or the qualifier `*(D)`; Xonsh: `$DOTGLOB = True`; xoxo: `shopt -s dotglob`
- Case
  - bash: `shopt -s nocaseglob`; zsh: `unsetopt CASE_GLOB`; Xonsh: no option; xoxo: `shopt -s nocaseglob`
- `[^a]` and `[[:alpha:]]`
  - bash, zsh, xoxo: "not `a`", and a POSIX class
  - Xonsh: Python's `fnmatch`: `[^a]` is `^` or `a`, and `[[:alpha:]]` is no class; `[!a]` negates
- A variable's value
  - bash: split and globbed when unquoted
  - zsh, Xonsh, xoxo: never globbed
- More patterns
  - bash: `extglob`; zsh: `EXTENDED_GLOB` (`^x`, `a~b`, `x#`) and qualifiers (`*(.)` files, `*(/)` directories); Xonsh: regex globs `` `a.*` ``, `` g`…` ``, and `` p`…` `` for `Path`s
  - xoxo: none; Python's `glob`, `Path.glob` and `re` in Python code

## Chains

### Pipes, `&&`, `||`, `;`

As in bash: `|` and `|&` pipe, `&&` and `||` chain on the status, `!` negates. In a chain, a Python operand is allowed only as the last one.

```xoxo
test -d build || mkdir build && cd build
make && @ notify()
echo hi | tr a-z A-Z      # prints HI
! false && echo negated   # prints negated
```

Reference: [expressions](reference.md#expressions).

### Value pipes

`|>` feeds a command's output, as text, to a Python function; `|$` feeds a Python value to a command's stdin; `<|` is the same with the command on the left. A leading `.` calls a method, and a lambda names the value: `x => …` is Python's `lambda x: …`, and `=> …` calls its argument `_`.

```xoxo
ls -la |> .splitlines() |> len        # shows the number of lines
import json
@ [1, 2, 3] |> json.dumps |$ cat      # prints [1, 2, 3]
jq '.[] | .name' <| json.dumps(rows)
@ rows |$ jq .name                    # a list of dicts is one line of JSON each
git log --format=%an |> s => sorted(set(s.splitlines()))    # the authors, once each
@ sorted(gp"*.log", key=p => p.stat().st_size)              # smallest first
```

Reference: [the function side](reference.md#the-function-side-of--and-), [arrow lambdas](reference.md#arrow-lambdas).

### Subshells and groups

`( … )` and `$(…)` run in a subshell: the directory, the environment, the umask, the aliases, and what Python assigns or `source` defines there do not outlive it.

```xoxo
(cd src && make)
root = $(cd @(d) && git rev-parse --show-toplevel)
(cd src && pwd); pwd      # prints .../src, then the directory we were in
( EDITOR = "vim"; git commit )   # git gets vim, the shell keeps its own
( x = 2; echo $x )        # prints 2; `x` outside is unchanged
( PATH=$PATH:/opt/x/bin; make )   # a name starts with its outside value
```

`{ … }`, a group, and `${ … }` are the same without the subshell, as in bash: a `cd` inside stays, `exit` leaves the shell. `{` is a word followed by a space; the `}` that matches it closes, so the `;` before it is optional. `${ … }` is a value, like `$(…)`: the word goes on after its `}`.

```xoxo
{ make; make test } > build.log
here = ${ cd src; pwd }
echo "${ git rev-parse --short HEAD }-dirty"
{ cd src; pwd }; pwd      # the `cd` stays: .../src twice
```

In a block, where Python is the default, a line starting with `{` or `(` is Python: write `$ { … }`.

Reference: [subshells](reference.md#subshells).

## Capturing

### Forms

What a command does with its output depends on the form around it.

```xoxo
$(cmd)       # stdout as a string, no trailing newline
![cmd]       # runs it, output on the terminal, gives a Result
$[cmd]       # like ![cmd], on the shell's own stdout and stderr: no capture around it catches the output
!(cmd)       # starts it, captures stdout and stderr, gives a Job: .wait(), .done, .pid
cmd &        # in the background; the shell says when it ends
( a; b ) &   # a subshell or a group too: it runs in a thread of the shell
```

Flags last in the form, after a `|`, choose what is captured: `-o` stdout, `-e` stderr, a capital removes. `![cmd |-oe]` keeps both; `$(cmd |-e)` is both streams as text; `!(cmd)` captures both (`|-OE` leaves the terminal to an interactive program). `$(…)` and `![…]` take several commands, separated by `;` or newlines; `&` and `!(…)` take one pipeline only.

```xoxo
r = ![sh -c 'echo out; echo err >&2; exit 1' |-oe]
@ r                       # shows <returncode=1 err='err'>
j = !(sleep 0.2)
@ j.wait()                # shows <returncode=0>
for line in !(tail -f log).lines(): print(line)   # the output as it comes; `break` ends tail
```

Reference: [running and capturing](reference.md#running-and-capturing).

### The result

A [`Result`](../python_api.g.md#result) has `.returncode`, `.pipestatus`, `.out` and `.err` (an error when that stream was not captured), and `.raw_out` and `.raw_err`, the bytes; `.parse()` is the output as a list or dict, through jc (`![ls -l |-o].parse()`). It is true when the status is 0. `$?` is the last pipeline's `Result` in Python, and its status as text in a command word. A Python statement at the top level (an assignment, `if`, `def`, `print(…)`) that ends normally sets it back to success once it has ended, as a bash assignment does: `false` then `x = 1` leaves `$?` at 0 (and the prompt shows no failure). A script whose last statement is Python exits 0.

```xoxo
if not r: print(r.err)
echo "status: $?"
false
@ $?                      # shows <returncode=1>
@ r.err                   # shows 'err\n'
```

Reference: [truth](reference.md#truth). Its members, and those of a [`Job`](../python_api.g.md#job): [Python API](../python_api.g.md).

### Output as a value

`.json()`, `.lines()`, `.paths()`, `.yaml()`, etc. read captured stdout as a value, and raise when the command failed. On a `Job`, `.lines()`, `.jsonl()` and `.paths()` go line by line as the output comes. `@converter` adds your own.

```xoxo
items = ![curl -s $API |-o].json()["items"]
for f in ![git ls-files |-o].paths(): print(f.suffix)
for entry in !(journalctl -f -o json).jsonl(): print(entry["MESSAGE"])

from xoxo import converter

@converter
def lxml(text: str):          # in rc.xo, to have it in every session
    import lxml.etree
    return lxml.etree.fromstring(text.encode())

![curl -s $URL |-o].lxml()
```

Reference: [converters](reference.md#converters).

## Failures

### A failing command

A failure raises [`CommandError`](../python_api.g.md#commanderror) where the code drops it, at the prompt as in a script: a statement whose last command fails (bash's `set -e` rule, decided by reading the line), and a `![…]`, `$[…]` or `j.wait()` used as a statement. At the prompt the error prints nothing, `$?` holds the failure and the rest of the input is skipped: `false; echo hi` prints nothing. A `Result` that is tested or used does not raise: `r = ![false]`, `if ![false]: …`. `$(cmd)` raises when `cmd` fails. To accept some statuses and raise on the others, `r.check_returncode(ok=(0, 1))`.

```xoxo
from xoxo import CommandError
try: x = $(false)
except CommandError as e: print(e.returncode)      # prints 1
```

A script stopped by a failure exits with that command's status; a signal `n` gives `128 + n`. Reference: [failure of a command](reference.md#failure-of-a-command).

### A command that does not exist

Status 127 and one line, `xoxo: NAME: command not found`, as in bash. `x` alone runs a command, `@ x` shows the value.

```xoxosession
$ nosuch
xoxo: nosuch: command not found
$ @ $?                      # shows <returncode=127>
```

### `$?` after an error at the prompt

A Python error (`1/0`) sets `$?` to `<returncode=1>`; a syntax error leaves it alone.

```xoxo
@ 1/0                     # a traceback ending in ZeroDivisionError: division by zero
@ $?                      # shows <returncode=1>
```

### `$?` after a Python statement that ran commands

A Python statement that ran commands without raising resets `$?` to success like any other, scripts included: `r = ![false]`, `if $ false: pass`, and a `try` that caught a failed `$(…)` all leave `$?` at 0 (`false` then `x = 1` then `@ $?` shows `<returncode=0>`). `x = $(false)` is not one of them: it raises, so the statement keeps the failure (`$?` is 1; a script stops with status 1).

## Python side

### Commands inside Python

`$ L` is a command where a value is expected; it gives a `Result`. It works after `return`, in `if`, `while` and `for` headers, and as an operand of `not`, `and`, `or` and comparisons. Elsewhere use `![…]`.

```xoxo
if $ git diff --quiet: print("clean")
n = $(git rev-list --count HEAD) |> int
```

Reference: [where things end](reference.md#where-things-end).

### Path strings

A `p` prefix on a string makes it a `pathlib.Path`, with `$NAME` and a leading `~` expanded as Xonsh does. It is Python text: in a word, write `@(p"…")`.

```xoxo
for f in p"~/notes".glob("*.md"): print(f.stem)
cfg = p"$HOME/.config" / "xoxo"
```

Reference: [path strings](reference.md#path-strings).

### The session object `@.`

`@.` followed by a name, where a Python value can start, is xoxo's session object. It has three attributes, in Xonsh's spelling:

- `@.env`: the environment, as a mapping (`[]`, `get`, `in`, `del`). `@.env.swap(A=1)` is a context manager that restores the previous values on exit, also after an exception, and removes a name that was unset. `@.env.help("PATH")` prints the documentation of a variable.
- `@.imp`: inline import, `@.imp.json.dumps(x)`, `@.imp.os.path.join(a, b)`. A submodule is imported when it is missing (`@.imp.xml.etree.ElementTree`). `@.imp.m` stands for the module: attributes read and set go to it; `importlib.reload` takes `sys.modules['m']`.
- `@.lastcmd`: the result of the last command, the same object as `$?`.

Nothing else: `@.ctx`, `@.shell` and the other names of Xonsh's session are errors that say so. After a value, `@` is still a matrix product (`a @.5` is `a @ 0.5`). A statement may start with `@.` (`@.env["X"] = "1"`), and a decorator may be `@@.imp.functools.cache`. In a command's words `@` is plain text (`echo @.env` prints `@.env`).

```xoxo
@.env["EDITOR"] = "vi"
with @.env.swap(LC_ALL="C"):
    $ sort data.txt
```

Reference: [the session object](reference.md#the-session-object-). Its members: [Python API](../python_api.g.md#the-session-object-).

### Values are shown at the prompt

At the prompt a Python expression that is not `None` is displayed, in a block too (not in a `def` or `class`); a command shows its own output instead.

```xoxo
@ 2 ** 10                 # shows 1024
@ $(ls).split()[0].upper()   # shows 'A.PY' when a.py is the first file
ls                        # shows ls's own output, not a value
for i in range(2): i      # shows 0 then 1
@ [{"n": "a", "size": 3}, {"n": "bb", "size": 10}]   # a table: header n, size
```

Reference: [display](reference.md#display).

### One-line blocks

The colon of a header may be followed by another header, as in Coconut. A clause on the same line belongs to the innermost header that can take it. A clause on the next line lines up with its header's column, as in Python. A block after such a line is indented past its innermost header's column, by any width.

```xoxo
with open(p) as fh: for line in fh: print(line.rstrip())
if a: if b: x() else: y()         # the else of `if b`
print("start"); for f in fs: g(f) # a compound after `;`: its own line, in the same block
```

After a colon the mode is Python, so a command there needs `$ `. Reference: [one-line blocks](reference.md#one-line-blocks).

### Python words in a command

A `$ ` command that follows Python code on its line (a header, a colon, an operand) takes the rest of the line, so a word that Python could read as the rest of the line (`and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`) would be an argument. It is an error instead: quote the word or write the command as `![…]`. Other keywords stay words (`if a: $ echo for while`).

```xoxosession
$ if $ echo and True: print(1)
xoxo: `and` cannot be used unquoted in a `$ ` command that follows Python code on its line
$ if a: ![make] else: print("no")
```

Reference: [where things end](reference.md#where-things-end).

### Aliases

`aliases["ll"] = "ls -la"` and `alias ll='ls -la'` define a string alias, which is xoxo text compiled when it is set (a bad text is an error there). A one-command alias replaces the command and the words you type go after it. A pipeline alias is spliced into your pipeline: with `alias psg='ps aux | grep'`, `psg ssh | wc -l` is `ps aux | grep ssh | wc -l`. An alias of several commands (`alias up='cd .. && ls'`) runs alone as a group, so its `cd` stays; used as a stage of a pipeline it runs in a subshell (so its `cd` is undone); with `&` or in `!(…)` it is an error (`$(up) |$ …` captures it). Arguments always go at the end: there is no `$args`.

```xoxo
alias ll='ls -la'
alias up='cd .. && ls'
ll src          # ls -la src
up | cat        # the output of `cd .. && ls`, the directory unchanged after
```

A function alias (`aliases["f"] = f`) gets `args`, `stdin`, … as in xonsh. When it is the whole command (`f a`, `f > log`, `$(f)`), it runs in the shell's own thread: its commands and the programs they start behave as at the prompt, and an exception is a Python exception. As a stage of a pipeline, or with `&`, it runs in Xonsh's thread, as a subshell (its `cd` does not reach the shell), and an exception is reported on the stage's stderr. `command NAME` skips aliases.

Reference: [aliases](reference.md#aliases).

## Scripts and lines

### Running files

`xoxo script.xo args…` runs a file; arguments are in `sys.argv`, and `__file__` is its absolute path, as in Python. A script's first line `@@` makes Python the default at its top level.

```xoxo
xoxo -c 'ls -la | grep py'
```

### Comments and long lines

`#` starts a comment at the start of a word. A line continues after a trailing `\`, `|`, `&&`, `||` or `|>` (a comment may follow it), and inside quotes, brackets and `$(…)`. Reference: [lines](reference.md#lines-comments-continuation).

### ^C in a script

No traceback: the script ends as killed by SIGINT, so a calling loop can stop.

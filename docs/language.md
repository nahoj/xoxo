# The language

xoxo reads each statement as Unix (U) or as Python (P), by how it starts, never by what is defined. This page is the tour; the rules are in [SPEC.md](../project/SPEC.md), cited as "SPEC §n". Tags in the headings say who decided: see the [index](README.md).

Examples are lines typed at the prompt, shown without it.

## Modes

### A statement is Unix or Python by its start [PO]

At the top level a line is Unix unless it plainly starts like Python: a keyword (`import`, `for`, `def`, …), an assignment (`x = 1`, `$EDITOR = "vim"`), or a first word with a `(` in it (`print(x)`). Inside a block, the default is Python.

    ls -la | grep py          # Unix
    x = 5                     # Python: an assignment
    print(x * 2)              # Python: a call
    for f in files:           # Python
        n = len(f)

SPEC §2.

### `$ ` and `@ ` choose explicitly [PO]

`$ ` at the start of a statement says Unix, `@ ` says Python, wherever the statement is. They are how a command goes in a block and an expression gets shown.

    @ x + 1                   # Python: shows 6
    for f in files:
        $ wc -l @(f)          # Unix, in a block
    $ echo hi; echo there     # after `;` the mode stays the same

SPEC §1, §2.

### Several statements on a line [PO]

`;` separates statements. The next one starts in the mode of the previous one: `@ x = 3; x + 1` is Python throughout, `ls; cd src` is Unix throughout.

## Commands

### Words and quotes [agent]

Words follow bash. `'…'` is literal; `"…"` expands `$NAME`, `${NAME}`, `$?`, `$(…)` and `@(…)`; a bare `\` escapes a special character. `~` and globs (`* ? [ ] **`, classes as bash reads them: `[^a]`, `[]a]`, `[[:alpha:]]`) expand, sorted, and a glob with no match is an error (`config.failglob = False` passes it as typed, as bash does, see [config](config.md)). An unset `$NAME` is an error too: write `${NAME:-default}` for an optional value. `**` follows links to directories unless `config.globfollow = False`; `config.dotglob` and `config.nocaseglob` are bash's `dotglob` and `nocaseglob` (see [config](config.md)). There are no extended globs (`?(…)`, `@(…)`). Braces expand as in bash (`cp f{,.bak}`, `mkdir -p src/{a,b}`, `{1..5}`, `{a..e}`), before everything else, so `*.{py,md}` is two globs; one with no match is dropped (`*.md`), and the word is an error only when neither matches.

    echo "Hello $USER" '$USER' ~/src/*.py
    rg \bfoo\b src

SPEC §5.

### Brackets match [PO]

Unquoted `( ) [ ] { }` come in pairs within their command, as in xonsh: `echo }`, `echo a]` and `tr { [` are errors, so write `\}` or `'['`. A newline inside an open bracket continues the line. A glob class's content does not count (`*.[(]`, `[]a]`), and neither does a `${X:-…}` default. Matched, a bracket does what its place says: a glob, the command `[ … ]`, a brace expansion, a literal `{}` or `HEAD@{1}`, a group.

    find . -name '*.orig' -exec rm {} \;
    [ -f x ] && echo HEAD@{1} *.[ch]

SPEC §5.1.

### Python values in a word [agent]

`@(expr)` puts a Python value into a command. One value is one argument and is never split or globbed; a list is several arguments.

    echo "wip @(n + 1)"
    rm @($(fd -e pyc).splitlines())

SPEC §8.1.

### Variables for one command [agent]

`NAME=value cmd` sets a variable for that command. In Python, `$NAME` reads and assigns the environment.

    EDITOR=vim git rebase -i HEAD~3
    $PATH.append("/opt/bin")

### Redirections [agent]

bash's: `< > >> 2> 2>> &> &>> 2>&1 1>&2 <<<`. xonsh's `e>` family is an error that shows the bash spelling. Groups take redirections too.

    make 2> err.log
    (cd src && make) > build.log

SPEC §5.4.

## Chains

### Pipes, `&&`, `||`, `;` [agent]

As in bash: `|` and `|&` pipe, `&&` and `||` chain on the status, `!` negates. In a chain, a Python operand is allowed only as the last one.

    test -d build || mkdir build && cd build
    make && @ notify()

SPEC §3.

### Value pipes [agent]

`|>` feeds a command's output, as text, to a Python function; `|$` feeds a Python value to a command's stdin; `<|` is the same with the command on the left. A leading `.` calls a method.

    ls -la |> .splitlines() |> len
    @ [1, 2, 3] |> json.dumps |$ cat
    jq '.[] | .name' <| json.dumps(rows)

SPEC §6.2.

### Groups and subshells [agent]

`( … )` and `$(…)` run in a subshell: the directory, the environment and the umask come back after it.

    (cd src && make)
    root = $(cd @(d) && git rev-parse --show-toplevel)

`{ … }` and `${ … }` [PO] are the same without the subshell, as in bash: a `cd` inside stays, `exit` leaves the shell. `{` is a word followed by a space; the `}` that matches it closes, so the `;` before it is optional. `${ … }` is a value, like `$(…)`: the word goes on after its `}`.

    { make; make test } > build.log
    here = ${ cd src; pwd }
    echo "${ git rev-parse --short HEAD }-dirty"

In a block, where Python is the default, a line starting with `{` or `(` is Python: write `$ { … }`.

SPEC §4.4.

## Capturing

### Three forms [PO]

What a command does with its output depends on the form around it.

    $(cmd)       # stdout as a string, no trailing newline
    ![cmd]       # runs it, output on the terminal, gives a Result
    !(cmd)       # starts it, gives a Job: .wait(), .done
    cmd &        # in the background; the shell says when it ends

Flags right after the bracket choose what is captured: `-o` stdout, `-e` stderr, a capital removes. `![-oe cmd]` keeps both; `$(-e cmd)` is both streams as text. `$(…)` and `![…]` take several commands, separated by `;` or newlines; `&` and `!(…)` take one pipeline only.

    r = ![-oe sh -c 'echo out; echo err >&2; exit 1']

SPEC §4.

### The result [PO]

A `Result` has `.returncode`, `.pipestatus`, `.out` and `.err` (an error when that stream was not captured). It is true when the status is 0. `$?` is the last pipeline's `Result` in Python, and its status as text in a command word. A Python statement at the top level (an assignment, `if`, `def`, `print(…)`) that ends normally sets it back to success once it has ended, as a bash assignment does: `false` then `x = 1` leaves `$?` at 0 (and the prompt shows no failure). A script whose last statement is Python exits 0. `[open]` for the statements that ran commands inside: `x = $(false)` and `if $ false: pass` give 0 for now (bash gives 1 for `x=$(false)`).

    if not r: print(r.err)
    echo "status: $?"

SPEC §9.1.

## Failures

### A failing command [agent]

At the prompt a failure sets `$?` and nothing is raised. In a script, a statement whose last command fails raises `CommandError` (bash's `set -e` rule, decided by reading the line). `$(cmd)` raises when `cmd` fails; `![…]` never does.

    from xoxo import CommandError
    try: x = $(false)
    except CommandError as e: print(e.returncode)

A script stopped by a failure exits with that command's status; a signal `n` gives `128 + n`. SPEC §9.2.

### A command that does not exist [agent]

Status 127 and one line, `xoxo: NAME: command not found`, as in bash. A Python name typed alone adds a hint: `x` runs a command, `@ x` shows the value.

### `$?` after an error at the prompt [open]

A Python error (`1/0`) sets `$?` to `<returncode=1>`; a syntax error leaves it alone. Interim; the options are in decision 67.

## Python side

### Commands inside Python [agent]

`$ L` is a command where a value is expected; it gives a `Result`. It works after `return`, in `if`, `while` and `for` headers, and as an operand of `not`, `and`, `or` and comparisons. Elsewhere use `![…]`.

    if $ git diff --quiet: print("clean")
    n = $(git rev-list --count HEAD) |> int

SPEC §7.

### The session object `@.` [PO-via-agent]

`@.` followed by a name, where a Python value can start, is xoxo's session object. It has three attributes, in xonsh's spelling:

- `@.env`: the environment, as a mapping (`[]`, `get`, `in`, `del`). `@.env.swap(A=1)` is a context manager that restores the previous values on exit, also after an exception, and removes a name that was unset. `@.env.help("PATH")` prints the documentation of a variable.
- `@.imp`: inline import, `@.imp.json.dumps(x)`, `@.imp.os.path.join(a, b)`. A submodule is imported when it is missing (`@.imp.xml.etree.ElementTree`). `@.imp.m` stands for the module: attributes read and set go to it; `importlib.reload` takes `sys.modules['m']`.
- `@.lastcmd`: the result of the last command, the same object as `$?`.

Nothing else: `@.ctx`, `@.shell` and the other names of xonsh's session are errors that say so. After a value, `@` is still a matrix product (`a @.5` is `a @ 0.5`). A statement may start with `@.` (`@.env["X"] = "1"`), and a decorator may be `@@.imp.functools.cache`. In a command's words `@` is plain text (`echo @.env` prints `@.env`).

    @.env["EDITOR"] = "vi"
    with @.env.swap(LC_ALL="C"):
        $ sort data.txt

SPEC §2, §6.

### Values are shown at the prompt [agent]

At the prompt a Python expression that is not `None` is displayed; a command shows its own output instead.

    @ 2 ** 10

SPEC §9.3.

### One-line blocks [PO-via-agent]

The colon of a header may be followed by another header, as in Coconut. A clause on the same line belongs to the innermost header that can take it. A clause on the next line lines up with its header's column, as in Python. A block after such a line is indented past its innermost header's column, by any width.

    with open(p) as fh: for line in fh: print(line.rstrip())
    if a: if b: x() else: y()         # the else of `if b`

After a colon the mode is Python, so a command there needs `$ `. SPEC §2.

### Python words in a command [PO-via-agent]

A `$ ` command that follows Python code on its line (a header, a colon, an operand) takes the rest of the line, so a word that Python could read as the rest of the line (`and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`) would be an argument. It is an error instead: quote the word or write the command as `![…]`. Other keywords stay words (`if a: $ type ls`).

    if $ echo and True: print(1)     # error: `and` in a `$ ` command
    if a: ![make] else: print("no")

SPEC §7.

### Aliases [agent]

`aliases["ll"] = "ls -la"` and `alias ll='ls -la'` define a string alias, which is xoxo text compiled when it is set (a bad text is an error there). A one-command alias replaces the command and the words you type go after it. A pipeline alias is spliced into your pipeline: with `alias psg='ps aux | grep'`, `psg ssh | wc -l` is `ps aux | grep ssh | wc -l`. An alias of several commands (`alias up='cd .. && ls'`) runs alone as a group, so its `cd` stays; used as a stage of a pipeline, with `&` or in `!(…)` it is an error with a hint (`$(up) |$ …` captures it). Arguments always go at the end: there is no `$args`.

    alias ll='ls -la'
    alias up='cd .. && ls'
    ll src          # ls -la src
    up | cat        # error: an alias of several commands is a whole pipeline

A function alias (`aliases["f"] = f`) gets `args`, `stdin`, … as in xonsh. When it is the whole command (`f a`, `f > log`, `$(f)`), it runs in the shell's own thread: its commands and the programs they start behave as at the prompt, and an exception is a Python exception. As a stage of a pipeline, or with `&`, it runs in xonsh's thread and an exception is reported on the stage's stderr. `command NAME` skips aliases.

## Scripts and lines

### Running files [agent]

`xoxo script.xo args…` runs a file; arguments are in `sys.argv`. A script's first line `@@` makes Python the default at its top level.

    xoxo -c 'ls -la | grep py'

### Comments and long lines [agent]

`#` starts a comment at the start of a word. A line continues after a trailing `\`, `|`, `&&`, `||` or `|>` (a comment may follow it), and inside quotes, brackets and `$(…)`. SPEC §10.

### ^C in a script [PO]

No traceback: the script ends as killed by SIGINT, so a calling loop can stop.

# xoxo

xoxo is a shell language that mixes Unix shell syntax and Python. It is a Python
package built on the xonsh runtime (process pipelines, environment, job control).

Typing a command should flow from left to right, without going back to what is already
written. So there are two syntaxes, side by side and clearly delimited: a line is Unix
by default (`ls -la | grep py`), and you switch to Python explicitly (`@ x = 1`), or by
what the line plainly is (`print(x)`, `for …:`, `x = 1`). A completion that is
predictable and fast comes with it.

xoxo takes the aim of xonsh, the power and cleanliness of Python without a loss of
productivity at the prompt, and leaves its attempt to make the two syntaxes one. It
owes much to xonsh and to Coconut (value pipes). It is not POSIX-compatible.

## Install and run

    uv tool install --managed-python .   # the `xoxo` command, from a checkout
    xoxo                                 # the interactive shell

or, without installing, `uv sync` then `uv run xoxo`. It needs Python 3.14 or newer.

Why `--managed-python`: a shell's Python must survive system upgrades. A venv or pipx
environment points at the system interpreter and breaks when the distribution replaces
it. A uv-managed Python lives in `~/.local/share/uv/python`, and the tool environment
links its minor version, so patch upgrades keep it working. (The option cannot go in
`pyproject.toml`: `uv tool install` reads only the user's uv config. `requires-python`
alone already selects 3.14, and uv downloads it if none is present.) Micromamba is an
alternative: xonsh's install docs recommend it for the same reason.

xoxo brings its own xonsh (`xonsh==0.25.*`). Do not install it into an existing xonsh
environment; the two coexist, and xoxo does not read xonsh's rc files.

Imports at the prompt come from xoxo's own environment. Two ways to add libraries:
directly, `uv tool install --managed-python --with requests --with rich .`; or listed in
a file, one requirement per line, at `~/.config/xoxo/requirements.txt`, then
`uv tool install --managed-python --with-requirements ~/.config/xoxo/requirements.txt .`.
After editing the file, run the same command again: uv keeps the list it installed, not
the file's path.

Other ways to run it:

    xoxo -c 'ls -la | grep py'     # one command line, then exit
    xoxo script.xo arg1 arg2       # a script
    echo 'echo hi' | xoxo          # a script on standard input
    xoxo --complete 'git ch'       # the completions of a text, as JSON

`--no-rc` skips the rc file (below). A script never reads it.

### As a terminal's shell

Set the command of your terminal emulator (not the system login shell, which is not
supported yet) to `xoxo`, or run `xoxo` from another shell.

## A tour

The examples are lines to type at the prompt (shown here without it). A line is Unix
unless it plainly starts like Python; `$ ` and `@ ` at the start of a statement say
which, whatever the rest looks like.

    ls -la | grep py              # Unix: pipes, quotes, $VAR, ~, globs
    echo "Hello $USER"
    EDITOR=vim git rebase -i HEAD~3
    x = 5                         # an assignment is Python
    @ print(x * 2)                # `@ ` forces Python
    $ which ls                    # `$ ` forces Unix
    n = $(git rev-list --count HEAD) |> int
    echo "wip @(n + 1)"           # `@(…)` puts a Python value into a word

What a command does with its output depends on the form around it:

    $(cmd)       # its output, as a string (a failed command is an error: `CommandError`, `from xoxo import CommandError` to catch it)
    ![cmd]       # runs it and gives a `Result`: .returncode .pipestatus .out .err
    !(cmd)       # starts it and gives a `Job`: .wait(), .done
    cmd &        # in the background; the shell says when it ends

    r = ![-oe sh -c 'echo out; echo err >&2; exit 1']   # flags: -o -e capture, -O -E not
    if not r: print(r.err)

Value pipes connect commands and Python functions:

    ls -la |> .splitlines() |> len
    echo @($(ls src).splitlines())               # a list becomes several words
    import json
    @ [1, 2, 3] |> json.dumps |$ cat             # a value into a command's stdin

Python blocks have continuation and indentation. Inside one the default is Python, so
a command there starts with `$ `:

    from pathlib import Path
    for f in Path("src").rglob("*.py"): $ wc -l @(f)
    with open(p) as fh: for line in fh: print(line.rstrip())
    if $ git diff --quiet: print("clean")
    for i in range(3):
        $ echo item @(i)

`(cd src && make)` runs a group in a subshell; `a && b`, `a || b` and `a; b` are as in
the shell.

## Configuration: `rc.xo`

The interactive shell runs `$XDG_CONFIG_HOME/xoxo/rc.xo` (`~/.config/xoxo/rc.xo`) before
the first prompt, in xoxo syntax and in the namespace you work in, so what it defines is
there at the prompt. A missing file is fine; an error in it is reported and the shell
starts anyway; `exit N` in it ends the shell.

Settings are attributes of `config` (`examples/rc.xo` is a commented rc file with all of them):

    from pathlib import Path
    from xoxo.config import config

    config.prompt = "> "                      # a string, or a function returning text
    config.history_path = Path("~/.xoxo_history").expanduser()
    config.completion_timeout = 2.0           # seconds for an external completer
    config.carapace = True                    # arguments from carapace, if installed
    config.jedi = True                        # Python completion after calls, subscripts, literals
    config.highlight = True                   # color the line by mode and token kind
    config.style = {"u.command": "bold ansiblue"}   # class name -> prompt_toolkit style

`style` overrides the default colors (ANSI color names, no backgrounds) of the classes
`u.command`, `u.word`, `u.string`, `u.escape`, `u.variable`, `u.operator`, `u.redirect`,
`u.assign`, `p.keyword`, `p.builtin`, `p.number`, `p.string`, `p.operator`, `p.name`,
`p.variable`, `sigil`, `form`, `pipe`, `comment` and `error`; a mode alone (`xoxo.u`) tints
all of its classes. Highlighting is lexical: it shows how the line is read, not whether
a command exists.

`prompt` may be a function (it may use ANSI escapes). Commands it runs do not change
`$?`. With starship:

    config.prompt = lambda: $(starship prompt --status=@($?.returncode))

The default prompt is `xoxo$ `. `source FILE` runs a xoxo file in the current session
(its names stay defined). `source-xonsh FILE` runs a xonsh file; for a virtualenv,
`source-bash .venv/bin/activate`, or `source-xonsh .venv/bin/activate.xsh` when it has
one, which also gives `deactivate`. xonsh's own rc files are not read.

## History and completion

History is prompt_toolkit's own: a file at `$XDG_STATE_HOME/xoxo/history`
(`~/.local/state/xoxo/history`), Up and Down, `^R` for the search. Right (or Ctrl+E,
Ctrl+F) takes the whole grey suggestion; Alt+Right, Ctrl+Right or Alt+F one word of it.
Up and Down with text typed go through the entries that start with it. Enter runs the
input when it is whole, wherever the cursor is on its last line; Alt+Enter always
starts a new line. atuin does not record xoxo's commands yet: it needs shell hooks that
xoxo does not have.

Tab completes command names, paths (also after `--opt=`), `$VARIABLES`, `~user`, Python
names and attributes of what you already defined or imported, and capture flags. Tab on
an empty command name asks "Display all N possibilities?" first. After a call, a
subscript or a literal (`Path(p).re`, `rows[0].pa`, `"a b".sp`, `$(ls).split()[0].st`)
the attributes come from [jedi](https://github.com/davidhalter/jedi), which reads the
source and the declared types of what you defined or imported and never runs your
objects; it is loaded after the first prompt, and keeps its cache in
`$XDG_CACHE_HOME/xoxo/jedi`. For the arguments of
commands, xoxo asks [carapace](https://carapace.sh) when it is installed. A prefix with no
uppercase letter also matches other cases (`readme` finds `README.md`, listed after the
exact matches); one with an uppercase letter matches exactly. Why a
completion has nothing to offer shows in the bottom line, until the next key.

## Reserved names

In Python text the names `__xh<digits>__` and `__xoxo_vp__`, `__xoxo_lp__`,
`__xoxo_up__`, `__xoxo_it__`, `__xoxo_paren__` belong to the compiler; using one is an
error.

## More

- `SPEC.md`: the language.
- `XONSH.md`: every difference from xonsh, with the reason.
- `ARCHITECTURE.md`: the design; `TASKS.md` the build plan.
- `tests/e2e/README.md`: the checks to do by hand in a terminal.

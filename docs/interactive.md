# The interactive shell

What the prompt does. The keys are in [keys.md](keys.md), the settings in [config.md](config.md), the language in [language.md](language/tour.md).

## The prompt

### The prompt text

The default prompt is `xoxo{line_mode}{cursor_mode} `, shown as `xoxo$$ ` on an empty line. `config.prompt` is a string, or a function that returns text (ANSI escapes allowed); commands the function runs do not change `$?`. Keys typed while the prompt is computed are not echoed; the next prompt reads them.

```xoxo
from xoxo.config import config
config.prompt = lambda: $(starship prompt --status=@($?.returncode))
config.prompt = "> "      # a fixed prompt
```

`config.right_prompt` is the same for the right of the first line (empty by default); it disappears when the input reaches it. With Starship:

```xoxo
config.right_prompt = lambda: $(starship prompt --right --status=@($?.returncode))
```

#### Mode marks

In the text of either prompt, two marks are shown as `$` (Unix) or `@` (Python) and follow what you type:

- `{line_mode}`: the default mode of the cursor's line, that is, how a statement that does not say is read there. A continued line (`\`, an open bracket) is part of the line that it continues.
- `{cursor_mode}`: the mode of the text at the cursor, as read from what is before it.

| Before the cursor | Shown |
|---|---|
| nothing, `ls `, `impor`, `import` | `$$` |
| `@ `, `import `, `x = `, `print(` | `$@` |
| `if True:⏎` and four spaces | `@@` |
| the same, then `$ ` | `@$` |
| `echo a \⏎    @(` | `$@` |
| `x = $(` | `$$` |

The function still runs once per prompt, so it can be slow: xoxo replaces the marks itself. Once entered, an input keeps the marks it had when you pressed Enter.

```xoxo
config.prompt = lambda: $(starship prompt --status=@($?.returncode)) + "{line_mode}{cursor_mode} "
```

In an f-string they are written `{{line_mode}}`. Written in `starship.toml` they work too, unless `$STARSHIP_SHELL` is `xonsh` (Starship then doubles the braces) or another shell (it adds that shell's escapes).

### The rc file

The interactive shell runs `$XDG_CONFIG_HOME/xoxo/rc.xo` (`~/.config/xoxo/rc.xo`) before the first prompt, in xoxo syntax, in the namespace you work in. A missing file is fine, an error in it is reported and the shell starts anyway, `exit N` in it ends the shell. Xonsh's rc files are not read. `--no-rc` skips it; scripts never read it. [config.md](config.md) lists the settings.

### Enter and several lines

As in Xonsh: Enter runs the input when it is whole, wherever the cursor is on its last line. When the input is not finished (an open bracket, a block, a trailing `|`), or there is text below the cursor, it starts a new line, indented. Alt+Enter always runs the input. Shift+Enter always starts a new line (`if a: x()` Shift+Enter `else: y()`).

At the prompt, an input that is only `$NAME` or `@name` (a comment allowed) shows the value, as `@ $NAME` or `@ name` does; a script or a longer input is unchanged. When the value is a string that names a command, the next prompt starts with `$ $NAME` or `$ @(name)` already typed: Enter runs it. `@name` alone is complete, so a decorator typed at the prompt needs Shift+Enter after it (dotted ones, `@functools.cache`, are unchanged).

Shift+Enter needs the same terminal support as in Xonsh: see its [keyboard shortcuts](https://xon.sh/keyboard_shortcuts.html).

```xoxo
for f in files:⏎
    $ wc -l @(f)⏎⏎

ls |⏎                     # unfinished: a new line, not a run
wc -l⏎                    # whole: it runs `ls | wc -l`
echo a b⏎                 # with the cursor after `echo`: it still runs the whole line
x = [1,⏎                  # an open bracket: a new line
2]⏎
```

After a line that ends with an opener (`$(`, `@(`, `![`, `!(`, `${ `, `(`, `[`, `{`), the next line is indented four more than that line, one step however many openers end it. A `)`, `]` or `}` typed on a line of blanks goes back to the line of the opener it closes. Xonsh keeps the line's indentation there and leaves the closer where it is typed.

Backspace with only spaces before the cursor, past the first line, goes back to the nearest smaller indentation of the lines above (Xonsh deletes one space).

```xoxo
echo @(⏎
    2 + 2⏎
)⏎                        # prints 4: the `)` went back to column 0 when typed
```

A line wider than the screen wraps to column 0; the lines after a newline start under the prompt's end (as in Xonsh).

## History

### The history file

History is prompt_toolkit's own: a file at `$XDG_STATE_HOME/xoxo/history` (`~/.local/state/xoxo/history`). There is no `history` command; atuin is the way to search a long history (below).

### A leading space

An input that starts with a space or a tab runs as without it and is not stored in xoxo's history (bash's `HISTCONTROL=ignorespace`). A block typed after the space keeps its shape: the indentation common to its lines is dropped. The input is still given to the events below as typed, as Xonsh does; atuin itself skips it.

```xoxo
␣echo secret              # runs, prints secret, and is not in the history file
```

### The grey suggestion and Up

The most recent entry that starts with what you typed shows in grey. Right takes it all, Alt+Right or Ctrl+Right one word. Up and Down with text typed walk the entries that start with it.

```xoxo
git status -sb⏎
gi                        # grey after the cursor: `t status -sb`; Right takes it
```

### atuin

xoxo has no atuin code. It fires Xonsh's `on_precommand`, `on_postcommand` and `on_ptk_create` events (see Hooks), which is all atuin's own Xonsh script needs. Put these lines in the rc file:

```xoxo
import shutil
from xonsh.built_ins import XSH
if shutil.which("atuin"):
    XSH.builtins.execx($(atuin init Xonsh --disable-up-arrow))
```

Every input then goes to atuin with its status and duration, and ^R is atuin's search. `--disable-up-arrow` keeps Up as xoxo's prefix walk; without it atuin takes Up. Startup costs what these lines and atuin's script run: `atuin init`, `atuin uuid` and a background `prepare-search-index`, about 90 ms in all (M18 review). Other tools' Xonsh scripts that use only these three events may work the same way.

### mise

`mise activate xonsh` needs events xoxo does not fire (`on_pre_prompt`; `on_chdir` for `cd`). `xoxo/data/mise.xo` is its translation: it runs `mise hook-env` once and after each input (a `config.after_command` hook), and defines the `mise` alias so that `mise shell` and `mise deactivate` change the session. In the rc file:

```xoxo
import importlib.resources, shutil
if shutil.which("mise"):
    $ source @(importlib.resources.files("xoxo") / "data" / "mise.xo")
```

### Hooks

`config.before_command` and `config.after_command` are lists of functions called around each input the prompt runs (not scripts, `-c` or the rc file). A hook that raises prints one line; `$?` is not changed by hooks.

```xoxo
from xoxo.config import config
config.before_command.append(lambda text: print("before:", text.strip()))
config.after_command.append(lambda text, status, seconds: print(f"{seconds:.1f}s"))
```

With these in the rc file, `echo hi` prints `before: echo hi`, `hi`, then `0.0s`.

The prompt also fires three of Xonsh's events: `on_precommand` (`cmd`, the input with its newline) before the input runs, `on_postcommand` (`cmd`, `rtn`, `out`, `ts`) after it, and `on_ptk_create` once when the prompt is built (`prompter`, `history`, `completer`, `bindings`: keys added to `bindings` apply). Order: `before_command`, `on_precommand`, the input, `on_postcommand`, `after_command`. Xonsh's runtime under xoxo still fires its own events, in scripts too (`on_chdir`, `on_envvar_new`, `on_envvar_change`, `on_pre_spec_run`, `on_post_spec_run`); the other events of Xonsh's shell (`on_pre_prompt`, `on_post_prompt`, `on_transform_command`, `on_command_not_found`, `on_post_init`, `on_exit`, …) are never fired: a handler for one registers and never runs. `exit` typed at the prompt still fires `on_postcommand` (Xonsh skips it), so atuin records its end. A handler that raises is Xonsh's warning (the error and "Exception raised in event handler; ignored."), and the input runs.

## Completion

### What Tab completes

Command names, paths (also after `--opt=`), `$VARIABLES`, `~user`, program names after `=`, capture flags, glob qualifiers, and Python names and attributes of what you defined or imported. Arguments of commands come from [carapace](https://carapace.sh) when it is installed. A prefix with no uppercase letter also matches other cases (`myfile` finds `MYFILE.md`, after the exact matches); one with an uppercase letter matches exactly. When a completion has nothing to offer, the bottom line says why until the next key.

```xoxo
ls ~/.con⇥                # ~/.config/
echo $HO⇥                 # $HOME
ls -l =pyth⇥              # =python3, the program's path when run
ls *(⇥                    # the glob qualifiers, each with what it selects
@ os.pa⇥                  # os.path (after `import os`)
myfile⇥                   # MYFILE.md, when no `myfile` file exists
```

In a brace word, Tab completes the alternative under the cursor: `ls src/{co⇥` lists `common/` and `compiler/`, `cp src/{main.py,ut⇥` the names that start with `ut`, and only that alternative is written (a file gets no space: the brace is still open; a name with a comma is quoted). After a closed group (`ls {a,b}/fo⇥`) there is nothing to offer and the bottom line says "paths: not completed after a closed `{…}`".

### What each position offers

The position comes from the text before the cursor, with no guessing and nothing run.

- a command name: after the start of a statement, `$ `, `$(`, `${ `, `![`, `!(`, `(`, `{ `, `|`, `|&`, `|$ `, `&&`, `||`, after an env assignment (`A=1 `)
  - commands and aliases
- after `|-` before the closer of `$(`, `![`, `!(`
  - capture flags
- an argument
  - the command's external completer (carapace), else paths; an alias's arguments as those of what it expands to (`ll -⇥` as `ls -l -⇥`); inside `alias NAME='TEXT` the text is completed as a command line, with no trailing space (`alias ll='ls --col⇥`)
- after `=` and a first letter, in an argument, a redirection's target or an assigned value (`=gi`, `A==gi`)
  - programs of `$PATH`, not aliases nor builtins
- after the `(` of glob qualifiers (`*(`, `*(.`), in an argument or a redirection's target
  - the qualifiers, with their descriptions: not one already typed (but `^` and `-`), and right after `^` or `-` only what it affects
- after `$`
  - environment variables
- Python (after `@ `, `@(`, `|>`, `<|`, in a block)
  - names and attributes
- after `|> .` when the left side is Unix, and after `$(…).`
  - `str` attributes
- after `![…].`
  - `Result` attributes
- after `!(…).`
  - `Job` attributes

    gi⇥                       # a command name: git, gio, …
    git checkout ma⇥          # an argument: carapace lists the branches
    $(ls |-⇥                  # the capture flags
    $(ls).sp⇥                 # `str` attributes: split, splitlines, …
    !(sleep 1).wa⇥            # `Job` attributes: wait

### Python completion after calls

After a call, a subscript or a literal (`Path(p).re`, `rows[0].pa`, `$(ls).split()[0].st`) the attributes come from [jedi](https://github.com/davidhalter/jedi). It reads the source and the declared types of what you defined or imported and never runs your objects. It loads after the first prompt, in a thread, and keeps its cache in `$XDG_CACHE_HOME/xoxo/jedi`. `config.jedi = False` turns it off.

```xoxo
from pathlib import Path
Path("a").with_⇥          # with_name, with_stem, with_suffix, …
rows = $(ls).split()
rows[0].upp⇥              # upper
```

## Display

### Highlighting

The line is colored as you type, by what it is: Unix command, word, string, variable, Python keyword, name, number, operators. A command name that is not an alias, a builtin or a program on `$PATH` is red once the shell has its list of commands (a second or so after start); names with `/`, quotes, `$` or globs are not checked. A Python name that neither Python nor what you are typing defines is colored as `$NAME` when a variable of that name is set, since that is what it reads, and underlined when none is. This errs toward silence: the text rarely parses yet, so a name before `=`, before `,` outside brackets, after `for`, `as`, etc. counts as defined. `config.highlight` and `config.style` change it ([config.md](config.md)).

```xoxo
echo "a $HOME" | wc -l     # command `echo`, string, variable, pipe, command `wc`
x = [n for n in range(3)]  # Python: names, keywords, numbers
gti status                 # `gti` is red: no such command
print(USER, usr)           # `print(USER)` reads the environment; `usr` is underlined
config.highlight = False   # in the rc file: plain text
```

### Values

A value shown at the prompt is Python syntax, laid out to the terminal's width: on one line when it fits, else a container one item per line. Nothing is cut. Colors when the output is a terminal (`NO_COLOR` is honoured). Rich does it, loaded at the first value.

```xoxosession
$ @ {"name": "xoxo", "deps": ["xonsh", "prompt_toolkit", "jedi"]}   # at 50 columns:
{
    'name': 'xoxo',
    'deps': ['xonsh', 'prompt_toolkit', 'jedi']
}
$ @ {"a": 1}                       # fits: one line, as `repr`
{'a': 1}
```

A list or tuple of at least two dicts with `str` keys and scalar values is a table with a header (the keys in first-seen order; a missing key is an empty cell). So is one of lists or tuples of the same length (at least 2) of scalars, with no header. A cell is the `str` itself or the `repr`; numbers are right-aligned.

```xoxosession
$ @ [{"n": "a", "size": 3}, {"n": "bb", "size": 10}]
 n    size
─────────────
 a       3
 bb     10
```

Anything else (rows of unequal lengths, a dict among ints, a single row) has the layout above. A `Result` stays `<returncode=0>`. `config.pretty = False` is Python's `repr`. Scripts display nothing.

## Jobs

### Background jobs

`cmd &` prints `[1] PID` and, before a later prompt, `[1]+  Done  cmd`. ^Z stops the foreground job. `jobs`, `fg` and `bg` print bash's lines and take `%N`, `%+`, `%-`. `fg` returns the job's status; ^D with stopped jobs warns once.

```xoxosession
$ sleep 30 &
[1] 2206716
$ jobs
[1]+  Running                 sleep 30 &
$ fg %1
sleep 30

$ sleep 30⏎
^Z                          # stops it, the prompt comes back
$ bg %1                     # it runs in the background
```

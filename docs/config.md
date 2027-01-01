# Configuration

The interactive shell runs `$XDG_CONFIG_HOME/xoxo/rc.xo` (`~/.config/xoxo/rc.xo`) before the first prompt. It is xoxo syntax in your namespace: what it defines is there at the prompt. Settings are attributes of `config`. [examples/rc.xo](../src/xoxo/data/rc.xo) is a commented rc file with all of them: the first interactive shell that finds no rc file creates it from this one (`--no-rc` creates none).

```xoxo
from pathlib import Path
from xoxo.config import config

config.prompt = "> "
config.history_path = Path("~/.xoxo_history").expanduser()
config.highlight = True
```

## Settings

### The `config` fields

| Field | Type, default | What it does |
|---|---|---|
| `prompt` | `str` or function, `"xoxo{statement_mode}{cursor_mode} "` | The prompt text; ANSI escapes and [mode marks](interactive.md#mode-marks). |
| `right_prompt` | `str` or function, `""` | The right prompt, on the first line, hidden when the input reaches it.<br>As `prompt`. |
| `history_path` | `Path`, `$XDG_STATE_HOME/xoxo/history` | The history file. |
| `completion_timeout` | `float`, `2.0` | Seconds an external completer (carapace) may take. |
| `carapace` | `bool`, `True` | Arguments of commands from carapace, if installed. |
| `jedi` | `bool`, `True` | Python completion after calls, subscripts and literals. |
| `highlight` | `bool`, `True` | Color the line by mode and token kind. |
| `autopair` | `bool`, `True` | Typing an opener or a quote also inserts its closer ([keys](keys.md)). |
| `style` | `dict`, `{}` | Class name to prompt_toolkit style, over the defaults. |
| `prompt_toolkit` | `dict`, `{}` | Keyword arguments for prompt_toolkit's `PromptSession`. |
| `before_command` | `list`, `[]` | Functions `f(text)` called before each input. |
| `after_command` | `list`, `[]` | Functions `f(text, status, seconds)` called after it. |
| `failglob` | `bool`, `True` | A glob with no match is an error (with braces: if none matches). |
| `dotglob` | `bool`, `False` | Globs also match names that start with `.` (never `.` and `..`). |
| `nocaseglob` | `bool`, `False` | Globs ignore case. |
| `pretty` | `bool`, `True` | The prompt lays values out to the terminal's width, lists of rows as tables.<br>False: Python's `repr`. |

In an rc file:

```xoxo
from pathlib import Path
config.prompt = () => f"{Path.cwd().name} $ "        # a function, called for each prompt
config.completion_timeout = 5.0       # a slow carapace completer gets 5 seconds
config.carapace = False               # paths only after a command's name
config.before_command.append(lambda text: print("run:", text.strip()))
config.dotglob = True                 # `echo *` lists .gitignore too
```

The `bool` fields can be read and set with the builtin [`shopt`](builtin_unix_commands.md#shopt).

```xoxo
shopt -s dotglob
shopt dotglob             # prints the name padded to 15 columns, a tab and "on" (or "off", with status 1)
config.failglob = False   # the same as shopt -u failglob
```

### Style classes

`config.style` overrides the default colors (ANSI color names, no backgrounds) of these classes: `u.command`, `u.command.unknown`, `u.word`, `u.string`, `u.escape`, `u.variable`, `u.operator`, `u.redirect`, `u.assign`, `u.keyword`, `p.keyword`, `p.builtin`, `p.number`, `p.string`, `p.operator`, `p.name`, `p.name.environment`, `p.name.unknown`, `p.variable`, `sigil`, `form`, `pipe`, `comment` and `error`. A mode alone (`xoxo.u`, `xoxo.p`) tints all of its classes.

```xoxo
config.style = {"u.command": "bold ansiblue", "comment": "italic ansibrightblack"}
```

`u.command.unknown` is a command name that does not exist (red by default; it takes `u.command`'s style under its own); `config.style = {"u.command.unknown": ""}` turns it off.

`p.name.environment` is a Python name that is read from a variable that is set (the style of `p.variable` unless you give it one), and `p.name.unknown` one that nothing defines (underlined).

### prompt_toolkit options

`config.prompt_toolkit` is passed to `PromptSession` over xoxo's own options. `key_bindings` are added to xoxo's, after them, so yours win on the same key. The equivalent of Xonsh's `$COMPLETIONS_DISPLAY = "readline"` is:

```xoxo
from prompt_toolkit.shortcuts import CompleteStyle
config.prompt_toolkit = {"complete_style": CompleteStyle.READLINE_LIKE}
```

`MULTI_COLUMN` is Xonsh's `multi`; the default `COLUMN` is a menu under the cursor. Other examples: `{"mouse_support": True}`, `{"wrap_lines": False}`, `{"prompt_continuation": "... "}` (a prefix for every line after the first, the wrapped parts too).

### Environment, aliases and other files

The rc file is the place for them. Aliases are Xonsh's mapping, and a string alias is xoxo text compiled when it is set. bash's `alias` and `unalias` work too, so a file of bash aliases is read with `source-xoxo aliases.sh`. A function can be an alias too (`aliases["mkcd"] = mkcd`); [Aliases](language/tour.md#aliases) says how each kind runs.

```xoxo
$EDITOR = "micro"
aliases["ll"] = "ls -la"
alias gs='git status -sb'
alias up='cd .. && ls'
source-bash ~/.profile.d/something.sh
```

`source FILE` runs a file in the session, in xoxo, Xonsh, bash, zsh or sh by its extension or `#!` line ([`source` doc](./builtin_unix_commands.md#source)). For a virtualenv, `source-bash .venv/bin/activate` (that file has neither, so `source` takes it for xoxo), or `source .venv/bin/activate.xsh` when it has one (it also gives `deactivate`).

### What Python code sees of the environment

`$X = v`, `export` and the other writes reach commands, `$X` and `@.env`. They do not change `os.environ`, which stays the copy that Python made as xoxo started: `os.getenv`, `os.path.expanduser` and `expandvars`, `Path.home()`, the `~` of a `p"…"` string and `subprocess` without `env=` still see that one. Only `LANG`, `TZ` and the `LC_…` variables are written there too, by the shell itself, not by a subshell. To give such code a value, set `os.environ["X"]` as well, or run the program as a command (`![…]`, `$(…)`).

### Libraries at the prompt

Imports come from xoxo's own environment. Install libraries with it:

```shell
uv tool install --managed-python --with requests --with rich .
```

or list them, one per line, in `~/.config/xoxo/requirements.txt` and run `uv tool install --managed-python --with-requirements ~/.config/xoxo/requirements.txt .`. After editing the file, run the same command again: uv keeps the list it installed, not the file's path. With pipx: `pipx inject xoxo requests rich`. `Result.parse()` needs `jc` (the extra `jc` of the package: `--with jc`), and `.yaml()` needs `pyyaml`.

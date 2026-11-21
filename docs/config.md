# Configuration

The interactive shell runs `$XDG_CONFIG_HOME/xoxo/rc.xo` (`~/.config/xoxo/rc.xo`)
before the first prompt. It is xoxo syntax in your namespace: what it defines is there
at the prompt. Settings are attributes of `config`.
[examples/rc.xo](../examples/rc.xo) is a commented rc file with all of them.

    from pathlib import Path
    from xoxo.config import config

    config.prompt = "> "
    config.history_path = Path("~/.xoxo_history").expanduser()
    config.highlight = True

## Settings

### The `config` fields [agent]

| Field | Type, default | What it does |
|---|---|---|
| `prompt` | `str` or function, `"xoxo$ "` | The prompt text; a function may use ANSI escapes. |
| `history_path` | `Path`, `$XDG_STATE_HOME/xoxo/history` | The history file. |
| `completion_timeout` | `float`, `2.0` | Seconds an external completer (carapace) may take. |
| `carapace` | `bool`, `True` | Arguments of commands from carapace, if installed. |
| `jedi` | `bool`, `True` | Python completion after calls, subscripts and literals. |
| `highlight` | `bool`, `True` | Color the line by mode and token kind. |
| `style` | `dict`, `{}` | Class name to prompt_toolkit style, over the defaults. |
| `prompt_toolkit` | `dict`, `{}` | Keyword arguments for prompt_toolkit's `PromptSession`. |
| `before_command` | `list`, `[]` | Functions `f(text)` called before each input. |
| `after_command` | `list`, `[]` | Functions `f(text, status, seconds)` called after it. |
| `atuin` | `bool`, `False` | Record each input in atuin; ^R is atuin's search. |
| `failglob` | `bool`, `True` | A glob with no match is an error (with braces: if none matches). |

The `bool` fields are also `shopt` names (below).

### `shopt` [PO-via-agent]

The boolean fields have a command form, bash's `shopt`, at the prompt or in a script:

    shopt -u failglob        # config.failglob = False
    shopt -s jedi carapace
    shopt                    # every one, `on` or `off`
    shopt -q highlight       # no output; status 0 when on
    shopt -p                 # `shopt -s …` lines, for an rc file

All of them take effect at once, except `atuin`: the prompt reads it once when it
starts, so `shopt` sets it in `rc.xo` only and refuses it later (status 1).

### Style classes [agent]

`config.style` overrides the default colors (ANSI color names, no backgrounds) of
these classes: `u.command`, `u.word`, `u.string`, `u.escape`, `u.variable`,
`u.operator`, `u.redirect`, `u.assign`, `p.keyword`, `p.builtin`, `p.number`,
`p.string`, `p.operator`, `p.name`, `p.variable`, `sigil`, `form`, `pipe`, `comment`
and `error`. A mode alone (`xoxo.u`, `xoxo.p`) tints all of its classes.

    config.style = {"u.command": "bold ansiblue", "comment": "italic ansibrightblack"}

### prompt_toolkit options [agent]

`config.prompt_toolkit` is passed to `PromptSession` over xoxo's own options.
`key_bindings` are added to xoxo's, after them, so yours win on the same key. The
equivalent of xonsh's `$COMPLETIONS_DISPLAY = "readline"` is:

    from prompt_toolkit.shortcuts import CompleteStyle
    config.prompt_toolkit = {"complete_style": CompleteStyle.READLINE_LIKE}

`MULTI_COLUMN` is xonsh's `multi`; the default `COLUMN` is a menu under the cursor.
Other examples: `{"mouse_support": True}`, `{"wrap_lines": False}`.

### Environment, aliases and other files [agent]

The rc file is the place for them. Aliases are xonsh's mapping and string aliases run
in xonsh syntax.

    $EDITOR = "micro"
    aliases["ll"] = "ls -la"
    source-bash ~/.profile.d/something.sh

`source FILE` runs a file in the session, in xoxo, xonsh, bash, zsh or sh by its
extension or `#!` line ([language.md](language.md#source-po)). For a virtualenv,
`source-bash .venv/bin/activate` (that file has neither, so `source` takes it for
xoxo), or `source .venv/bin/activate.xsh` when it has one (it also gives
`deactivate`).

### Libraries at the prompt

Imports come from xoxo's own environment. Install libraries with it:

    uv tool install --managed-python --with requests --with rich .

or list them, one per line, in `~/.config/xoxo/requirements.txt` and run
`uv tool install --managed-python --with-requirements ~/.config/xoxo/requirements.txt .`.
After editing the file, run the same command again: uv keeps the list it installed,
not the file's path.

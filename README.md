> ⚠️ This project is not stable and this README and the rest of the docs are a draft. Use at your own risk! ⚠️

xoxo is a shell language that mixes Unix shell syntax and Python. It is a Python package built on the xonsh runtime (process pipelines, environment, job control).

Typing a command should flow from left to right, without going back to what is already written. So there are two syntaxes, side by side and clearly delimited: a line is Unix by default (`ls -la | grep py`), and you switch to Python explicitly (`@ x = 1`), or by what the line plainly is (`print(x)`, `for …:`, `x = 1`). A completion that is predictable and fast comes with it.

xoxo takes the aim of xonsh, the power and cleanliness of Python without a loss of productivity at the prompt, and leaves its attempt to make the two syntaxes one. It owes much to xonsh and to Coconut (value pipes). It is not POSIX-compatible.

## A short session

Lines to type at the prompt, shown without it:

    ls -la | grep py              # Unix: pipes, quotes, $VAR, ~, globs
    x = 5                         # an assignment is Python
    @ print(x * 2)                # `@ ` forces Python, `$ ` forces Unix
    n = $(git rev-list --count HEAD) |> int
    echo "wip @(n + 1)"           # `@(…)` puts a Python value into a word
    r = ![false]                  # a Result: .returncode .out .err
    ls |> .splitlines() |> len    # value pipes
    for f in Path("src").rglob("*.py"): $ wc -l @(f)

## Install

#### Shortcut

If you have [mise]([mise](https://mise.jdx.dev/)), you can install xoxo with:

```shell
mise use -g uv atuin carapace starship 'pipy:git+https://github.com/nahoj/xoxo.git[python=3.14]'
wget -nc -O ~/.config/xoxo/rc.xo 'https://raw.githubusercontent.com/nahoj/xoxo/refs/heads/main/examples/rc.xo'
[ -d ~/.local/share/atuin ] || atuin setup
xoxo
```

#### Required
Python 3.13 or 3.14 and [uv](https://docs.astral.sh/uv/) on Linux or other Unix-like system. macOS: expected to run but untested. Native Windows not supported, WSL untested.

#### Recommended

xoxo's recommended setup uses:

- [Carapace](https://carapace.sh/) (completion of command arguments)
- [Atuin](https://atuin.sh/) (command history that can share your history between xoxo and other shells)
- [Starship](https://starship.rs/) (fancy prompt)

Given that these tools exist, only basic versions of the features they provide is built into xoxo.

If you have mise, you can install all three as follows.

```shell
mise use -g atuin carapace starship
atuin setup
```

#### xoxo itself

```shell
# Install from GitHub with
uv tool install --managed-python 'git+https://github.com/nahoj/xoxo'
# or
mise use -g 'pipx:git+https://github.com/nahoj/xoxo.git[python=3.14]'
# or from a local clone of the repo
uv tool install --managed-python -e .
```

(`--managed-python` / `[python=3.14]` keeps the shell's Python out of the system's, so a distribution upgrade cannot break it. xoxo brings its own xonsh (`xonsh==0.25.*`): do not install it into an existing xonsh environment; the two coexist, and xoxo does not read xonsh's rc files.)

Copy [examples/rc.xo](examples/rc.xo) into your `~/.config/xoxo/`. It contains

You can now run: `xoxo`

#### Editors

xoxo comes with a language server, [xoxo-lsp](docs/xoxo-lsp.md).

Libraries for imports at the prompt: [docs/config.md](docs/config.md).

    xoxo -c 'ls -la | grep py'     # one command line, then exit
    xoxo script.xo arg1 arg2       # a script
    echo 'echo hi' | xoxo          # a script on standard input
    xoxo --complete 'git ch'       # the completions of a text, as JSON

To use it as a terminal's shell, set the terminal emulator's command to `xoxo` (the system login shell is not supported yet).

## Documentation

- [docs/](docs/index.md): the language, the prompt, the keys, the configuration; each section says who decided what it describes.
- [docs/differences_from_bash.md](docs/differences_from_bash.md): every difference from bash, grouped by reason.
- [docs/differences_from_xonsh.g.md](docs/differences_from_xonsh.g.md), or the sortable [docs/differences_from_xonsh.g.html](docs/differences_from_xonsh.g.html): every difference from xonsh, with the reason.
- [examples/rc.xo](examples/rc.xo): a commented rc file.
- [docs/language_reference.md](docs/language_reference.md): the language's rules.
- [project/ARCHITECTURE.md](project/ARCHITECTURE.md), [project/TASKS.md](project/TASKS.md): the design and the build plan.
- [tests/e2e/README.md](tests/e2e/README.md): the checks to do by hand in a terminal.

> ⚠️ This project is not stable and this README and other docs are a draft. Use at your own risk! ⚠️

**xoxo** is a shell that offers both Unix shell syntax and Python. It is much inspired by [Xonsh](https://xon.sh/) with a
few key operators from [Coconut](https://coconut-lang.org/).

Typing a command should flow from left to right, without going back to what is already written. So there are two syntaxes, side by side and clearly delimited: a line is Unix by default (`ls -la | grep py`), and you switch to Python explicitly (`@ x = 1`), or by what the line plainly is (`print(x)`, `for …:`, `x = 1`). A completion that is predictable and fast comes with it.

xoxo takes the aim of Xonsh, the power and cleanliness of Python without a loss of productivity at the prompt, and leaves its attempt to make the two syntaxes one. It owes much to Xonsh and to Coconut (value pipes). It is not POSIX-compatible.

## What you can do with it

Learn more in the [docs/](https://nahoj.github.io/xoxo/index.html): the language, the prompt, differences from bash and Xonsh, etc.

```console
$ ls -la | grep py              # Run a Unix command: pipes, quotes, $VAR, ~, globs
-rw-rw-r--  1 nahoj nahoj   2247 Nov 23 21:08 pyproject.toml

$ @ from math import *          # Run Python after `@ `

$ print(sqrt(2))                # A method call doesn't need @
1.4142135623730951

$ for f in g"src/**/*.py":      # Nor does a Python statement starting with a keyword, actually.
      if $(basename @(f)).startswith('cli'):  # Did you notice the glob string
          $ wc -l @(f)          # And the Python inside Unix inside Python
152 src/xoxo/cli.py

$ # You can nest Python clauses on a single line (who would have thought of that?)
$ for f in g"src/**/*.py": if $(basename @(f)).startswith('cli'): $ wc -l @(f)
152 src/xoxo/cli.py

$ @ 2 |> sqrt |> print          # Pipe a Python value to a Python method!
1.4142135623730951              # You may recognize |> from F# or Coconut

$ ls |> .splitlines() |> len |$ cat >file_count  # Pipe Unix to Python to Unix

$ j = !(time -p sleep 10 |-e)   # A running Job, with an option to capture stderr
$ @ j.pid
1542831

$ r = j.wait()                  # A Result
$ @ print(r.err)
real 10.00
user 0.00
sys 0.00

$ @ r.returncode
0

$ # Use Shift+Enter to add to line that is already a complete command
$ for f in g"src/**/*.py": if $(basename @(f)).startswith('cli'): $ wc -l @(f) # Shift+Enter
                           else:
                               print("This if/else is called a fashion statement.")
  else: pass  # Gotcha: the non-indented `else` is connected to the `for`
# output not shown
```

## What xoxo is not

- The ultimate language, unifying the best of 14 worlds.
  - xoxo is 2 worlds, and easy ways to switch between them. That's it.
- POSIX-compatible or fully anything-compatible.
- Blazingly fast and written in Rust.
  - But completion is tested for speed. However, execution speed is not a focus.
- a proper functional language intended for high-flying-order algorithmics (check out [Coconut](https://coconut-lang.org/) for one)
- pronounced [ǃoǃo]
  - unless you want to. You can pronounce it in any way you like.
- big and professional like gnu bash.

## Quick start

To install a full-featured xoxo using [mise](https://mise.jdx.dev/):

```shell
mise use -g uv atuin carapace starship 'aqua:fish-shell/fish-shell' \
    'pipx:git+https://github.com/nahoj/xoxo.git@main[python=3.14]'
fish -c fish_update_completions >/dev/null && carapace --clear-cache &
[ -d ~/.config/atuin ] || atuin setup
xoxo
```

To run a minimal xoxo without installing it, use one of:

```shell
uvx 'git+https://github.com/nahoj/xoxo'
```
```shell
mise x 'pipx:git+https://github.com/nahoj/xoxo.git' -- xoxo
```

or from a local clone of this repository:

```shell
uv sync
uv run xoxo
```

## Installation details

#### Required

- Python 3.13 or 3.14 with [uv](https://docs.astral.sh/uv/) (recommended, or other Python package installer)
- Linux or other Unix-like system. macOS and WSL are expected to run but untested. Native Windows is not supported at this point.

#### Recommended

xoxo's recommended setup uses:

- [Carapace](https://carapace.sh/) (completion of command arguments) + [fish](https://fishshell.com/#platform_tabs) (extends Carapace's command catalog)
  - <sub>Yes, this is the second other shell that xoxo uses for what it does best. And you haven't seen `source-foreign`.</sub>
- [Atuin](https://atuin.sh/) (command history that can share your history between xoxo and other shells)
- [Starship](https://starship.rs/) (fancy prompt)

Given that these tools exist, only basic versions of the features they provide is built into xoxo itself.

If you have mise, you can install them as follows.

```shell
mise use -g atuin carapace starship 'aqua:fish-shell/fish-shell'
fish -c fish_update_completions && carapace --clear-cache
atuin setup
```

#### xoxo itself

```shell
# Install from GitHub with
uv tool install --managed-python 'git+https://github.com/nahoj/xoxo'
# or
mise use -g 'pipx:git+https://github.com/nahoj/xoxo.git@main[python=3.14]'
# or from a local clone of the repo
uv tool install --managed-python -e .
```

You can now run: `xoxo`.

> [!NOTE]
> You can install xoxo with any Python package installer, such as `pipx install -e .`. However, pip/pipx rely on the system Python, so a distribution upgrade that replaces the installed Python can break your xoxo install. If you use xoxo as your main shell, using uv with `--managed-python` or mise with `[python=3.14]` is safer.

#### Using xoxo as primary shell

> [!WARNING]
> Using xoxo as a **system login** shell is untested and not supported. However, you can:

- Configure any terminal-emulator app to run xoxo.
- Set your SSH client to run xoxo installed on a remote host (via the host's login shell):
  ```ssh-config
  Host xoxo.powered.host
      RemoteCommand /home/me/.local/bin/xoxo
      RequestTTY yes
  ```
- On a physical terminal / TTY, log in and run `xoxo`.

#### Using Python libraries in xoxo

See [docs/config.md#libraries-at-the-prompt](https://nahoj.github.io/xoxo/config.html#libraries-at-the-prompt).

> [!NOTE]
> xoxo brings its own Xonsh (0.25 and [fixes](https://github.com/nahoj/xonsh/commits/xoxo_patches_rolling_rebase) not released yet): do not install it into an existing Xonsh environment; the two coexist, and xoxo does not read Xonsh's rc files.)

#### CLI usage

```shell
xoxo -c 'ls -la | grep py'     # one command line, then exit
xoxo script.xo arg1 arg2       # a script
echo 'echo hi' | xoxo          # a script on standard input
xoxo --complete 'git ch'       # the completions of a text, as JSON
```

#### Editors

- [JetBrains plugin](https://plugins.jetbrains.com/plugin/31595-xonsh-xoxo-coconut)
- See [docs/editors/](https://nahoj.github.io/xoxo/#in-your-editor) for instructions to add support for xoxo in other IDEs.

#### Upgrade

- Installed with `uv` → `uv tool update [xoxo|--all]`
- Installed with `mise` → ⚠️ `mise up` doesn't update a tool installed with `pipx:git+...`, so you have to run the install command again to upgrade:
  ```shell
  mise install -f 'pipx:git+https://github.com/nahoj/xoxo.git[python=3.14]'
  ```

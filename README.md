> ⚠️ This project is not stable and this README and other docs are a draft. Use at your own risk! ⚠️

**xoxo** is an experimental shell that mixes Unix commands and Python. A line is a command, as in bash (`ls -la | grep py`), unless it plainly is Python (`for …:`, `x = 1`, `print(x)`) or starts with `@ `. Commands and Python chain from left to right, so you rarely go back to what is already typed.

It is a rework of [Xonsh](https://xon.sh/), whose runtime it uses, with a few operators from [Coconut](https://coconut-lang.org/).

![A xoxo session: a Python loop renames photos with mv, deletes the merged git branches, then filters a JSON log into a table of slow requests](docs/assets/demo.gif)

Learn more in the [docs](https://nahoj.github.io/xoxo/index.html): the language, the prompt, the differences from bash and Xonsh, etc.

## A few examples

Commands are written as in bash:

```console
$ jq .status logs/access.jsonl | sort | uniq -c
      2 200
      1 404
      1 500
$ git diff --quiet && echo clean
clean
$ (cd photos && ls)
beach.jpeg  cat.jpeg  sunset.jpeg
```

Who commits most? Python takes over where `uniq -c | sort -rn` would:

```console
$ from collections import Counter
$ git log --format=%an |> .splitlines() |> Counter |> .most_common(3)
 Alice   2
 Carol   1
 Bob     1
```

A command can be a Python condition, after `$ `:

```console
$ if $ git diff --quiet: print("no unstaged changes")
no unstaged changes
```

Python data goes to a command with `|$`:

```console
$ import json
$ rows = $(jq -s . logs/access.jsonl) |> json.loads
$ @ [r for r in rows if r["status"] >= 500] |$ jq -r .path
/search
```

Run the tests in the background while linting:

```console
$ tests = !(make test)
$ make lint
$ if not tests.wait(): print("tests failed")
tests failed
```

## If you know Xonsh

- The mode of a text is read from left to right, never from what is defined; `$ ` and `@ ` switch it without a closing bracket.
- There are value pipes (`|>`, `<|`, `|$`), and blocks fit on one line.
- `![…]` gives a `Result`, `!(…)` a `Job`; there is no `@thread` or `@unthread`.
- Commands are closer to bash and zsh: `NAME=v cmd`, `{a,b}`, `${X:-y}`, `<(…)`, glob qualifiers, `\ `.
- `NAME` in Python and `$NAME` in a command are the same variable.
- A function's exported locals (`local -x NAME = …`) reach the functions and commands it calls, and end with it.
- Subshells `( … )` and `$(…)` (experimental): a `cd`, a variable or an alias set inside does not leak out.

More in [Coming from Xonsh](https://nahoj.github.io/xoxo/language/coming_from_xonsh.html) and [all the differences](https://nahoj.github.io/xoxo/language/differences_from_xonsh.g.html).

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

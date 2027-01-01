# Coming from Xonsh

## What stays

xoxo runs on Xonsh's runtime: the environment, aliases, `cd`, `source-bash`, job control, `$(…)`, `@(…)`. What changes is the syntax in front, the prompt and the completion. xoxo is installed apart from your Xonsh, and does not read Xonsh's rc files.

## Habit traps

- `x` to show a value
  - xoxo: `@ x` (`x` alone runs the command `x`)
- `ls` in a block
  - xoxo: `$ ls`
- `!(cmd).out`
  - xoxo: `![cmd |-o].out` (`![…]` captures only what its flags ask)
- `$FOO='bar' cmd`
  - xoxo: `FOO=bar cmd`
- `cmd e> err.txt`
  - xoxo: `cmd 2> err.txt` (redirections are bash's)
- `@json cmd`
  - xoxo: `![cmd |-o].json()`, and so for `.lines()`, `.paths()`, etc. (there are no decorator aliases)

## What is new to use

[Value pipes](tour.md#value-pipes), from a command to Python:

```xoxo
git log --format=%an |> .splitlines() |> set |> sorted    # the authors, once each
```

[One-line blocks](tour.md#one-line-blocks):

```xoxo
for f in gp"*.log": if not f.stat().st_size: $ rm @f
```

[One variable](tour.md#variables) for `NAME` in Python and `$NAME` in a command:

```xoxo
n = 3; $ echo $n          # prints 3
```

[Subshells](tour.md#subshells-and-groups):

```xoxo
(cd src && make); pwd     # the `cd` did not leave the parentheses
```

## Survival kit: running Xonsh code

```xoxo
source-xonsh file.xsh  # An alias to Xonsh's native `source` command
source file.xsh        # Detects file type
@.imp.xonsh.built_ins.XSH.builtins.evalx("$HOME")
from xonsh.built_ins import XSH
XSH.builtins.execx("aliases['ll'] = 'ls -la'")
```

- `source-xonsh ~/.xonshrc` brings the aliases, functions and variables of an rc file. The settings of Xonsh's own prompt (`$PROMPT`, …) have no effect.
- A name that `execx` assigns is lost at its end, unless it is called with `glbs=globals()`.
- A tool gives a Xonsh init script: write it to a file and `source-xonsh` it, as the default [`rc.xo`](../../src/xoxo/data/rc.xo) does for atuin.

## More

- [Differences from Xonsh](differences_from_xonsh.g.md): all of them.
- [Language Tour](tour.md)
- [Configuration](../config.md): `config` and `rc.xo`.

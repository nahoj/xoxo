Welcome to xoxo documentation!

### Start Here

- [README](https://github.com/nahoj/xoxo): a few examples, and how to install xoxo
- [Language Tour](language/tour.md): the two modes, commands, globs, capturing, chains, failures, blocks.
- [Coming from Xonsh](language/coming_from_xonsh.md): what stays, what to unlearn, how to run Xonsh code.

### Learn More

- [Builtin Unix Commands](builtin_unix_commands.md): every command built into xoxo, A to Z, including ones provided by Xonsh, and some notes on known commands that are *not* builtins.
- [Python API](python_api.g.md): the classes that xoxo's Python code meets.
- [Configuration](config.md): `config` setting and the init file `rc.xo` (see the default one [../src/xoxo/data/rc.xo](https://github.com/nahoj/xoxo/blob/main/src/xoxo/data/rc.xo)).
- [Language Reference](language/reference.md): the language's exact rules.
  - [Words](language/words.md): the parts of a U command word and their expansion.
  - [Differences From Bash and Zsh](language/differences_from_bash_and_zsh.md)
  - [Differences From Xonsh](language/differences_from_xonsh.g.md)
- ([Python Builtins](python_builtins.md): draft.)

### The Interactive Shell

- [Interactive Shell Tour](interactive.md): the prompt, history and atuin, completion, highlighting, jobs.
  - [Keys](keys.md): every key xoxo binds, in one table.

### In Your Editor

xoxo ships with a language server, [xoxo-lsp](xoxo-lsp.md). Read how you can add support for xoxo in:

- JetBrains IDEs (PyCharm, etc.): use the [Xonsh, xoxo, Coconut](https://plugins.jetbrains.com/plugin/31595-xonsh-xoxo-coconut) plugin.
- [Kate](editors/kate.md) and KWrite
- [micro](editors/micro.md)
- [Sublime Text](editors/sublime.md)
- [vim-style editors](editors/vim-like.md) (untested): Helix, Neovim
- [VS Code-based editors](editors/vscode.md) (untested): VSCodium, Cursor, Antigravity, etc.

### Technical

- [Architecture](technical/architecture.md)
- [Glossary](technical/glossary.md): the words xoxo's docs, code and tests use.
- [Performance](technical/performance.md): xoxo against bash, zsh and nushell, and when Python makes it faster.

#### Code and Tests to Read

- [src/xoxo/runtime/semantics.py](https://github.com/nahoj/xoxo/tree/main/src/xoxo/runtime/semantics.py): what each form does, in plain Python.
- [tests/cases/](https://github.com/nahoj/xoxo/tree/main/tests/cases/): xoxo text with its output, exit status or Python lowering (format: [tests/xocases.py](https://github.com/nahoj/xoxo/tree/main/tests/xocases.py)).
- [src/xoxo/compiler/lower_u.py](https://github.com/nahoj/xoxo/tree/main/src/xoxo/compiler/lower_u.py): how U statements become Python.

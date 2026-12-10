Welcome to xoxo documentation

### Start Here

- [README](../README.md): a few examples, and how to install xoxo
- [Language Tour](language_tour.md): the two modes, commands, globs, capturing, chains, failures, blocks.

### Learn More

- [Differences From Bash](differences_from_bash_and_zsh.md): what differs from bash and zsh, and why.
- [Differences From Xonsh](differences_from_xonsh.g.md): what differs from xonsh, and why.
- [Builtin Unix Commands](builtin_unix_commands.md): every bash builtin, A to Z, and what xoxo does with it; the xonsh names that should not be reachable.
- [Configuration](config.md): `rc.xo` (see [the default one](../src/xoxo/data/rc.xo)) and every `config` setting.
- [Language Reference](language_reference.md): the language's exact rules.
- ([Python Builtins](python_builtins.md): draft.)

### The Interactive Shell

- [Interactive Shell Tour](interactive.md): the prompt, history and atuin, completion, highlighting, jobs.
- [Keys](keys.md): every key xoxo binds, in one table.

### In Your Editor

xoxo ships with a language server, [xoxo-lsp](xoxo-lsp.md). Read how you can add support for xoxo in:

- [JetBrains IDEs](editors/jetbrains.md): PyCharm, etc.
- [Kate](editors/kate.md) and KWrite
- [micro](editors/micro.md)
- [Sublime Text](editors/sublime.md)
- [vim-style editors](editors/vim-like.md) (untested): Helix, Neovim
- [VS Code-based editors](editors/vscode.md) (untested): VSCodium, Cursor, Antigravity, etc.

### Technical

- [Architecture](technical/architecture.md)
- [Glossary](technical/glossary.md): the words xoxo's docs, code and tests use.

#### Code and Tests to Read

- [`runtime/semantics.py`](../src/xoxo/runtime/semantics.py): what each form does, in plain Python.
- [`tests/cases/`](../tests/cases/): xoxo text with its output, exit status or Python lowering (format: [`tests/xocases.py`](../tests/xocases.py)).
- [`compiler/lower_u.py`](../src/xoxo/compiler/lower_u.py): how U statements become Python.
- [`compiler/abi.py`](../src/xoxo/compiler/abi.py): the names that generated code calls.

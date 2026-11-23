# xoxo documentation

- [language.md](language.md): the two modes, commands, globs, capturing, chains, failures, blocks.
- [interactive.md](interactive.md): the prompt, history and atuin, completion, highlighting, jobs.
- [keys.md](keys.md): every key xoxo binds, in one table.
- [config.md](config.md): the rc file and every `config` setting.
- [xoxo-lsp.md](xoxo-lsp.md): `xoxo-lsp`, the language server: colors, errors and completion in JetBrains IDEs, Neovim, Helix.
- [differences_from_xonsh.g.md](differences_from_xonsh.g.md): what differs from xonsh, and why ([sortable page](differences_from_xonsh.g.html)).
- [differences_from_bash.md](differences_from_bash.md): what differs from bash, and why.
- [builtin_unix_commands.md](builtin_unix_commands.md): every bash builtin, A to Z, and what xoxo does with it; the xonsh names that should not be reachable.
- [python_builtins.md](python_builtins.md): WIP.
- [../project/SPEC.md](../project/SPEC.md): the language's rules; [../examples/rc.xo](../examples/rc.xo): a commented rc file.

## Tags

A section whose heading ends with a tag says who decided what it describes. No tag means the behaviour is prompt_toolkit's or xonsh's, kept, or a detail.

- `[PO]`: you wrote or chose it.
- `[PO-via-agent]`: an agent proposed it and you said yes or chose among options.
- `[agent]`: an agent decided; you have not confirmed it.
- `[open]`: waits for you; the text gives the interim and the decision's number in `ARCHITECTURE.md` section 17.
- `[provisional]`: your choice for now, which you may revisit; `--pending` does not list it.

To approve a section, change its tag to `[PO]`; to amend it, edit the text. An agent then carries the change to `SPEC.md`, section 17 and the code.

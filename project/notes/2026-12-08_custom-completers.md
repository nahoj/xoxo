# Custom completers per command (T36.11): study

The PO's wish: define a completer for a command, as xonsh allows. Several ways, each user-visible: the PO picks (T36.11).

## What xonsh has

- **`completer add NAME FUNC [POS]`** over `XSH.completers`, an ordered chain. A contextual function (`@contextual_command_completer_for("cmd")`) gets xonsh's `CommandContext` (`args`, `arg_index`, `prefix`, quotes, …) and returns a set of `str`/`RichCompletion` (`prefix_len`, `display`, `description`, `append_space`, …), or `(set, prefix_len)`, or None; an exclusive completer stops the chain, `StopIteration` stops it with nothing.
- **`xompletions`**: a module `xompletions.<cmd>` (or one in `$XONSH_COMPLETER_DIRS`) with `xonsh_complete(ctx: CommandContext)`, loaded lazily by command name; `complete_xompletions.wrap(regex, module)` maps variants (`pip3` → `pip`).

## What xoxo has

One provider per context, chosen from the text (`completion.routes`): an argument goes to `BUILTIN_SPECS` (`cd`, `pushd`), else carapace for the commands it knows, else paths. An alias's arguments are routed by what it expands to. Candidates are whole words, unquoted; the engine filters by prefix (smart case), ranks, quotes and places them. xonsh's chain is not used (ARCHITECTURE.md, Principles, 4), and `completer` is not available (`differences_from_xonsh.toml`). The language server runs no rc file (decision 127), so a user completer would be the REPL's only.

## Options

**(a) xoxo's own, in `config`.** `config.completers["mytool"] = f`, `f(args: list[str], prefix: str)` returns an iterable of words, or `(word, description)` pairs, or None (then the usual route: carapace, paths). It wins over `BUILTIN_SPECS` and carapace; an alias reaches its target's completer. The engine filters, ranks and quotes as for carapace. It runs on the completion thread; an exception or a late answer (`config.completion_timeout`) is a marker. About one session: `routes.arg_route`, a provider, `config.py`, `rc.xo`, `interactive.md`, rows.
- For: the smallest API that does the job; Python; the place users already configure (`config.before_command`, …); no new concept in the language.
- Against: xonsh users' completers must be rewritten (usually a few lines: the body stays, the signature changes).

**(b) xonsh's protocol.** `@contextual_command_completer_for` functions and `xompletions` modules work as in xonsh: xoxo builds a `CommandContext` from its context (in the interpreter layer: `completion` does not import xonsh) and reads `RichCompletion`. Registration through `completer add` (restored) or a `config` entry.
- For: the precedent of function aliases (decision 137 keeps xonsh's protocol); xonsh's own `xompletions` (`pip`, `gh`, …) and xontribs' completers would work.
- Against: a larger surface (`prefix_len`, exclusive or not, `StopIteration`, `arg_index` counted with xonsh's tokenizer), xonsh's semantics inside xoxo's engine; more code and compat rows.

**(c) No Python API: carapace specs.** carapace completes a command from a YAML file in `~/.config/carapace/specs/` (per carapace's docs; not tried here), with dynamic values through shell commands. xoxo already routes to carapace for the commands it lists, so a spec would work today: a paragraph in `interactive.md`.
- For: no code; the same spec serves every shell carapace serves, and the editor too.
- Against: needs carapace; YAML; Python values (the session's names) are out of reach.

## Recommendation

(a), with (c) documented beside it. (b) only if the PO wants xonsh's existing completers to run unchanged.

Question for the PO (T36.11): (a), (b), or (c) only? Also: does a user completer replace carapace for that command, or come before it only when it returns something (the None fallback above)?

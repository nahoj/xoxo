# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Planned your five "To do" lines as T29.1–T29.9 (TASKS.md, "Small features and polish"). 4 new decisions: 160, 161, 162, 163.

Three polish candidates got no task: `@if a:` (hint since T11.4) and the 8-space indent (fixed in T11.1) were already done; `$x{a,b}` stays as built (zsh's order, documented).

`set -x` is `trace on` as asked, but xonsh's tracer is weak at the prompt and under `-c`: new backlog item "`trace` (and `set -x`) outside a file".

T29.1–T29.8 done; T29.9 (the `$[…]` docs) is next. Deviations:
- T29.1: `-o` followed by a word starting with `-` or `+` lists, as bash; `set -x` traces from the next line on, `set +x` itself is traced.
- T29.2: the right prompt is empty when `config.right_prompt` is `""`, then `config.prompt_toolkit["rprompt"]` still applies. Your rc has no `config.right_prompt` yet: add the Starship line from `examples/rc.xo`.
- T29.3: the brace-word check comes before `ast.parse` (`{a,b}` parses as a set).
- T29.5: with `$XONSH_DEBUG` on, the alias name is xonsh's repr again.
- T29.6: `start_session` keeps its `rc` parameter; only the REPL passes `rc=False` and calls `startup.run_rc`.
- T29.7: `invalidation_hash` holds a generation counter; a word touched by another word piece (`gti\ b`, `'a'gti`) is not checked. Under heavy load the warm-up took over 25 s and nothing was red yet.
- T29.8: `ResultForm` has a field `uncaptured` (no sibling node); `SQUARE_OPENERS` in `syntax/tokens.py` names the openers closed by `]`.

## What I need from you

- Decision 163: `$[…]` never raises, like `![…]`. Or should it raise in a script as `$ L` does?

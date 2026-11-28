# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Planned your five "To do" lines as T29.1–T29.9 (TASKS.md, "Small features and polish"). 4 new decisions: 160, 161, 162, 163.

Polish candidates: three got no task. `@if a:` (hint since T11.4) and the 8-space indent (fixed in T11.1) were already done. `$x{a,b}` stays as built (zsh's order, documented).

`set -x` is `trace on` as asked, but xonsh's tracer is weak at the prompt and under `-c`: new backlog item "`trace` (and `set -x`) outside a file".

T29.1–T29.7 done. T29.1 deviations: `-o` followed by a word starting with `-` or `+` lists, as bash (the word is an option, not a name); `set -x` traces from the next line on (xonsh's tracer), `set +x` itself is traced.

T29.2: the right prompt is empty when `config.right_prompt` is `""`, then `config.prompt_toolkit["rprompt"]` still applies. Your rc has no `config.right_prompt` yet: add the Starship line from `examples/rc.xo`.

T29.3: the brace-word check comes before `ast.parse` (`{a,b}` parses as a set, and the task's own row wants the hint). T29.5: with `$XONSH_DEBUG` on, the alias name is xonsh's repr again.

T29.6: `start_session` keeps its `rc` parameter (`complete.py` and the tests pass it); only the REPL now passes `rc=False` and calls `startup.run_rc` itself.

T29.7: `invalidation_hash` holds a generation counter, not `id` of the snapshot (an `id` can be reused once the old set is freed); `Repl` keeps the old set object when the names did not change. A word touched by another word piece (`gti\ b`, `'a'gti`) is not checked either. Under a heavy load (a full test run beside) the warm-up took over 25 s and nothing was red yet; quiet, it is a second.

## What I need from you

- Decision 163: `$[…]` never raises, like `![…]`. Or should it raise in a script as `$ L` does?

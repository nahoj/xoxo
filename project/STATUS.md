# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Planned your five "To do" lines as T29.1–T29.9 (TASKS.md, "Small features and polish"). 4 new decisions: 160, 161, 162, 163.

Polish candidates: three got no task. `@if a:` (hint since T11.4) and the 8-space indent (fixed in T11.1) were already done. `$x{a,b}` stays as built (zsh's order, documented).

`set -x` is `trace on` as asked, but xonsh's tracer is weak at the prompt and under `-c`: new backlog item "`trace` (and `set -x`) outside a file".

T29.1 done. Deviations: `-o` followed by a word starting with `-` or `+` lists, as bash (the word is an option, not a name); `set -x` traces from the next line on (xonsh's tracer), `set +x` itself is traced.

ARCHITECTURE.md (Signals) and `cli._repl` disagree on when SIGINT is caught at the REPL's start: T29.6 makes the code follow ARCHITECTURE.md.

## What I need from you

- Decision 163: `$[…]` never raises, like `![…]`. Or should it raise in a script as `$ L` does?

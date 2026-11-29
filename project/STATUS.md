# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

T29.1–T29.9 done, reviewed and fixed (R1 done: `start_session` runs no rc). Next: the checker closes the unit (task texts are still in TASKS.md). 4 new decisions this milestone: 160, 161, 162, 163.

Deviations kept:
- T29.1: `set -o` followed by a word starting with `-` or `+` lists, as bash; `set -x` traces from the next line on, `set +x` itself is traced. `set -x` at the prompt and under `-c` is weak: backlog, "`trace` (and `set -x`) outside a file".
- T29.2: your rc has no `config.right_prompt` yet: add the Starship line from `examples/rc.xo`.
- T29.7: a command word touched by another word piece (`gti\ b`, `'a'gti`) is not checked.

Moved to the backlog: "A destination in a pipelined function alias" (a redirected group, and `$[…]`, in a function alias run in a pipeline thread race with it; pre-existing, found trying `$[…]`).

## What I need from you

- Decision 163: `$[…]` never raises, like `![…]`. Or should it raise in a script as `$ L` does?

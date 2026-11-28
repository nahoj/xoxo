# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Capture flags at the end of the form (`$(cmd |-e)`, decision 158): T28.1 (syntax, completion, tests) and T28.2 (docs, differences, backlog line, e2e README) are done, no deviation. Next: review of M28. 1 new decision: 158.

## What I need from you

- Decision 158: `$(ls | -e)` with a blank after `|`: (a) the flags too (built), or (b) only the glued `|-e`, the blank form running a command `-e`?

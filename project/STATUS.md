# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

Capture flags at the end of the form (`$(cmd |-e)`, decision 158): T28.1 (scanner, parser, completion, tests) is done, no deviation. T28.2 (docs, differences, backlog line) is next: until then the docs still spell the old form. 1 new decision: 158.

## What I need from you

- Decision 158: `$(ls | -e)` with a blank after `|`: (a) the flags too (built), or (b) only the glued `|-e`, the blank form running a command `-e`?

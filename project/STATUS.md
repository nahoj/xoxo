# Where we are  (<= 20 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M28 done, reviewed and closed: capture flags at the end of the form (`$(cmd |-e)`, `![… |-oe]`, `!(… |-o)`), decision 158. No deviation. 1 new decision: 158.

- The old spelling `$(-e …)` is now an error with a hint: an rc file or script of yours that uses it fails until respelled.
- Review: a `-e` on the line after a `|` (`$(ls |⏎-e)`) is a command, not the flags; the reference and decision 158 now say "after a `|` on the same line", with a scanner row.

## What I need from you

- Decision 158: `$(ls | -e)` with a blank after `|`: (a) the flags too (built), or (b) only the glued `|-e`, the blank form running a command `-e`?

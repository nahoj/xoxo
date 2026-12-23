# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M71 is built, to be reviewed; M72 is not. Next: M71's review, then M72 (T72.1–T72.10; T72.10 before T72.5). Nothing waits for you.

- **Question** (M71, Design): after `@ ` or `import `, does the prompt's first character stay `$`, as in your six examples (built), or become `@`, as in your sentence?
- Your performance question: no flicker, and at most 0.2 ms per keystroke. A function of yours called at each keystroke would also work, but at 1 to 12 ms, and Starship is too slow for it (M71, Design; decision 211).
- Choices you may want to change:
  - the default prompt becomes `xoxo$$ `; a Starship prompt shows the two characters only if you add them to `config.prompt` (docs/interactive.md, Mode marks).
  - `$ @ x` still does not switch to Python: that touches the tokens and the parser (M71, Left out).
  - a background `( … ) &` reads `/dev/null`, not the terminal (T72.5).
  - `set -x` at the prompt stays on until `set +x` (T72.8).
- Found while planning: under load, a failed command in a stage or a redirected job sometimes reads as a success, `$?` 0. Cause found, fix tried: T72.10.

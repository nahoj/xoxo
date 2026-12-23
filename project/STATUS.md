# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M71 (prompt marks) and M72 (ten items of the backlog) are done and reviewed. Nothing is planned.

- **Question** (M71): after `@ ` or `import `, does the prompt's first character stay `$`, as in your six examples (built), or become `@`, as in your sentence?
- Your performance question: no flicker found (not seen in a real terminal), and at most 0.2 ms per keystroke. A function of yours called at each keystroke would cost 1 to 12 ms, and Starship is too slow for it (decision 211).
- Choices you may want to change:
  - the default prompt becomes `xoxo$$ `; a Starship prompt shows the two characters only if you add them to `config.prompt` (docs/interactive.md, Mode marks).
  - `$ @ x` still does not switch to Python: moved to backlog/agent-proposed.md, Language.
  - a background `( … ) &` reads `/dev/null`, not the terminal; a file that is its stdout or stderr is switched to append, for the shell too (reference.md, Background).
  - `set -x` at the prompt stays on until `set +x`, also after a subshell; its trace goes to stdout, so `$( )` can capture it. Files are not traced, so your prompt functions in rc.xo are not either.
- Found, all there before and in backlog/agent-proposed.md, Polish: ^Z does not stop a command such as `sleep 30`; `source-xoxo FILE &` does nothing; `xoxo -c` can abort when it ends while a `( … ) &` still writes.

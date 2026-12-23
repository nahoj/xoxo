# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

M71 (prompt marks) is done and reviewed. M72: all done, not reviewed (next). Nothing waits for you.

- **Question** (M71): after `@ ` or `import `, does the prompt's first character stay `$`, as in your six examples (built), or become `@`, as in your sentence?
- Your performance question: no flicker found (not seen in a real terminal), and at most 0.2 ms per keystroke. A function of yours called at each keystroke would cost 1 to 12 ms, and Starship is too slow for it (decision 211).
- Choices you may want to change:
  - the default prompt becomes `xoxo$$ `; a Starship prompt shows the two characters only if you add them to `config.prompt` (docs/interactive.md, Mode marks).
  - `$ @ x` still does not switch to Python: moved to backlog/agent-proposed.md, Language.
  - a background `( … ) &` reads `/dev/null`, not the terminal; a file that is its stdout or stderr is switched to append, for the shell too; a socket is not kept (`streams.job_streams`, reference.md, Background).
  - `set -x` at the prompt stays on until `set +x`, also after a subshell; its trace goes to stdout, so `$( )` can capture it (backlog/agent-proposed.md, Polish).
- Found: ^Z does not stop a command such as `sleep 30` (backlog/agent-proposed.md, Polish). T72.4's `jobs` after a stop was checked with a SIGTSTP from outside.
- **A test still fails here**, on 3.14 and 3.13: `test_rule1.py`, a scanner bug on `![:[]]` that hypothesis replays without `--hypothesis-seed`; not in T72.9 (backlog/agent-proposed.md, Polish).
- T72.1's "the same in `${ … }`" is read as the rows run inside it (`exit` in its own body ends the shell). T72.2's part key also holds `statement_seen`, for the `@@` rule.

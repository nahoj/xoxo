# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- M77 (Python API page, README, coming from Xonsh) is planned from the first three notes of TASKS.md. Nothing in it waits for the PO. The later notes are still under "To plan".
- **Choices** (M77's design): the API page comes from the docstrings by a script of ours, not pdoc or Sphinx, and starts with `Result`, `Job`, `CommandError` and `@.`; "Coming from Xonsh" is a page of its own, and the differences page is retitled "Differences from Xonsh".
- **Question** (blocks nothing): should `from xoxo import …` give `ExpansionError` too? Options in `backlog/agent-proposed.md`, "Errors importable from `xoxo`".
- **Question** (M76, blocks nothing): does a lambda that is a stage end at the next value pipe (what is built), or take the rest of the chain, as in Coconut? Decision 39 has the options.
- **From M76, beyond its tasks**: value pipes in an f-string field (`f"{xs |> len}"`) were a syntax error unless the field held another xoxo form; fixed.
- **From M76, choices**: `|> .name` stays next to the lambdas (decision 147); `|> => _.upper()` needs no parentheses, as in Coconut.
- **Moved to the backlog in M76** (`backlog/agent-proposed.md`, Polish candidates): Tab after `@ a + b |> .` offers `b`'s attributes; `(yield x |> f)` is a syntax error.

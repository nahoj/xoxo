# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- M76 (arrow lambdas, `it` removed) is closed. The run of 2026-12-28 stops here, as the PO asked: the notes under "To plan" in TASKS.md are neither planned nor done; a later run plans them, then does them.
- **Beyond the tasks**: value pipes in an f-string field (`f"{xs |> len}"`) were a syntax error unless the field held another xoxo form; fixed.
- **Moved to the backlog** (`backlog/agent-proposed.md`, Polish candidates; both older than M76): Tab after `@ a + b |> .` offers `b`'s attributes; `(yield x |> f)` is a syntax error.
- **Choices**: `|> .name` stays next to the lambdas (decision 147); `|> => _.upper()` needs no parentheses, as in Coconut.
- **Question** (blocks nothing): does a lambda that is a stage end at the next value pipe (what is built), or take the rest of the chain, as in Coconut? Decision 39 has the options.

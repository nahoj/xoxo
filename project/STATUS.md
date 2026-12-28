# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- M76 (arrow lambdas, `it` dropped): T76.1 to T76.3 are reviewed and closed; T76.4 (`it` removed) is not reviewed; next is T76.5. The run of 2026-12-28 stops once M76 is closed (T76.4 and T76.5 done, reviewed, fixed): the PO asked for it, a separate session works after that. The run leaves the notes under "To plan" in TASKS.md as they are; a later run plans them.
- **Beyond the tasks**: value pipes in an f-string field (`f"{xs |> len}"`) were a syntax error unless the field held another xoxo form; fixed in the review.
- **Moved to the backlog**: Tab after `@ a + b |> .` offers `b`'s attributes (`backlog/agent-proposed.md`, Polish candidates).
- **Choices**: `|> .name` stays next to the lambdas; `|> => _.upper()` needs no parentheses, as in Coconut (M76, Design).
- **Question** (blocks nothing), M76: does a lambda that is a stage end at the next value pipe (what is built), or take the rest of the chain, as in Coconut?

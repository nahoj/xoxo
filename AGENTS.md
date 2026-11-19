xoxo is a shell that mixes Unix shell syntax and Python.

## Key documents, depending on your task

- `NOTES/INTENT.md`: motivation for this project (user-written, ~2k lines, ~35 lines).
- `SPEC.md`: the language (agent-written, 30k chars, >800 lines)
- `ARCHITECTURE.md`: (agent-written, >100k chars, >500 lines)
- `TASKS.md`: milestones and tasks (agent-written)
- `XONSH.md`: every user-visible difference from xonsh, with the reason (generated from `docs/xonsh.toml`, do not edit). Update `docs/xonsh.toml` when a change to the spec touches a row, then run `uv run python tools/gen_docs.py` (it also writes `docs/xonsh.html`).
- `docs/`: the user's documentation, small pages whose sections are tagged by who decided them (`[author]`, `[author-via-agent]`, `[agent]`, `[open]`). `uv run python tools/gen_docs.py --pending` lists what waits for the author.
- `NOTES/STATUS.md` (agent-written): at most 30 lines, rewritten, never appended.
- `examples/rc.xo`: commented example rc file. Update it when `src/xoxo/config.py` or what an rc file can do changes.

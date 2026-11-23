xoxo is a shell that mixes Unix shell syntax and Python.

## Key documents, depending on your task

- `project/notes`: motivation for this project (user-written, ~2k lines, ~35 lines).
- `project/SPEC.md`: the language (agent-written, 30k chars, >800 lines)
- `project/ARCHITECTURE.md`: (agent-written, >100k chars, >500 lines)
- `project/TASKS.md`: milestones and tasks (agent-written)
- `project/skills/`: short, deliberately incomplete notes by kind of work (testing, perf, syntax/compiler, runtime, hands-on, review), kept from the milestone reviews. Read the ones that match your task.
- `docs/differences_from_xonsh.toml`: every user-visible difference from xonsh, with the reason. Update it when a change to the spec touches a row, then run `uv run python tools/gen_docs.py` (it writes `docs/differences_from_xonsh.g.md` and `docs/differences_from_xonsh.g.html`, which are generated: do not edit).
- `docs/`: the user's documentation, small pages whose sections are tagged by who decided them (`[PO]`, `[PO-via-agent]`, `[agent]`, `[open]`, `[provisional]`). `uv run python tools/gen_docs.py --pending` lists what waits for the PO.
- Documentation format (PO's rule, 2026-11-20): no markdown table whose rows run past about 150 characters. Use a bullet list (`- bash form`, then `  - xoxo: …`) or `**a**:` then the text on the next line. Short tables are fine. `docs/differences_from_bash.md` follows it. The generated `docs/differences_from_xonsh.g.md` is exempt (PO, 2026-11-20); two rows of `docs/keys.md` still run past it.
- Markdown line breaks (PO's rule, 2026-11-22): do not hard-wrap prose at a fixed width. One paragraph or list item is one line. `uv run python tools/unwrap_md.py FILE...` joins wrapped lines without changing the rendering.
- `project/STATUS.md` (agent-written): at most 30 lines, rewritten, never appended.
  - The PO (2026-11-23) reads STATUS.md when they come back after a multi-step run, not the intermediate messages. Keep it up to date after every task or session (done, decisions waiting, resume point): intermediate messages may be brief as long as the file is current.
- `examples/rc.xo`: commented example rc file. Update it when `src/xoxo/config.py` or what an rc file can do changes.

## Reference projects

`../xonsh`, `../coconut`, `../oils`

## Running the tests

`uv run tools/test.py -n auto` (any pytest arguments; `-m perf` serially) runs pytest in a bubblewrap sandbox where the real home is an empty tmpfs and only the repository is writable. Prefer it to a bare `uv run pytest`. For a manual xoxo run, give a temp HOME to xoxo only (`uv run env HOME=… xoxo`), never `HOME=… uv run`: uv would lose its global config and rewrite `uv.lock`.

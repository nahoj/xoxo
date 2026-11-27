xoxo is a shell that mixes Unix shell syntax and Python. It is past its MVP and is the PO's daily shell; work is now incremental.

## Where each kind of fact lives

One home per kind of fact. Do not copy a fact into a second place: point to its home. When two places disagree, neither wins by default: say so (in your report, or in `project/STATUS.md` during a run) and fix the wrong one once it is clear which.

- What xoxo does, as a user sees it: `docs/`. The words used everywhere: `docs/glossary.md`.
- Exact behaviour and edge cases: the tests. Tables of cases (source, expected output, status, Python lowering) are the readable layer; keep them readable.
- How it is built: the code and its docstrings. A minor choice not worth a test or a decision gets a short comment where it is made.
- Rules that span modules (threads, fds, the `Ops` interface, layering): `project/ARCHITECTURE.md`, kept short (under about 30k chars; cited by heading, not by number), or a test when the rule can be checked (`tests/test_layers.py` for imports).
- Why, for choices worth tracking: `project/architecture/decisions.md`. Before changing a behaviour, search it for the construct or module you touch: a change that undoes a past choice gets a new entry that supersedes the old one.
- What comes next: `project/TASKS.md`. A task's text is deleted once it is done, reviewed and fixed; git keeps it.
- What is wished but not planned: `project/backlog/`: `nahoj.md` (the PO's) and `agent-proposed.md` (ideas, bugs and polish agents find). Each file's header says how it is kept.
- How to work (testing, perf, review, hands-on): `project/skills/`. Skills never restate behaviour.

Not homes: `project/notes/`: dated studies and the PO's notes, snapshots that are not kept up to date. `project/STATUS.md`: temporary.

Who decided something is recorded in the decisions log ("By:"). Nothing waits for the PO by default: a choice an agent made stands until someone revisits it. Ask the PO only for choices that are theirs (meaning of the language, user-visible defaults with real alternatives), and say so in STATUS.md with the options and the interim.

## Documents

- `project/notes/`: motivation (`INTENT.md` is next to it), studies, the PO's notes.
- `project/skills/`: short, deliberately incomplete notes by kind of work, kept from reviews. Read the ones that match your task.
- `docs/differences_from_xonsh.toml`: every user-visible difference from xonsh, with the reason. Update it when a change touches a row, then run `uv run python tools/gen_docs.py` (it writes `docs/differences_from_xonsh.g.md` and `docs/differences_from_xonsh.g.html`, which are generated: do not edit).
- Documentation format (PO's rule, 2026-11-20): no markdown table whose rows run past about 150 characters. Use a bullet list (`- bash form`, then `  - xoxo: …`) or `**a**:` then the text on the next line. Short tables are fine. The generated `docs/differences_from_xonsh.g.md` is exempt (PO, 2026-11-20); two rows of `docs/keys.md` still run past it.
- Markdown line breaks (PO's rule, 2026-11-22): do not hard-wrap prose at a fixed width. One paragraph or list item is one line. The docs follow this rule now. Do not run `tools/unwrap_md.py` as a habit: it is kept just in case, and it joins 4-space indented code blocks.
- `project/STATUS.md` (agent-written): at most 30 lines, rewritten, never appended. The PO reads it when they come back after a multi-step run, not the intermediate messages: keep it current after every task or session (done, questions for the PO, resume point).
- `examples/rc.xo`: commented example rc file. Update it when `src/xoxo/config.py` or what an rc file can do changes.

## Reference projects

`../xonsh`, `../coconut`, `../oils`

## Running the tests

`uv run tools/test.py -n auto` (any pytest arguments; `-m perf` serially) runs pytest in a bubblewrap sandbox where the real home is an empty tmpfs and only the repository is writable. Prefer it to a bare `uv run pytest`. It runs the architecture checks (`tests/test_layers.py`) first and stops if they fail: fix the layering before anything else.

For a manual xoxo run, give a temp HOME to xoxo only (`uv run env HOME=… xoxo`), never `HOME=… uv run`: uv would lose its global config and rewrite `uv.lock`.

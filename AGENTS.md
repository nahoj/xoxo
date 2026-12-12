xoxo is a shell that mixes Unix shell syntax and Python. It is past its MVP and is the PO's daily shell; work is now incremental.

## Writing

Concision is a value in itself, everywhere (docs, decisions, tasks, STATUS, comments, reports): weigh each sentence against it. Short is the default, not a limit to fill. Do not enumerate when a pattern and "etc." say it: a list is longer and goes stale.

Short paragraphs. A sentence of several clauses joined by `;` is a `-` list.

## Where each kind of fact lives

One home per kind of fact. Do not copy a fact into a second place: point to its home. When two places disagree, neither wins by default: say so (in your report, or in `project/STATUS.md` during a run) and fix the wrong one once it is clear which. What one home does not want does not move to another: a text with no home is not written.

- What xoxo does, as a user sees it: `docs/`. The words used everywhere: `docs/technical/glossary.md`.
- Exact behaviour and edge cases: the tests. Tables of cases (source, expected output, status, Python lowering) are the readable layer; keep them readable.
- How it is built: the code and its docstrings. A minor choice not worth a test or a decision gets a short comment where it is made.
- Rules that span modules (threads, fds, the `Ops` interface, layering): `docs/technical/architecture.md`, kept short (under about 30k chars; cited by heading, not by number), or a test when the rule can be checked (`tests/test_layers.py` for imports).
- What is not done (for now or for good), and why a choice was made when its reason and the options set aside (as in MADR) do not fit in a short comment where it is built or in its test: `project/decisions.md`. Not reasons for an entry: that the PO might want otherwise on review; giving agents a rule (that goes in `project/skills/` or memory). The model is entries 1–6: one choice, a few short lines. When a choice changes, its entry is rewritten or deleted, whichever reads best; numbers are not reused.
- What comes next: `project/TASKS.md`. A task's text is deleted once it is done, reviewed and fixed.
- What is wished but not planned: `project/backlog/`: `nahoj.md` (the PO's) and `agent-proposed.md` (ideas, bugs and polish agents find). Each file's header says how it is kept.
- How to work (testing, perf, review, hands-on): `project/skills/`. Skills never restate behaviour.

Not homes: `project/notes/`: dated studies and the PO's notes, snapshots that are not kept up to date. `project/STATUS.md`: temporary.

Before changing code, read the docs that cover it and search the decisions for the construct or module. The docs are part of the project, not a chore for afterwards: they can shape the change, its code and its tests.

A choice met while working:

- that commits the project enough for the PO to give their view first (the meaning of the language, a user-visible default with real alternatives, …): the task is set aside, its question and options are written in the task, and STATUS.md points to it.
- otherwise the agent chooses, as for any design choice (the docs, Python and xonsh, the everyday-shell experience, the cost of undoing it, …). The choice is then part of the project; a notable one gets a STATUS.md line so the PO can revisit it.

## Documents

- `project/notes/`: motivation (`INTENT.md` is next to it), studies, the PO's notes.
- `project/skills/`: short, deliberately incomplete notes by kind of work, kept from reviews. Read the ones that match your task.
- `docs/language/differences_from_xonsh.toml`: every user-visible difference from xonsh, with the reason. Update it when a change touches a row, then run `uv run python tools/gen_docs.py` (it writes `docs/language/differences_from_xonsh.g.md` and `docs/language/differences_from_xonsh.g.html`, which are generated: do not edit).
- Documentation format (PO's rule, 2026-11-20): no markdown table whose rows run past about 150 characters. Use a bullet list (`- bash form`, then `  - xoxo: …`) or `**a**:` then the text on the next line. Short tables are fine. The generated `docs/language/differences_from_xonsh.g.md` is exempt (PO, 2026-11-20); two rows of `docs/keys.md` still run past it.
- The site is `docs/` built by `tools/build_site.py` (`.github/workflows/pages.yml`). Code blocks are fenced with a language: `xoxo`, `xoxosession` for a transcript (`$ ` before what is typed), or the file's own.
- Markdown line breaks (PO's rule, 2026-11-22): do not hard-wrap prose at a fixed width. One paragraph or list item is one line. The docs follow this rule now. Do not run `tools/unwrap_md.py` as a habit: it is kept just in case, and it joins 4-space indented code blocks.
- `project/STATUS.md` (agent-written): at most 15 lines, rewritten, never appended. The PO reads it when they come back after a multi-step run, not the intermediate messages: keep it current after every task or session. It holds only what has no other home, and points to the rest:
  - what differs from what was asked: a deviation, a task stopped, a finding moved to the backlog (one line, and where). Not the list of what was asked and done (git log), nor what is left (TASKS.md).
  - notable choices agents made, one line each: what, and where it is (a decision's number, a task, a file).
  - the PO's questions, one line each, by task number. The options are in the task, not repeated here.
  - two homes that disagree, until fixed.
  - for agents, the next step when TASKS.md does not make it obvious. Not the conventions (TASKS.md, AGENTS.md).
- The last message of a session that ran a workflow or several tasks tells the PO where to read, so that nothing is read twice: "→ STATUS.md" when everything is there. When the PO should react in the session, the message says so and asks; that question is then not in STATUS.md.
- `src/xoxo/data/rc.xo`: commented example rc file, copied to the user's rc path when there is none. Update it when `src/xoxo/config.py` or what an rc file can do changes.

## Reference projects

`../xonsh`, `../coconut`, `../oils`

## Running the tests

`uv run tools/test.py -n auto` (any pytest arguments; `-m perf` serially) runs pytest in a bubblewrap sandbox where the real home is an empty tmpfs and only the repository is writable. Prefer it to a bare `uv run pytest`. It runs the architecture checks (`tests/test_layers.py`) first and stops if they fail: fix the layering before anything else.

For a manual xoxo run, give a temp HOME to xoxo only (`uv run env HOME=… xoxo`), never `HOME=… uv run`: uv would lose its global config and rewrite `uv.lock`.

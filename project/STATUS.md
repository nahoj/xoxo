# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `notes/archives/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives". Nothing waits for you by default; an agent's choice stands until revisited.
- M24 done and reviewed. T24.9 done with you (2026-11-27). T24.10 done (2026-11-27 run): examples added across `docs/` (the language reference, interactive, config, keys, builtins, xoxo-lsp, python_builtins; language.md already had them); your reading pending.
- M25 done, reviewed, fixed: T25.1 colour style on first use, T25.2 variable patterns (decision 151), T25.3 p-strings (decision 152).
- 2026-11-27, run "2 tasks in TASKS.md": your outline "T25 g-strings" became M26 (T26.1–T26.4; renamed because T25.n are M25's), designed in decision 154, built, reviewed, fixed and closed. `g"*.py"` gives `list[str]`, `gp"…"` gives `list[Path]`; the content is a word (`$NAME`, `~`, braces, `$(…)`, `@(…)`), and no match gives `[]` whatever `failglob` says. Highlighting, completion and docs are done (language reference "Glob strings", language.md, glossary, differences). One deviation from decision 154, accepted: `case g"x":` is an error ("a xoxo form cannot be used here"), not a `TypeError` at run time; decision 154 and the docs say so. Review fix R1: completion inside a g-string adds no trailing space and never quotes with the g-string's own closer. A bug older than M26 (a form glued to a keyword, `$(echo a)if 1 else 2`) is in `backlog/agent-proposed.md`.
- 2026-11-27, run "2 tasks in TASKS.md" (second): your outline T27 (indent after `$(`, `@(` and Enter) is built (T27.1, decision 155): after a line that ends with an opener (the xoxo forms and Python's brackets), the next line gets that line's indentation plus four; a closer typed on a line of blanks goes back to its opener's line (`syntax/status.py` `continuation_indent`, `closer_indent`; `repl/keys.py` `handle_closer`). Hands-on checked (`echo @(` ⏎ `2+2` ⏎ `)` prints 4). Awaits review.
- 2026-11-27, your outline T27.2 (a long line wraps to column 0, not under the prompt's end) is built (decision 156): `repl/prompt.py` `continuation` as `prompt_continuation` (nothing on a wrap, the prompt's width of blanks on a continuation line, as xonsh); `config.prompt_toolkit` can replace it. Hands-on checked at 30 columns (e2e scenario 28). Continuation lines staying under the prompt is an agent's choice: say if you want them at column 0 too. Awaits review.
- `backlog/agent-proposed.md` cited a decision 154 that did not exist (terminal hand-off bug): I changed it to 145 (xoxo's builtins alone, `source-bash` among them), my reading. Check it if you meant another one.

## What I need from you

- g-strings (decision 154): a blank or `;|&<>` unquoted inside `g"…"`. Options: (a) an error, "quote or escape it" (`g"'a b'*"`, `g"a\ b*"`) (interim, the letter of "a U word", cheapest to undo); (b) literal text, as in Python's `glob.glob("a b*")` and xonsh's `` g`a b*` ``.
- p-strings (decision 152), still open, now with one more argument: `$` and `~` in a p-string follow xonsh's `expand_path`, in a g-string xoxo's word rules (as you asked). So `p"$NOPE/x"` is a path and `g"$NOPE/*"` an error; after `$HOME = "/foo"`, `g"~/*"` and `echo ~/*` use `/foo`, `p"~/x"` the process HOME. Options: (a) xonsh's expansion (interim); (b) xoxo's word rules for p-strings too, which aligns them (changes `semantics.path` and the docs only).
- Decision 143 (`$PWD = "/x"` lasts only until the next read; option (c): sync only when the cwd changed since the last sync, as bash) and 144 (`$?` after a Python statement) are "Interim" while the docs state them as settled: confirm or pick another option.
- T27, decision 155: a `)`, `]` or `}` typed on a line of blanks moves back to its opener's line (editors do; Python's REPL and xonsh do not). Options: (a) yes (interim, in T27; undo: one binding); (b) it stays where typed. Also say if Python's own brackets (`print(` ⏎) should not indent (the interim indents them too).
- Decision 150 (a `Job` is not awaitable; alternative: a "not implemented yet" diagnostic).
- Decision 151's value: `Env()` 15 → 1.3 ms, but only about 15 ms (4%) off start-up for a patch kept until xonsh fixes it upstream: worth it?
- Reading the new workflow (T24.9), T24.10's examples once done, `docs/glossary.md`, and `project/ARCHITECTURE.md` (the cut is an agent's choice: say if something you need is gone).

## Resuming (for agents)

- Next: review T24.10, T27.1 and T27.2. M26 is closed; the g-string blanks interim is (a), built. Option (b) would touch the scanner (a blank run read as text that does not split the word, like `ScanState.emit`'s rule for an escaped blank) and the docs (Glob strings, the interim paragraph).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

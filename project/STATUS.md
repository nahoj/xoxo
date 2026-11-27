# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `notes/archives/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives". Nothing waits for you by default; an agent's choice stands until revisited.
- M24 done and reviewed. T24.9 done with you (2026-11-27). T24.10: examples added to `docs/language.md`, `interactive.md`, `config.md`, your reading pending; your new text in TASKS.md asks for at least half of the rules with none, per page.
- M25 done, reviewed, fixed: T25.1 colour style on first use, T25.2 variable patterns (decision 151), T25.3 p-strings (decision 152).
- 2026-11-27, runs "2 tasks in TASKS.md": your outline "T25 g-strings" is now M26 (T26.1–T26.4; renamed because T25.n are M25's), designed in decision 154. All four built, review pending: run-time `expand_word(pattern=True)` and `Ops.glob`; scanner `U_GLOB` frame (`scan_glob.py`), `GlobString`, lowering, `tests/cases/globs.xo`; highlighting and completion (a g-string completes as the argument of a nameless command; after it, `list[str]`/`list[Path]` for jedi); docs (language reference "Glob strings", language.md, glossary, differences row) and decisions 14, 148, 150. One deviation from decision 154: `case g"x":` is an error ("a xoxo form cannot be used here", as any hole in a pattern), not a `TypeError` at run time as for p-strings; decision 154 and the docs say so.
- `backlog/agent-proposed.md` cited a decision 154 that did not exist (terminal hand-off bug): I changed it to 145 (xoxo's builtins alone, `source-bash` among them), my reading. Check it if you meant another one.

## What I need from you

- g-strings (decision 154): a blank or `;|&<>` unquoted inside `g"…"`. Options: (a) an error, "quote or escape it" (`g"'a b'*"`, `g"a\ b*"`) (interim, the letter of "a U word", cheapest to undo); (b) literal text, as in Python's `glob.glob("a b*")` and xonsh's `` g`a b*` ``.
- p-strings (decision 152), still open, now with one more argument: `$` and `~` in a p-string follow xonsh's `expand_path`, in a g-string xoxo's word rules (as you asked). So `p"$NOPE/x"` is a path and `g"$NOPE/*"` an error; after `$HOME = "/foo"`, `g"~/*"` and `echo ~/*` use `/foo`, `p"~/x"` the process HOME. Options: (a) xonsh's expansion (interim); (b) xoxo's word rules for p-strings too, which aligns them (changes `semantics.path` and the docs only).
- Decision 143 (`$PWD = "/x"` lasts only until the next read; option (c): sync only when the cwd changed since the last sync, as bash) and 144 (`$?` after a Python statement) are "Interim" while the docs state them as settled: confirm or pick another option.
- Decision 150 (a `Job` is not awaitable; alternative: a "not implemented yet" diagnostic).
- Decision 151's value: `Env()` 15 → 1.3 ms, but only about 15 ms (4%) off start-up for a patch kept until xonsh fixes it upstream: worth it?
- Reading the new workflow (T24.9), T24.10's examples once done, `docs/glossary.md`, and `project/ARCHITECTURE.md` (the cut is an agent's choice: say if something you need is gone).

## Resuming (for agents)

- Next: review M26 (xoxo-review), then T24.10 (the other pages). `tests/syntax/test_rule1.py` `FRAGMENTS` now holds the g-string fragments. The scanner reports an unterminated g-string from the opener to the line end (a quote of the other kind that does not close on the line included). Nothing in M26 waits for the PO: the blanks interim is (a), built, and (b) would touch the scanner (a blank run as text that does not split the word, like `ScanState.emit`'s rule for an escaped blank) and the docs (Glob strings, the interim paragraph).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

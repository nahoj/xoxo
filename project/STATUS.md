# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `project/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives" (one home per fact; on a conflict, report, don't pick). Nothing waits for you by default; an agent's choice stands until revisited.
- M24 "one home per fact" is done, reviewed by Opus and its fixes are in (`M24 review: fixes`); its task texts are deleted from `project/TASKS.md`. Left: T24.9 (marked SKIP FOR NOW, yours) and T24.10 (examples written, your reading pending).
  - T24.1–T24.4: tags out of the user docs; the decisions log as 150 numbered entries (By:/Options:); `docs/glossary.md` (a first draft: please read it); `tools/test.py` runs `tests/test_layers.py` first.
  - T24.5: test cases as `tests/cases/*.xo` (decision 146). T24.6: `runtime/semantics.py` defines each form by the code that runs. T24.7: `SPEC.md` is deleted (into `docs/language_reference.md`, tests, decisions 147–150).
  - T24.8: `project/ARCHITECTURE.md` is 28k chars, cited by heading (`git show f2863b0:project/ARCHITECTURE.md` has the old text).
  - T24.10: about 30 examples in `docs/language.md`, `interactive.md`, `config.md`; each was run. Not touched: `keys.md`, `xoxo-lsp.md`, `python_builtins.md` (WIP), `language_reference.md`.
  - Review fixes: a second `<|` inside one bracket is now an error (as the docs and decision 12 say; `f(a <| x, b <| y)` and `<|` in an inner bracket stay legal), and small corrections in docs, ARCHITECTURE.md and docstrings.
- M25 (your request): two REPL start-up wins. T25.1 done (xonsh's colour style built on first use: 13.5 ms off `install`, first prompt about 267 -> 253 ms, pty median of 8). T25.2 done (variable patterns: `runtime/xonsh_env.py`, decision 151; `Env()` 15 -> 1.3 ms, first prompt about 250 -> 240 ms). T25.3 done (p-strings, decision 152; `p"…"` lowers to `O.path(…)`, a plain `pathlib.Path`, xonsh's own `expand_path`; `p"/tmp".exi⇥` and `p"~/⇥` complete); it awaits the Opus review.
- M23 reviewed, accepted. One open choice of yours: `$PWD = "/x"` lasts only until the next read (decision 143, option (c): sync only when the cwd changed since the last sync, as bash). The interim stands otherwise.

## What I need from you

- p-strings (decision 152), your choice: `$` and `~` in a p-string follow xonsh's `expand_path`, not xoxo's word rules, so `${NAME}` stays as typed and an unset `$NAME` stays as typed where a word fails. (a) xonsh's expansion (interim, "like strings.rst"); (b) xoxo's word rules (`$NAME`, `${NAME}`, unset is an error, `~` as in a word): changes only `semantics.path` and the docs.
- Decision 150 (a `Job` is not awaitable): the old spec had `await job`; an agent chose "not built" and the interim stands. Alternative: keep it as a "not implemented yet" diagnostic.
- Decisions 143 and 144 are still "Interim" while the docs state them as settled (144: `$?` after a Python statement). Confirm, or pick another option.
- Reading the examples of T24.10, `docs/glossary.md`, and `project/ARCHITECTURE.md` (the cut is an agent's choice: say if something you need is gone).

## Resuming (for agents)

- Next: review of M25 (T25.1–T25.3), then the next milestone. Do not run `.claude/workflows/xoxo-milestones.js` until T24.9 updates it: its prompts still describe the old process.
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

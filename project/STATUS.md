# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

Since you left (2026-11-23, after `project/past_mvp.md`):
- New process in AGENTS.md: "Where each kind of fact lives" (one home per fact; on a conflict, report, don't pick). Nothing waits for you by default; an agent's choice stands until revisited.
- M24 "one home per fact" is the plan in `project/TASKS.md`. T24.1–T24.8 are done; T24.9 is marked SKIP FOR NOW (yours). T24.10 (2026-11-24): examples added to `docs/language.md` (about 30: `;` modes, words, redirections, globs and their options, pipes, groups, `$?`, errors, display), `interactive.md` (prompt, leading space, suggestion, hooks, jobs) and `config.md` (`shopt`); each was run (`xoxo -c`, or a pty for prompt-only things such as display and jobs) and the printed output is what xoxo printed. Not touched: `keys.md`, `xoxo-lsp.md`, `python_builtins.md` (WIP), `language_reference.md` (the exact rules; it has examples per rule already). Your reading is pending.
  - T24.1–T24.4: tags out of the user docs; the decisions log as 150 numbered entries (By:/Options:); `docs/glossary.md` (a first draft: please read it); `tools/test.py` runs `tests/test_layers.py` first.
  - T24.5: test cases as `tests/cases/*.xo` (decision 146). T24.6: `runtime/semantics.py` defines each form by the code that runs. T24.7: `SPEC.md` is deleted (into `docs/language_reference.md`, tests, decisions 147–150).
  - T24.8 (2026-11-24): `project/ARCHITECTURE.md` went from 303k to 28k chars: principles, data flow, layers, processes and threads, cross-module invariants, the Backend seam, latency budgets (F1–F8, L1, L1b, L2 as rules with their tests), tooling, experiments E1–E10, risks. It is cited by heading ("ARCHITECTURE.md, Latency budgets"), no more by number: the 246 `A§n` citations in src, tests, docs, tools and skills are gone or point to a docstring, a test or a heading (decisions' "Refs" and `project/notes/` keep the old numbers as history; `git show f2863b0:project/ARCHITECTURE.md` has the old text). What was module-specific and not in a docstring went there: scanner frames, checkpoints and prefix rule; the nesting plan's accept table and errors; prewrite's rewriting table; jedi's P2 rule and warm-up; shadow's preamble; backend's contract; streams' destination. The import rules are readable in the docstring of `tests/test_layers.py`. §20 "Future" and the review notes still open are in `TASKS.md` "Later". Suite 6500 passed on 3.14, 6492 on 3.13, `-m perf` 45/45.
- Spec and code disagreed three times in T24.7; the code and decisions won (arrow lambdas, chained `<|`, `await job`).
- M25 planned (your request): two REPL start-up wins (xonsh's colour style on first use, about 14 ms; xonsh's variable patterns not scanned for every variable, about 50 ms); T25.3 (p-strings) is yours, an Opus design first.
- M23 reviewed, accepted. One open choice of yours: `$PWD = "/x"` lasts only until the next read (decision 143, option (c): sync only when the cwd changed since the last sync, as bash). The interim stands otherwise.

## What I need from you

- Reading the examples of T24.10 (the Done of that task). Found while writing them: `interactive.md`'s hook example lacked `from xoxo.config import config` and `language.md`'s `json.dumps` pipe lacked `import json` (both NameError at the prompt): fixed.
- A look at `docs/glossary.md` and at `project/ARCHITECTURE.md` (the cut is an agent's choice: say if something you need is gone), and the M24 tasks T24.9–T24.10 before a session starts on them.

## Resuming (for agents)

- Next: M25 (T24.10's examples are written; the PO's reading is pending, so its box stays unticked and its text stays). Do not run `.claude/workflows/xoxo-milestones.js` until T24.9 updates it: its prompts still describe the old process (Confirm values, `--pending`, ARCHITECTURE as the reference, SPEC.md as a place to write).
- Manual runs: temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only (never to `uv`). The suite is `tools/test.py -n auto` (`-m perf` serial); the 3.13 suite from `.venv-py313` (TASKS.md Conventions).

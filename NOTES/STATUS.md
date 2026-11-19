# Where we are

## Since you left (M13 planned, 2026-11-19)

- M12 is built and accepted; T13.0a (a flaky test) is done.
- M13 is planned from your priorities of 2026-11-19, in your order (TASKS.md M13):
  T13.1–T13.2 hooks and atuin (`config.atuin = True`: every input goes to atuin with
  its status, ^R is atuin's search, Up stays xoxo's; decision 106); T13.3 the
  differences from xonsh as `docs/xonsh.toml`, rendered as `XONSH.md` and a page
  `docs/xonsh.html` that groups by domain or by reason (107); T13.4–T13.5 a small
  `docs/` whose sections are tagged `[author]`, `[author-via-agent]`, `[agent]` or
  `[open]`, a README under 100 lines, this file under 30, and `tools/gen_docs.py
  --pending` as your one list to approve (108). Interims you may change: atuin off by
  default and no Up binding; the six reason names; the four tags.

Updated 2026-11-19 by the M12 review. Shortened at your request: the details
live in `ARCHITECTURE.md` §17 (one row per decision) and `TASKS.md`.

- M1–M11 done and reviewed; T12.0a–c done (a pipeline's last status under load, `cd
  my⇥⏎`, Python 3.14 only).
- **M12 is designed and built** (`NOTES/2026-11-19_clause-columns-design.md`, one page of
  reasoning; SPEC §2 "One-line blocks" holds the rules). In one sentence: a line of
  nested headers reads as if each header after a colon started its own line at its
  column, and Python's indentation rules do the rest. So `if a: for f in fs: g(f)` ⏎
  `else:` is the `if`'s and `      else:` the loop's; `@ if a: x()` ⏎ `  else:` lines up
  with `if` (`else:` at column 0 there is an error); on the same line your choice
  holds: `if a: for f in fs: g(f) else: y()` is the loop's.
- T12.2–T12.5 built (scanner, plan by columns, REPL/highlighting/completion, end to
  end) and reviewed: accepted (TASKS.md "M12 review (outcome)"). The review's one
  finding is in the tests (T13.0a). Known limits it recorded (A§20): the shadow's own
  copy of the same-line clause rule; one ⏎ runs an input whose last line is a clause
  line.

## Your notes of 2026-11-19

Moved verbatim to `NOTES/2026-11-19_author-notes.md`.

- The same-line choice (innermost header that takes the clause): built into M12 as
  decision 102; it answers decision 93.
- The priorities (atuin hooks; XONSH.md sortable by reason; a small `docs/` with tagged
  decisions; a trimmed README; a short STATUS): planned as M13, in your order (above).

## What I need from you

1. **103** (new, the one real M12 question). How far is the block after a nested line
   indented? Interim (b), Python's norm: past the innermost header's column
   (`with open(p) as fh: for line in fh:` ⏎ 24 spaces; the REPL indents there for you).
   Option (a), M9's rule: anything past the line (4 spaces), at the cost of one task
   (T12.3b) and no loop `else` by column after such a block. (b) refuses exactly what
   (a) accepts, so nothing breaks if you later pick (a).
2. Light, built as interims unless you object: **92** (columns), **104** (`@ ` counts:
   a header's column is its keyword's), **105** (`if a: $ make else: …` is an error,
   so `else:` is never passed to a command), **102**'s details (`else` needs its colon
   so `x if c else y` is unchanged).
3. Still open from before (one line each in §17): **94** (mode after a colon: P now),
   **87** (`type`), **85**, **88**, atuin (no number yet), and the older 7, 8, 18, 20,
   3, 46, 67, 68. Everything else marked "yes (light)" in §17 can stay as built.

## By hand

- Scenario 11 of `tests/e2e/README.md` (toolbar markers) in a real terminal.

## Resuming (for agents)

- The loop is the workflow `.claude/workflows/xoxo-milestones.js` (`xoxo-milestones`):
  Sonnet implementers of 2–4 tasks, Opus arbiter, review per milestone, design or
  direction sessions; it stops for the author, a quota block, or no clear direction.
- Next: T13.1 (implementers); T13.1 → T13.2 and T13.3 → T13.4 → T13.5 are
  independent chains, then T13.6. T12.3b only if 103 is answered (a).
- Never run anything against the real HOME: manual runs use temp
  `HOME`/`XDG_*`/`TMPDIR`, given to xoxo only (`env HOME=… .venv/bin/python -m xoxo`),
  never to `uv` (under a temp HOME uv rewrites `uv.lock`). agent-tui: put the variables
  inside the command (`agent-tui run -- env HOME=$T/h … python -m xoxo`) and type
  `echo $HOME` first. The suite checks the real xoxo directories at the end.
- `-m perf` before a commit that touches a budgeted path and at a milestone's end;
  seeds 1–6 after a scanner change; Python 3.14 only; `pytest -n auto` (`-m perf`
  serial).

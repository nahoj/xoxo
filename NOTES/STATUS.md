# Where we are  (<= 30 lines; rewritten, not appended; older content is in git)

M1-M12 are built and reviewed. M13 (atuin hooks, docs the author can read) is built up
to its end-to-end task (T13.6); the shell itself is feature-complete for the MVP.

## What I need from you

- `uv run python tools/gen_docs.py --pending` lists every doc section and
  `docs/xonsh.toml` row tagged `[open]` or `[agent]`: approve one by changing its tag
  to `[author]`. Count today: 67 (10 `[open]`, 57 `[agent]`).
- **103**: how far is the block after a nested line indented? Interim: past the
  innermost header's column (24 spaces after `with open(p) as fh: for line in fh:`).
  Option: anything past the line (4 spaces), at the cost of T12.3b.
- **94**: the mode after a colon (Python now). Others open: 85, 67, 68 (see
  `ARCHITECTURE.md` section 17).
- Interims you may change: atuin off by default and no Up binding (106); the six
  reason names of `docs/xonsh.toml` (107); the four tags (108).

## By hand

- Scenario 11 of `tests/e2e/README.md` (toolbar markers) in a real terminal.

## Resuming (for agents)

- The loop is `.claude/workflows/xoxo-milestones.js`; next is T13.6, then M13's review.
- Manual runs use a temp `HOME`/`XDG_*`/`TMPDIR` given to xoxo only, never the real home
  and never to `uv`. agent-tui: variables inside the command (`agent-tui run -- env
  HOME=$T/h ... python -m xoxo`), `echo $HOME` first.
- `-m perf` before a commit that touches a budgeted path and at a milestone's end; seeds
  1-6 after a scanner change; Python 3.14 only; `pytest -n auto` (`-m perf` serial).

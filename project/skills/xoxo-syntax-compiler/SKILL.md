---
name: xoxo-syntax-compiler
description: "Notes for changing xoxo's scanner, parser, rewriting, lowering or diagnostics and hints. Draft: notes only, not a process."
---

DRAFT, deliberately incomplete: design lessons from the M2–M14 reviews.

## Scanner and statement starts

- After any scanner change run the rule-1, statement-start and scan-cache properties with seeds 1–6.
- A sigil that is "valid everywhere" (`@ `) is a row in every reader of a statement's first word: scanner, parser, shadow (jedi), highlighter (M10).
- A soft keyword (`match`, `case`, `type`) is a keyword only with what follows it.
- A set of token kinds spelled in two places drifts: derive from `syntax.tokens` (M6).
- Before adding scanner state, read the checkpoint rule (`syntax/scanner.py` docstring, decision 44): the highlighting window (decision 90) depends on it too.

## Source text and rewriting

- A flag computed from decoded text loses what the source said: keep `Word.raw` and derive flags from it (M4).
- A rewriting that adds text (the parentheses of an `expr` region) can make legal what the user did not write: test the empty form of every bracket. Anything Python copies from the source into a value (`f"{x=}"`) shows the rewritten text (M5).
- Anything a subprocess sees (env, stdin, cwd) comes from the session, not from `os`.
- Python reads every block; xoxo decides only depths and columns (M9, M12).

## Diagnostics and hints (`compiler/bash_forms.py`, `runtime/notfound.py`)

- Recognisers read the source line, never Python's message (`compiler/bash_forms.py` docstring).
- A recogniser leaves a line alone when it does not look like the bash form: a wrong hint is worse than none (M14).
- Hints give the xoxo form in one line, with the user's own words where cheap.
- An error on an ambiguous form hints both readings (`@(f)"…"` or `@(f"…")`) (PO).

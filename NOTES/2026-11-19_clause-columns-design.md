# Clause lines in Python's columns: design (T12.1)

Written 2026-11-19 by the T12.1 design session (Opus). No code changed. Sources: the
author's note 1 of 2026-11-18 (`NOTES/2026-11-18_author-notes.md`) and their choice of
2026-11-19 at the top of `NOTES/STATUS.md` (moved to `NOTES/2026-11-19_author-notes.md`),
S§2 "One-line blocks", decisions 91–96, A§7.3, A§8.1, A§9.2, A§12, A§13.9, the T9.1 note
(`NOTES/2026-11-18_nested-blocks-design.md`), `src/xoxo/syntax/nesting.py`, and probes
of xoxo at `2967a7c` and of `ast.parse` (Python 3.14), in the appendix.

Decisions: **92**, **93** and **95** rewritten; new **102–105**. Only **103** (how far a
block after a nested line is indented) is a real question for the author; the rest
follows the note, the author's choice or Python's rule. Everything is safe to build
with the interims.


## 1. Summary and examples

One sentence carries the design: **a line of nested headers reads as if each header
after a colon started a line of its own at its column**; Python's indentation rules do
the rest. A clause on the same line takes the innermost header that can take it (the
author's choice). `@ ` does not move a column: a header's column is its keyword's.

| Text | Today (M9) | After M12 |
|---|---|---|
| `if a: for f in fs: g(f)` ⏎ `else: y()` | error (decision 93) | `if a`'s `else` (column 0) |
| `if a: for f in fs: g(f)` ⏎ `      else: y()` | "unexpected indent" | the loop's `else` (column 6) |
| `if a: for f in fs: g(f)` ⏎ `      h()` | "unexpected indent" | `h()` in `if a`'s block, after the loop |
| `if a: for f in fs: g(f)` ⏎ `   else: y()` | "unexpected indent" | error: lines up with no header |
| `if a: if b: x()` ⏎ `else: y()` ⏎ `else: z()` | `if b`'s, then `if a`'s (the climb) | `if a`'s, then an error (`if a` has its `else`) |
| `if a: with lock: n += 1` ⏎ `else: n -= 1` | `if a`'s | `if a`'s (unchanged) |
| `try: for f in stale: f.unlink()` ⏎ `except E: …` | the `try`'s | the `try`'s (unchanged) |
| `@ if a: x()` ⏎ `else: y()` | runs `y()` | error: `if` starts at column 2 (the note) |
| `@ if a: x()` ⏎ `  else: y()` | "unexpected indent" | `if`'s `else` (the note) |
| `@ if a:` ⏎ `    x()` ⏎ `else:` … | runs | error, `  else:` instead (same rule) |
| `if a: if b: x() else: y()` | "invalid syntax" | `if b`'s `else` (the author's choice) |
| `if a: for f in fs: g(f) else: y()` | "invalid syntax" | the loop's `else` (the author's choice) |
| `try: x() except OSError: y()` | "invalid syntax" | runs |
| `if a: v = 1 if c else 2 else: v = 0` | "invalid syntax" | the first `else` is the expression's |
| `if a: $ make else: echo no` | runs `make else: echo no` | error: a clause word in a command (decision 105) |
| `with open(p) as fh: for line in fh:` ⏎ `    n += 1` | the `for`'s block | error: indent past column 20 (decision 103, interim) |
| `with open(p) as fh: for line in fh:` ⏎ 24 spaces `n += 1` | the `for`'s block | the `for`'s block |


## 2. The questions

### Q1. The column rule

A clause on the next line binds to the header whose keyword starts at the clause
keyword's column, as Python's `else` lines up with its `if`.

- (a) **Python's model, through the rewriting**: a nested header is written on a line of
  its own whose indentation reaches its column (decision 95 rewritten, Q6). Python then
  binds clauses, reports misaligned lines ("unindent does not match any outer
  indentation level") and accepts a statement at a header's column as that header's
  sibling, as it would in the expanded text. xoxo only checks what Python cannot see
  (`@ `, Q4) and words a few messages.
- (b) xoxo binds clause lines by column in `syntax.nesting` and keeps M9's tabs. Then
  xoxo must also place a statement written at a header's column (`      h()` above),
  re-implementing Python's stack, or refuse it.

Consequences: decision 92's climb goes (`else` ⏎ `else` now climbs only by column), and
decision 93's error has nothing to decide: the column says which header. A clause at
the column of no header is an error, its message names the nearest header that can take
it and its column: "this `else` lines up with no header; the `if` of line 1 starts at
column 2". A clause at the column of a header that cannot take it: "the `with` of line
1 takes no `else`" / "the `if` of line 1 has its `else` already". Width is Python's (a
tab to the next multiple of 8); a column is counted the same way from the start of the
physical line (characters, so a wide character counts one).

**Recommended: (a)** (decision 92 rewritten, yes (light): the note asks for it).

### Q2. The block after a line that ends with a header colon

`with open(p) as fh: for line in fh:` then the block.

- (a) M9's rule (decision 92): any indentation deeper than the line is the innermost
  header's block (Coconut). Short to type. But under Q1 (a) Python sees the `for` at
  column 20 and refuses a block at 4; keeping (a) needs the M9 trick back for those
  blocks only: a tab prefix of (column + 1) tabs on each line of a block shallower than
  its header's column, compounded when such blocks nest. The loop's `else` is then not
  writable by column (a line at column 20 after a block at 4 is deeper than the block).
- (b) **Python's norm**: the block is indented past the column of its header's keyword
  (24 spaces above). Nothing to build for nested headers (Python checks it); xoxo
  checks it for a `@ ` header and words the message: "the block of `for` (line 1) is
  indented past its column 20". The REPL's continuation indent becomes the header's
  column plus four, so typing at the prompt costs nothing.

```
with open(p) as fh: for line in fh:
                        n += 1
for x in xs: match x:
                 case 1: one()
```

The note says "when P text goes over a newline, it should be indented by Python's
norms", which reads as (b); (b) refuses exactly the texts (a) would accept, so (a)
later changes no working program (A§1 principle 5). But it moves M9's own S§2 example
and every block written at four spaces, so the author should choose.

**Recommended: (b), interim** (decision 103, **for the author**). (a) is one task
(T12.3b, "only if 103 is answered (a)").

### Q3. A clause on the same line

The note's first example and the author's choice of 2026-11-19: "on one line, `defg:`
binds to the innermost `abc:` that takes a `defg:`; `if …: for …: … else: …` gives the
`for`'s `else`; the same for `try:` and any other construct."

- Where: after a simple statement on a line that has a header colon before it, with no
  separator (`if a: x() else: y()`, `if a: x(); y() else: z()`). Right after a colon
  or a `;` it stays decision 91's error (`if a: else: y()`, `if a: x(); else: y()`):
  an empty body, or a `;` that promises a statement.
- Which header: the innermost of the line that accepts it (A§8.1's table: `with`,
  `def`, `class`, `match` and statements that have their `else` or `finally` are
  skipped). None on the line: an error ("no header of this line takes `else`"). The
  slots after the one it binds to close, as for a clause line today.
- Python's conditional expression: `else` is a clause only when a colon follows it
  (after blanks). `x if c else :` is no valid Python, so no program loses a meaning:
  `if a: v = 1 if c else 2 else: v = 0` keeps the first `else` in the expression.
  `elif`, `except`, `finally` never occur in an expression. Only at bracket depth 0 of
  the statement.
- A U statement takes the rest of its line (S§7), so `else:` there is a word. Options
  for it: (a) a word, as S§2 says of keywords outside statement start; (b) **an error**
  for an unquoted word `else`, `elif`, `except`, `except*` or `finally` (with or without
  a trailing colon) in a U list that follows a header colon on its line, hint "put the
  command in `![…]`, the clause on the next line, or quote the word". (b) is the safety
  rule: `if a: $ rm -rf build else: …` would otherwise remove files named `else:`.
  Inside closed forms (`$(…)`, `![…]`, `@(…)`, groups) words stay words. `$ ` is
  then written `![make] else: …` (rule 6 makes the statement P).
- A clause may hold nested headers after its own colon (`if a: x() else: for f in fs:
  g(f)`), and may be followed by another clause (`try: x() except A: y() except B: z()
  finally: w()`).

**Recommended**: as above (decision 102, answered by the author; its details yes
(light)); decision 105 (b) (yes (light)). Decision 93 is answered: same line, the
innermost (Coconut, the author's (a)); next line, the column.

### Q4. `@ ` and columns

The note: `@ if …: …` ⏎ `else: …` is an error and `  else: …` is right. So a header's
column is its keyword's, after `@ ` and its blanks; the same for a clause written with
`@ ` (`@ else:` lines up with `@ if`, not with `if`). Uniform, also for blocks written
over several lines (`@ if a:` ⏎ `    x()` ⏎ `  else:`), which run today with `else:`
at column 0. Python never sees `@ `, so here xoxo binds: a clause line whose keyword
column is that of a `@ ` header gets the header's indentation in the rewritten text
(a `Reindent` piece), and a clause line at the column of no header is xoxo's error.
`@ ` before a nested header needs nothing: the rewritten line is filled to the
keyword's column.

Cost: one more field per stack entry (the keyword column next to Python's width) and
one piece. Not "lots of complexity": `@ ` before a compound header is rare (keywords
are P already), and the rule is the same as for nested headers.

**Recommended**: as above (decision 104, yes (light)).

### Q5. The REPL, highlighting, completion, errors

- `continuation_indent` after a line ending with a header colon: the column of that
  colon's header plus four, unless the last line is already past it (decision 103 (b);
  (a) would keep the line's indentation plus four). For a same-line clause the column
  of the header it binds to (`if a: for f in fs: g(f) else:` → 10). It needs
  `nesting`'s binding: a helper on scanner tokens.
- Alt+Enter after a complete line (`@ if a: x()`) keeps the line's indentation; the
  user types the two spaces. No auto-dedent (none today).
- `status`: unchanged rules; `if a: x() else:` is `INCOMPLETE`; the U clause word is a
  scanner error, so `INVALID` (live); the column errors come from the plan, at Enter,
  as decision 93's did.
- Highlighting: a same-line clause starts a statement (`STMT_P`), so its keyword is
  `p.keyword` by the existing rules; the U word error gets `error`.
- Completion: after `else: ` the context is a statement start. jedi's shadow (decision
  96) renders the line's headers one level deeper each; a same-line clause must go at
  its header's level, after a body (`pass`), and drop the headers it closes.
- Error spans: the clause keyword (E1, E2, E4), the first token of the block line (E3),
  the word (decision 105).

### Q6. The rewriting and its cost

- Decision 95 rewritten: a nest point becomes a newline, the line's indentation and
  spaces up to the nested keyword's column; a same-line clause becomes a newline and its
  header's indentation; a clause line bound to a `@ ` header gets that header's
  indentation. No tabs, no depths. With Q2 (b) Python sees the source's columns
  exactly, so its messages are about what the user sees.
- `syntax.nesting` is rewritten around one stack, like Python's indentation stack over
  the rewritten text (width, keyword column, indentation, the open statement), plus the
  accept table for same-line clauses. Its size stays near today's (~240 lines). The
  levels, slots and depths go; so do the `Shift` piece and decision 93's error.
- Limit: a block indented with tabs under a nested header gets Python's `TabError`
  (`if a: for f in fs:` ⏎ `\t\tg(f)`: column 6 is spaces, the tabs disagree under
  Python's consistency check). M9's tabs avoided it. Recorded in A§19; a tab-indented
  user writes such a header on its own line.
- A nested header on a continuation line of a bracketed header (`if (a and` ⏎ `b): for
  …`) gets the column on its own physical line; Python reports it if that is not past
  the logical line's indentation.
- M9 rows that change meaning: the climb (`if a: if b: x()` ⏎ `else:` ⏎ `else:`), the
  ambiguous rows (now `if`'s or the loop's by column), `with … for …:` ⏎ 4-space block
  (decision 103), every `REWRITTEN` row (spaces, not tabs), the tab-indented block row,
  `@ if` with `else:` at column 0. Rows that keep their meaning: `if a: with lock: …` ⏎
  `else:`, `try: for …` ⏎ `except`, single-header lines, everything without a colon
  followed by a header.


## 3. SPEC text

Folded into S§2 "One-line blocks" (from the paragraph "A line of nested headers means"
to the end of the section), S§10's last bullet, S§15's settled sentence and the status
line, as committed with this note.


## 4. ARCHITECTURE changes

Folded in: §6.2 (pieces `Nest(span, indent)`, `Reindent`), §7.3 (a clause after a
statement; the clause word in U), §8.1 (rewritten), §9.2 (rows and the "Nested lines"
paragraph), §11 (the plan's errors), §12 (`continuation_indent`), §13.9 (same-line
clauses in the shadow), §17 (92, 93, 95 rewritten; 102–105), §18 (M12), §19 (the tab
limit).


## 5. Decisions for §17

| # | Topic | Decision | Confirm |
|---|---|---|---|
| 92 | Clause binding (rewritten) | Next line: by the keyword's column (Python); a line of nested headers reads as each header on its own line at its column, so a statement at a header's column is in the block that holds it. Not M9's climb. | yes (light): the note |
| 93 | Ambiguous `else` | Answered (2026-11-19): same line, the innermost header that takes it (Coconut, (a)); next line, the column (92). The error is removed. | no (author) |
| 95 | Lowering (rewritten) | Spaces up to the column instead of tabs: Python binds and checks; `Reindent` for clause lines bound to a `@ ` header. Tab-indented blocks under nested headers: `TabError`. | no |
| 102 | Clause on the same line | After a simple statement of a line with a header colon, no separator; `else` only with its colon; the innermost acceptor of the line; none: error. Not after a U statement. | no (author); details yes (light) |
| 103 | Block after a nested line | Interim (b): indented past the column of the innermost header's keyword; `continuation_indent` = that column + 4. Option (a): past the line (M9), with a tab prefix for shallow blocks (T12.3b). | **yes (author)** |
| 104 | `@ ` and columns | A header's and a clause's column is the keyword's, after `@ `; `@ if a:` ⏎ `else:` is an error. | yes (light): the note |
| 105 | Clause words in a nested command | Error for an unquoted `else`, `elif`, `except`, `except*`, `finally` (colon or not) in a U list after a header colon on its line; hint `![…]`, next line, or quotes. Option: words (S§2's rule). | yes (light) |


## 6. Safe to build before the author answers

All of it. 92, 102 and 104 follow the note, the author's choice and Python's rule; 93
is answered; 95 is internal; 105 is a light error that can be dropped by deleting one
check. 103's interim (b) refuses exactly what (a) would accept, so (a) later changes no
working program; T12.3b builds (a) only if the author picks it. M9's rows that change
meaning are listed (Q6) and the author is the only user.


## 7. Tasks

As folded into `TASKS.md` "M12": T12.2 (scanner), T12.3 (the plan by columns and the
rewriting), T12.3b (only if 103 is answered (a)), T12.4 (REPL, highlighting,
completion), T12.5 (docs, e2e, end to end).


## Appendix: probes

xoxo at `2967a7c` (`xoxo -c`, temp HOME):

```
@ if False: print(1) ⏎ else: print(2)            → 2
@ if False: print(1) ⏎   else: print(2)          → unexpected indent
if True: if False: print(1) else: print(2)       → invalid syntax at `else`
if True: for f in [1]: print(f) ⏎ else: …        → decision 93's error
if False: if False: … ⏎ else: e1 ⏎ else: e2      → e2 (the climb)
if True: for f in [1]: print(f) ⏎ (15 sp) else:  → unexpected indent
```

`--dump tokens` of `if a: if b: x() else: y()`: `else` and `:` are plain `PY` tokens of
`x()`'s statement; of `if a: $ echo hi else: y()`: `else:` is a `W_TEXT`.

`ast.parse` (3.14) of the rewritten shapes: `if a:⏎      for f in fs: g(f)⏎      else:
y()` OK (the loop's); `⏎else: y()` OK (the `if`'s); `⏎      h()` OK (sibling);
`⏎   else:` IndentationError "unindent does not match any outer indentation level"; a
4-space block under a `for` at column 20: the same IndentationError; a `\t\t` block
under a `for` at column 6: TabError; `v = 1 if c else :` SyntaxError "expected
expression after 'else'".

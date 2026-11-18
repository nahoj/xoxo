# One-line nested blocks: design (T9.1)

Written 2026-11-18 by the T9.1 design session (Opus), in parallel with T9.0a–c. No code
was changed. Sources: S§2 "One-line blocks", decision 38, A§7–§13, Coconut's
"Statement Nesting" (`../coconut/DOCS.md`, line 3020) and its grammar
(`coconut/compiler/grammar.py`: `suite := ':' (block | stmt)`), and probes:
Coconut 3.2.0 on Python 3.12 (in a scratch venv), xonsh 0.25.0 (`--no-rc`), and xoxo at
`826ea2f` (T9.0a) with a temp `HOME`/`XDG_*`/`TMPDIR`. The probe results are in the
appendix.

Decisions 91–96 (A§17; T9.0 added none). Decisions **93** and **94** need the author;
the rest are "yes (light)" or "no".

Folded into the project by the T9.1 commit: SPEC §2, §10, §14, §15 and its status line
take §3 below for decisions 91, 92, 93 (interim) and 95, without the sentence on the
mode after a colon (decision 94: its interim is today's behaviour, so SPEC is unchanged
there); ARCHITECTURE takes §4 and §5; TASKS takes §7; XONSH.md's rows wait for T9.8.
This note keeps the reasoning, the alternatives and the probes.


## 1. Summary and examples

A compound statement header may be followed on its line by another compound statement,
whose colon may again be followed the same way (Coconut). Nothing else changes: the
rest of a line after a header colon is inside that header's block, as it already is for
Python's one-line bodies (`if a: x()`), so it is read with the rules of an indented
line (P by default, `$ ` for a command, `;` with decision 53). A clause on the next
line (`else`, `elif`, `except`, `finally`) belongs to the innermost header of the line
that can take it. Under the hood the line is rewritten to indented Python before
`ast.parse` (decision 95), so Python still parses every block.

| Line(s) | Meaning |
|---|---|
| `with open(p) as fh: for line in fh: print(line.rstrip())` | `with` → `for` → `print`, as three indented lines |
| `def tidy(d): for f in Path(d).iterdir(): if f.name.endswith("~"): f.unlink()` | three levels in a function |
| `for f in files: if f.suffix == ".py": $ wc -l @(f)` | a command per `.py` file; `$ ` is needed, as on the next line |
| `for f in files: rm @(f)` | error "an expression statement must be a call" at `rm @(f)` (Python `rm @ (f)`), hint `$ ` (as today; decision 94 (b) would run `rm`) |
| `if $ test -d build: $ cd build; make` | both commands in the `if`'s block: after `;`, the mode of the previous statement (decision 53) |
| `if $ test -d build: cd build` | error: `cd build` is Python there (as today; 94 (b) would run it) |
| `if a: x(); y()` | both in the `if`'s block (Python) |
| `if a: if b: x(); y()` | both in `if b`'s block (Coconut) |
| `if a: x(); if b: y()` | error: a compound statement cannot follow `;` (Python, Coconut) |
| `if a: if b: x()` ⏎ `else: y()` ⏎ `else: z()` | first `else`: `if b`'s; `if b` is then complete, so the second is `if a`'s |
| `if a: with lock: n += 1` ⏎ `else: n -= 1` | `with` takes no `else`: `if a`'s |
| `try: for f in stale: f.unlink()` ⏎ `except FileNotFoundError as e: print(e)` | the `except` of the `try` (the `for` cannot take it) |
| `if a: for f in fs: g(f)` ⏎ `else: y()` | error (decision 93): the loop's `else` (Coconut) or the `if`'s? |
| `with open(p) as fh: for line in fh:` ⏎ `    n += 1` ⏎ `    print(n, line)` | the indented block belongs to `for`, the innermost header |
| `for x in xs: match x:` ⏎ `    case 1: one()` ⏎ `    case _: other()` | the cases are the block of `match` |
| `else: for f in fs: g(f)` (a clause line) | a clause may hold nested headers after its own colon (Coconut's `else: match …:`) |
| `if a: else: b()`, `if a: x() else: y()` | error: `else` starts its own line |
| `match x: case 1: f()` | error: the cases of `match` go on the next lines |
| `if a: @cache` | error: a decorator starts its own line |


## 2. The questions

Each: options, consequences, recommendation. "Coconut" means Coconut 3.2.0 as probed.

### Q1. Which headers nest

- (a) **Every compound header** may follow a colon on its line: `if`, `while`, `for`,
  `with`, `try`, `def`, `class`, `match`, and `async def`/`for`/`with`; a clause line
  (`elif`, `else`, `except`, `except*`, `finally`, `case`) may be followed after its
  own colon. Coconut's grammar does exactly this (`suite := ':' (block | stmt)`), except
  that its `case` and `match … in` bodies take simple statements only.
- (b) Only the control-flow headers (`if for while with try`), not `def`/`class`.
  Python already allows `def f(): return x` and `class A: pass`; Coconut nests them; an
  exclusion is one more rule to learn.
- Special cases, same in Python and Coconut: `match …:` must end its line (its block
  holds the `case` lines; `match x: case 1: f()` is an error in both); `case` starts its
  own line, in that block. Decorators start their own line (Python); Coconut oddly
  accepts `if a: @dec⏎def f(): …` (the `def` at the outer indentation ends up in the
  `if`), which xoxo does not adopt. `match` takes no `else` (Coconut's own `match … in`
  does; xoxo's `match` is Python's).
- A `case` body may nest in xoxo (`case 1: if a: f()`), unlike Coconut: one uniform
  rule for every colon, and no Python program changes (it was an error).

**Recommended: (a)** (decision 91, yes (light)).

### Q2. What may follow a colon (the last one included)

- (a) Python's rules plus Coconut's: nothing (a block follows on the next lines), a
  comment, simple statements separated by `;` (optionally ending with `;`), or one
  compound statement. U statements are statements: `$ cmd`, and `;` lists read with
  decision 53. Not allowed after a colon or a `;`: a clause (`elif else except finally`),
  `case`, a decorator; not allowed after a `;`: a compound statement; not allowed after
  the colon of `match`: anything.
- Each "not allowed" was already an error (Python's "invalid syntax", with the caret
  mapped); M9 makes them scanner errors with their own message, shown while typing
  (§12.1's `error` class) and making `status()` `INVALID`.

**Recommended: (a)** (decision 91).

### Q3. The mode of a statement after a header colon

Today (MVP, A§7.2): "any statement … after a `HEADER_COLON` on the same line has
default P", and the §7.3 rules (sigils, keywords, assignment, call) still apply; after
`;`, decision 53. Nesting only makes more colons.

- (a) **P after every colon, at any depth** (the MVP's rule, unchanged). The rest of the
  line is inside a block, and S§2 says blocks are P. Moving a one-line body to the next
  line keeps its meaning. P2's assignment-target errors do not apply (they need default
  U: `if a: x: int = 1` and `if a: a, b = b, a` are Python). A command takes `$ `:
  `for f in fs: $ rm @(f)`; `if $ test -d x: $ cd x; make` (decision 53 makes `make`
  U). The highlighting shows `rm` as a Python name while it is typed, and the effect
  rule gives the hint `$ ` on Enter.
- (b) **U after a colon on a line whose own default is U** (a top-level line of a U
  file); deeper lines and indented blocks stay P. `for f in fs: rm @(f)` and
  `if $ test -d x: cd x` run commands, as in bash (and as xonsh's guess does:
  `if True: ls /etc/hostname` runs `ls` there). Consequences: a body changes mode when
  moved to the next line; P2's target errors apply in one-line bodies
  (`if a: a, b = b, a` needs `@ `); `if a: x |> f` changes meaning (P: `f(x)`; U: runs
  `x` and passes its output); `def f(): x |> g` at top level would be U; completion
  offers commands there. Most Python one-line bodies keep working (keywords,
  assignments, calls, `return`, `raise` are P by the §7.3 rules).
- (c) U after every colon: also function and loop bodies on deeper lines. Breaks
  "blocks are P".

**Recommended: (a)**: Python and Coconut agree, it is what xoxo does today, and S§2's
"marked code can be moved in and out of blocks unchanged" extends to unmarked code.
(b) is a real alternative with a shell argument; it changes the meaning of some
programs, so it is the author's (decision 94). Either way the nesting work is the same:
the default is set in one place (`scan_p._header_colon`).

### Q4. `;` in a nested body

- (a) Python and Coconut: every `;`-separated statement after the last colon belongs to
  the innermost block: `if a: if b: x(); y()` puts `y()` under `if b`. A compound
  statement after `;` is an error.
- (b) `;` closes the innermost block (`y()` under `if a`): no precedent, and `;` would
  mean "dedent".

**Recommended: (a)** (decision 91; nothing to build beyond the error of Q2).

### Q5. Clause binding (`elif`, `else`, `except`, `finally`, `case`)

- Clauses never share a line with what precedes them (`if a: x() else: y()`,
  `if a: else: b()` are errors in Python and Coconut). A clause line may hold nested
  headers after its own colon (Coconut's `else: match …:`). `case` is not a clause that
  binds: it is a line of its `match`'s block (Python), so it never follows a colon.
- A clause line at the indentation of a line of nested headers binds:
  - (a) **to the innermost header of that line that can take it** (Coconut, checked;
    C's dangling `else` for `if`). Headers that cannot take it are skipped (`with`,
    `def`, `class`, `match`, a statement that already has its `else` or `finally`), so
    a chain of clause lines climbs outwards: `if a: if b: x()⏎else: y()⏎else: z()`.
    `elif` behaves like `else`: `if a: if b: x()⏎elif c: y()` is the inner `if`'s.
    `except`/`finally` go to the innermost `try`. A clause no header accepts is
    Python's error (`with a: b()⏎else: c()`: "invalid syntax" at `else`).
  - (b) strict: to the innermost header, an error when it cannot take it. Rejects the
    unambiguous `if a: with lock: n += 1⏎else: n -= 1` and the climb.
- The clauses of the innermost header's block on the next lines are inside that block,
  as in Python: an `else` indented like the block binds within the block.

**Recommended: (a)**, the S§2 sentence made precise (decision 92, yes (light): S§15
already lists "`else` binds to the innermost header" as settled).

### Q6. The ambiguous `else` (part of Q5)

`else` is the one clause several kinds take: `if`/`elif`, `for`, `while`, and `try`
after an `except`. When the innermost acceptor is not an `if` and an outer header of
the same line also takes `else`, a reader may expect either:

```
if a: for f in fs: g(f)
else: y()          # Coconut: the loop's else; a shell user expects the if's
```

- (a) Coconut: the innermost acceptor, whatever it is (here, the loop's `else`).
- (b) **An error** when the innermost acceptor is a `for`, `while` or `try` and an outer
  header of the same line also accepts `else`; message "this `else` would belong to the
  `for` loop, not to the `if`", hint "write the `for` on its own line for the loop's
  `else`, or the body of the `if` on the next lines". `if` inside `if` keeps the
  dangling-else rule (Q5), and an unambiguous loop `else` stays
  (`with f() as g: for x in g: h(x)⏎else: z()`: `with` takes no `else`).
- (c) C's: only an `if` takes the `else` of a nested line; a loop on a nested line never
  has one. Silently differs from Coconut.

`except` and `finally` can also have two acceptors (`try: try: x()⏎except A: y()⏎except B: z()`),
but then the outer `try` is left without a handler and Python reports it, so nothing
runs with a meaning the user did not write: no extra rule.

**Recommended: (b)**, interim and proposal: "fail loudly instead of guessing"
(XONSH.md's *safety*), and both (a) and (c) remain possible later without changing a
working program (A§1 principle 5). It picks between real alternatives: **decision 93,
for the author**.

### Q7. Indentation of a following line

- (a) Coconut: when a line ends with a header colon, the indented lines after it are the
  block of its **innermost** header; they are indented deeper than the line itself, by
  any amount (Python's rule). A line back at the line's indentation is a new statement,
  or a clause (Q5). A deeper line after a line that does not end with a colon is
  "unexpected indent"; a line between two levels is "unindent does not match any outer
  indentation level", both Python's own errors.
- (b) Ask for one indentation step per header (`with …: for …:` then 8 spaces): reads
  like the expanded Python, but no language does it and it fights the REPL's
  continuation (four spaces more than the line).

**Recommended: (a)** (part of decision 92).

### Q8. The REPL's `status()`

Nothing changes (checked against the code): `if a: for b in c:` is `INCOMPLETE` (its last
significant token is a `HEADER_COLON`) and `continuation_indent` gives the line's
indentation plus four spaces; the input then ends with an empty line, as any block.
`if a: if b: x()` is `COMPLETE` (review P9, as `if a: x()`): a clause on the next line
needs Alt+Enter. The errors of decision 91 make `status()` `INVALID` (accepted, so the
error shows): `if a: else: b()` (today `COMPLETE`, then Python's error) and `if a: @dec`
(today `INCOMPLETE`, waiting for a `def`).

**Recommended: as today**, rows only (no decision).

### Q9. Errors, positions, the posmap

- Scanner errors (decision 91): carets on the offending keyword (`else`, `case`, the
  `if` after `;`, the `@` of a decorator), or on the first word of a statement after the
  colon of `match`.
- Nesting plan error (decision 93): caret on the `else`, message naming the loop's line.
- Python's own `SyntaxError`s in the rewritten text: mapped by `PosMap`, which works on
  offsets, so the inserted line breaks are harmless. **But** Python's messages that name
  a line (`expected an indented block after 'for' statement on line 2`) name a
  rewritten line, and so do the warnings of `ast.parse` (`<unknown>:2: SyntaxWarning:
  "\d" is an invalid escape sequence`). Both bugs exist today: a trailing value pipe
  joins two lines (probe below). M9 maps them (T9.3).
- Run-time errors: node positions are mapped, so tracebacks and `co_positions` carets
  point into the one source line; several statements of the line share it, and the
  carets tell them apart (as for `;` today). `CommandError` in a nested body at the
  prompt is "in a block" (A§11): the line and carets.

**Recommended**: as above; part of decision 95 (no).

### Q10. Completion contexts and the jedi shadow

- Contexts: checked with `--complete`: after each colon the analysis already sees a
  statement start: `Py(Names)` (`if a: for f in fs: pri¦`), `CmdName` after `$ `
  (`if a: if b: $ gi¦`), `CmdArg` (`if a: for f in fs: $ wc -l ¦`). No change; rows.
- The shadow's walk-back and value-pipe chains stop at a `HEADER_COLON`
  (`_BOUNDARY_TOKENS`): right, the primary never crosses a colon.
- A name bound by a header of the same line is not in the namespace:
  `for p in ps: p.na¦` and `with open(p) as fh: for line in fh: print(line.st¦` give
  "python: `line` is not defined, so its attributes are unknown" today. Options:
  - (a) nothing (as M8);
  - (b) the shadow carries the line's headers as indented Python
    (`for p in ps:⏎    p.na`), and a plain chain whose first name a header binds goes
    to jedi instead of the static path. Still a function of the text (P1), source only
    (P2). The INTENT's own example gets `strip`, `startswith`…;
  - (c) also the headers of earlier lines that enclose the cursor
    (`for p in ps:⏎    p.na¦`), which needs the block structure of the buffer.

**Recommended: (b)**, as a separate task that can be dropped (decision 96, yes
(light)); (c) goes to A§20.

### Q11. Highlighting and checkpoints

- A nested line stays **one logical line and one checkpoint window**: checkpoints are
  line starts reached through a `NEWLINE` with only `MODULE` on the stack (A§7.1);
  nesting adds no frame and no state that crosses a line. The clause binding is not
  scanner state: it lives in the parser's pass (A§8.1), which runs on Enter only. The
  new scanner state of decision 91 (what ended the previous statement of the line) is
  reset at every line start, like `statement_mode`, so it is not part of a checkpoint.
- Classes: a statement start after a colon already resets the reading (`STMT_P`), so
  keywords after a colon are `p.keyword`; `_soft_keyword_starts` finds the colon of its
  own statement, so `for x in xs: match x:` gives `match` the keyword class and
  `if a: match = 3` a name. Command position after `$ ` is the U list's. The errors of
  decision 91 get the `error` class. No change; rows (T9.6). F1 and F8 unchanged.

**Recommended**: as above (no decision).

### Q12. Lowering

- (a) **Rewrite to indented Python before `ast.parse`.** A pass over the tokens
  (`syntax.nesting`, A§8.1) gives each logical line a *depth* (the number of virtual
  levels before it) and each nest point (a header colon followed by a compound
  statement) the depth of what follows. The parser turns them into two new pieces;
  `prewrite` writes a nest point as a newline plus that many leading **tabs** plus the
  line's own indentation, and prefixes every later line of the same block (and every
  clause line that binds to an inner header) with its depth in tabs. Python then parses
  the blocks and reports indentation errors itself. Coconut compiles the same way (to
  indented text).
- (b) **Build the nesting in the parser**: xoxo reads block structure (indentation,
  clauses) into statement nodes, parses each header separately (`if a: pass`) and
  assembles the Python AST. Breaks A§1 principle 2 ("Python parses Python"),
  duplicates Python's indentation and tab rules, and replaces Python's indentation
  errors with xoxo's.
- (c) Rewrite only the nested line, with spaces between the line's indentation and its
  block's: fails when a block is indented by fewer columns than the line has inner
  headers, and a later line at an intermediate width would silently land on a virtual
  level (a different reading instead of "unindent does not match").

Why tabs in (a): Python measures indentation with tabs to the next multiple of 8 and
checks that tabs to 1 give the same order. A tab at column 0 adds exactly 8 and 1 to
every width it precedes, so prefixing a line with `d` tabs shifts it uniformly in both
measures: every comparison among lines with the same prefix is kept, and the virtual
levels fall strictly between a line and its block whatever the source uses (spaces or
tabs). Errors of the source (an inconsistent dedent, a `TabError`) stay errors at the
same lines. Checked with `ast.parse` (appendix). A text with no nest point gets no
piece, so its rewriting is exactly today's.

**Recommended: (a)** (decision 95, no).

### Q13. Groups, captures, value pipes, effect and display

- A header colon is only recognized at bracket depth 0 of a header statement (A§7.4),
  or as the `:`+whitespace that ends a U form in a header (`if $ test -d x: …`). Inside
  `$(…)`, `![…]`, `!(…)`, groups and `@(…)` there are lists or expressions, never
  headers, so nothing nests there. Value pipes in a header (`for f in $(ls) |>
  .split(): …`) and captures in a nested body work as on separate lines; a trailing
  `|>` that continues a nested line is a continuation, not a logical line start.
- Effect and failure rules (A§9.5) follow the AST: everything after a colon is in a
  block, so "elsewhere" applies, at the prompt too (as for `if a: $ make` today): the
  effect rule, `O.check` of the last command, no display. Unchanged.

**Recommended**: no change (no decision).

### Q14. The xonsh difference

xonsh rejects `if True: if True: print(1)` (`SyntaxError: code: if`), and runs
`if True: ls /etc/hostname` as a command (its guess). XONSH.md rows:

- §8, replace the "One-line nested blocks" row:

  `| One-line nested blocks | a syntax error (one compound statement per line, as Python) | `with open(p) as fh: for line in fh: print(line)`; `if a: if b: x()` then `else:` on the next line binds to the innermost header that can take it (S§2, decisions 91–93) [M9] |`

- §2, "Command inside a block": add "also after a header colon on the same line:
  `for f in fs: $ rm @(f)` (xonsh guesses there too: `if x: ls` runs `ls`)". If the
  author picks 94 (b), this row changes for the top level.

### Q15. Found along the way (both fixed in M9)

- Python's messages and `ast.parse`'s warnings name rewritten lines (Q9): a latent bug of
  the value-pipe line join, which nesting would make common. T9.3.
- `if a: \⏎    if b: x()`: after a header colon the statement start is classified at
  the backslash (the `STMT_P` comes before the `CONT`), so `if b:` is plain Python and
  its colon is not a header colon. The classification should skip a backslash-newline
  as it skips blanks. T9.2.


## 3. SPEC draft text

As committed in T9.1, SPEC differs from this draft in four points: the sentence on the
mode after a colon and the `if $ test -d build:` example are left out (decision 94: its
interim is today's behaviour, and the author decides it); one sentence states decision
95's meaning ("a line of nested headers means what the same headers mean on lines of
their own, each indented one level more than the one before"); each rule carries its
decision number, 93 as "(interim, decision 93)"; §14 takes the lines below.

### §2, replace the "One-line blocks" paragraph (from `**One-line blocks.**` to the end of its second code block)

````
**One-line blocks.** The colon of a compound statement header may be followed
on the same line by simple statements separated by `;` (Python), or by another
compound statement (Coconut), whose colon may again be followed the same way:

```
with open(p) as fh: for line in fh: print(line.rstrip())
def tidy(d): for f in Path(d).iterdir(): if f.name.endswith("~"): f.unlink()
```

Any compound header may stand there (`if`, `while`, `for`, `with`, `try`,
`def`, `class`, `match` and the `async` forms), and a clause line may hold one
after its own colon (`else: for f in fs: g(f)`). The rest of a line after a
header colon is inside that header's block, so each statement there is read as
at the start of an indented line: P by default, U after `$ `, and after `;` in
the mode of the previous statement:

```
for f in files: if f.suffix == ".py": $ wc -l @(f)
if $ test -d build: $ cd build; make
if a: if b: x(); y()           # x() and y() are both in the block of `if b`
```

A compound statement cannot follow `;` (`x(); if a: y()`), as in Python. After
a colon or a `;`, a clause (`elif`, `else`, `except`, `finally`), `case` and a
decorator are errors: they start their own line. Nothing follows the colon of
`match`: its `case` lines come in its indented block.

When a line ends with a header colon, the indented block on the next lines
belongs to the innermost header:

```
with open(p) as fh: for line in fh:
    n += 1
    print(n, line.rstrip())
```

A clause line at the indentation of a line of nested headers belongs to the
innermost header of that line that can take it, as in Coconut and C. Headers
that cannot take it are skipped (`with`, `def`, `class`, `match`, and a
statement that has its `else` or `finally` already):

```
if a: if b: x()
else: y()                      # else of `if b`
else: z()                      # `if b` has its else: else of `if a`

if a: with lock: n += 1
else: n -= 1                   # `with` takes no else: else of `if a`

try: for f in stale: f.unlink()
except FileNotFoundError as e: print(e)
```

An `else` that this rule gives to a loop or a `try` while an outer header of
the same line could take it too is an error (decision 93): write the loop on
its own line for the loop's `else`, or the body of the `if` on the next lines
for the `if`'s.

```
if a: for f in fs: g(f)
else: y()                      # error: the `for`'s else, or the `if`'s?
```
````

### §2, the default mode paragraph

After "The default mode is **U at top level** and **P inside a block** (including
function bodies)." add: "The rest of a line after a header colon is inside that block
(One-line blocks, below)."

If the author picks decision 94 (b), this sentence becomes: "The rest of a line after a
header colon is inside that block, but keeps the default of the line it is on: at top
level, `for f in fs: rm @(f)` runs `rm`." and the One-line blocks examples change
(`$ ` dropped where the line is top level).

### §10, the last bullet

"Blocks use Python's indentation rules; continuation lines are exempt. After a line of
nested headers, an indented block belongs to the innermost one (§2)."

### §14, add after `while not $ ping …`

```
with open(p) as fh: for line in fh: print(line.rstrip())
for f in Path("src").rglob("*.py"): if f.stat().st_size > 100_000: $ wc -l @(f)
if $ test -d .git: for f in $(git ls-files) |> .splitlines(): $ wc -l @(f)
```

### §15, "Settled so far"

Replace "`else` binds to the innermost header" by "a clause after a line of nested
headers binds to the innermost header that can take it (§2)".

### Status line at the top

"Amendments since 0.4 are decisions 41 and 51–61" → "decisions 41, 51–61, 91–93 and
95" (94 and 96 change nothing in SPEC), and a mention of one-line nested blocks.


## 4. ARCHITECTURE changes

Status line: "After T9.1 (2026-11-18, M9 designed): §5, §6.2, §7.2–§7.4, §7.6, §8 (new
§8.1), §9.1, §9.2, §9.5, §9.6, §11, §12, §12.1, §13.1, §13.9, §15, §17 (38 updated, 91–96
new), §18, §19, §20."

### §5.1, §5.3

`syntax/nesting.py`: "M9: the depth of each line of nested headers and the binding of
clauses (§8.1); a pure function of the parser's tokens". `test_layers.py` lists it
(stdlib + `syntax`).

### §6.2 (P side), two pieces

```python
class Nest:                        # (M9) the blanks between a header colon and the
    span: Span                     # compound statement after it on its line (and a
    depth: int                     # backslash-newline there); prewrite: a newline, `depth`
    indent: str                    # tabs, then the line's own indentation (`indent`)
class Shift:                       # (M9) zero-width, at the start of a logical line whose
    span: Span                     # depth is > 0; prewrite: `depth` tabs
    depth: int
```

`PRegion.pieces` becomes `tuple[Text | Hole | Pipe | Guard | Nest | Shift, ...]`; only
a `module` region has them.

### §7.2, after "Any statement inside an indented line or after a `HEADER_COLON` on the same line has default P."

"(Decision 94; that statement may itself be a compound statement, M9.) Nested lines add
no frame and no scanner state that crosses a line: the binding of clauses is the
parser's (§8.1)."

### §7.3, a paragraph after rule 7

**After a colon or a `;` (M9, decision 91).** `ScanState.after_stmt` is the token that
ended the previous statement of the line (`HEADER_COLON` or `SEMI`; anything after a
statement-ending `&` is an error already, review P5) and, for a colon, the header it
ended (`match`); a line start resets it (so it is not part of a checkpoint, like
`statement_mode`). Errors, with the keyword (or the `@`) as span:

- at the `HEADER_COLON` of a statement that started after a colon or a `;`, whose
  header is a clause (`elif`, `else`, `except`, `finally`) or `case`: "`else` starts
  its own line", hint "put it at the start of the next line, at the indentation of its
  header" (`case`: "`case` starts its own line, in the block of its `match`");
- at the `HEADER_COLON` of any header statement that started after a `;`: "a compound
  statement cannot follow `;`", hint "start it on its own line";
- a decorator (`DECORATOR_AT`) after a colon or a `;`: "a decorator starts its own
  line";
- any statement after the colon of a `match`: "the cases of `match` go on the next
  lines", hint "end the line after `match …:`".

The first two are decided at the colon, not at the keyword: `match`, `case` are soft
keywords, and `if a: case(x)` or `x = 1; match(y)` are calls (rule 5 makes the
statement P with a header; only a `HEADER_COLON` makes it one). A backslash-newline after
a header colon (or a `;`) is skipped like blanks before the statement is classified
(T9.2: before, `if a: \⏎ if b: x()` classified the backslash and read `if b:` as plain
Python).

### §7.4, the header colon bullet

Append: "That statement may itself be a compound statement (S§2 one-line blocks, M9);
its header colon is found the same way."

### §7.6

Add the diagnostics of §7.3's new paragraph to the list of scanner diagnostics.

### §8.1 Nested lines (`syntax.nesting`, M9), new

S§2's one-line blocks are lowered by giving Python an indented text (§9.2, decision 95):
each compound statement that follows a header colon on its line goes on a line of its
own, one level deeper, and the lines that belong to it move with it. Python's parser
still reads the blocks and reports indentation errors; xoxo decides only where each
line goes, which Python cannot know (the header a clause on the next line belongs to).
`plan(text, tokens) -> NestPlan` is a pure function of the parser's tokens (no `CONT`);
the parser calls it once per module and turns its answer into `Nest` and `Shift` pieces
(§6.2). It never decides a mode.

- **Lines.** Logical lines are the token runs between `NEWLINE` tokens, which the scanner
  emits at module level only (a newline in a form or a group is a `SEMI`; in brackets or
  strings it is no token or part of one). Blank and comment-only lines are skipped. A
  line's width is that of its `INDENT`'s text, tabs to the next multiple of 8 (Python's
  rule; the token's value counts characters), 0 without one. Its statements are its
  `STMT_U`/`STMT_P` markers; each follows the line start, a `SEMI` or a
  `HEADER_COLON`. A statement is a header when it has a
  `HEADER_COLON`; its kind is its first word (`async` and the next).
- **Depths.** Every line gets a depth (virtual levels before it). A statement that
  follows a header colon and is itself a header is a *nest point*, one level deeper
  than the header before it.
- **Levels.** A stack, like Python's indentation stack, holds per width in use: `width`,
  `base` (the depth of an ordinary line there), `slots` (the headers still open at that
  width, outermost first, each with its kind, its last clause and its depth),
  `open_block` (the last line there ended with a header colon, a comment aside) and
  `inner` (the depth of that line's innermost header).
- **Per line.** Pop the levels wider than the line. If it is wider than the top, it
  opens a level whose base is the top's `inner` if the top's `open_block`, else the
  top's base (Python then reports "unexpected indent"). On the current level:
  - a line whose first statement is a clause (`elif`, `else`, `except`, `except*`,
    `finally`) binds to the innermost slot that accepts it (table); its depth is that
    slot's; the slots after it are dropped and the clause becomes that slot's last
    clause. No slot accepts it: depth = base and the clause is the line's first header
    (Python reports the error);
  - any other line: depth = base; the slots become the line's first statement if it is
    a header, else none;
  - each nest point of the line: depth = the previous header's + 1, appended to the
    slots;
  - record a `Shift` for the line when its depth is > 0, and a `Nest` for each nest
    point (the depth of the statement after the colon, and the line's indentation text).
- **Accept table** (a statement's kind and last clause → the clauses it takes):

  | Statement so far | Takes |
  |---|---|
  | `if`, `if … elif` | `elif`, `else` |
  | `for`, `async for`, `while` | `else` |
  | `try` | `except`, `except*`, `finally` |
  | `try … except` | `except`, `except*`, `else`, `finally` (Python checks the `*`) |
  | `try … else` | `finally` |
  | `with`, `async with`, `def`, `async def`, `class`, `match`, `case`, and a statement after its `else` or `finally` | nothing |

- **Decision 93 (interim).** An `else` whose slot is a `for`, `async for`, `while` or a
  `try` while an outer slot of the level also accepts `else` is an error at the `else`:
  "this `else` would belong to the `for` loop of line N, not to the `if`".
- **Output.** `NestPlan(nests: Mapping[int, tuple[int, str]], shifts: Mapping[int, int],
  diagnostics)`: `nests` maps the token index of a header colon that is a nest point to
  (depth, line indentation); `shifts` maps the index of the first token of a logical
  line (its `INDENT`, else its statement marker) to its depth, when > 0. A text with no
  nest point has an empty plan, and lowering is then exactly as before M9.

Example (`→` is a tab of the rewritten text):

```
if a: if b: x()          if a:
else: y()                →if b: x()
else: z()                →else: y()
                         else: z()

if a: for x in xs:       if a:
    f(x)                 →for x in xs:
    g(x)                 →    f(x)
h()                      →    g(x)
                         h()
```

### §9.1

Add: "`ast.parse` runs under `warnings.catch_warnings(record=True)`; each warning is
issued again with `warnings.warn_explicit` at the source name and the source line of
its rewritten line (T9.3), so the user's filters apply and the place is right."

### §9.2, table rows and a paragraph

| Source | Rewritten to |
|---|---|
| `Nest(span, depth, indent)` (M9) | `"\n" + "\t" * depth + indent` |
| `Shift(span, depth)` (M9) | `"\t" * depth` |

"Nested lines (M9, decision 95). The tabs are virtual levels (§8.1). A tab at column 0
adds 8 to a width under Python's tab rule and 1 under its consistency check, so
prefixing `d` tabs shifts every width uniformly: the comparisons Python makes among the
lines of a block are those of the source, and the virtual levels fall strictly between
a line and its block whatever the source indents with. The source's own indentation
errors stay errors at the same lines. Both pieces are `PosMap.replace` entries (a
`Shift` has an empty source span, as the parentheses of an `expr` region). Python's
messages name rewritten lines (`expected an indented block after 'for' statement on
line 2`): `map_syntax_error` replaces each `line N` by the source line of the start of
rewritten line N (T9.3; the value-pipe join of lines had the same bug since M6)."

### §9.5

Add: "Everything after a header colon is in a block (M9 changes nothing here): a nested
statement typed at the prompt is 'elsewhere'."

### §9.6, examples

```
with open(p) as fh: for line in fh: print(line.rstrip())      (script)
  with open(p) as fh:
      for line in fh:
          print(line.rstrip())

if a: if b: x()
else: y()
  if a:
      if b:
          x()
      else:
          y()

for f in fs: if f.is_file(): $ wc -l @(f)                     (script)
  for f in fs:
      if f.is_file():
          O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))
```

### §11

Rows: "Nesting plan (decision 93) | `syntax.nesting`, raised by the parser | same
format"; and under "Python syntax error in a P region": "`line N` in the message mapped
to the source line (M9)".

### §12, the `status(text)` bullet

Append: "A line of nested headers follows the same rules (M9): `if a: for b in c:` is
`INCOMPLETE` and the next line gets four spaces more than the line; `if a: if b: x()` is
`COMPLETE` (P9). The errors of decision 91 make it `INVALID`."

### §12.1

Append to "Classes": "After a header colon (M9) the reading restarts at the statement
marker as at a line start: keywords, soft keywords (`for x in xs: match x:`), command
position after `$ `. A nested line is one checkpoint window (decision 90); nesting adds
no checkpoint and no frame."

### §13.1

Append: "After each header colon (M9) the analysis sees a statement start (§7.3):
`Py(Names)` in P, `CmdName` after `$ `."

### §13.9, a bullet after "Value-pipe stages (T8.6)"

"**Headers of the line (M9, decision 96).** When the statement at the cursor follows
header colons on its logical line, the shadow starts with those headers as indented
Python (each from its keyword to its colon, rendered like any range: placeholders, free
names; a clause header gets a dummy opener at its indentation: `if True: pass` before
`elif`/`else`, `try: pass` before `except`/`finally`, `match None:` before `case`; a
value pipe in a header is rendered as T8.6's stage assignments before it), then the
stage lines and the expression, one level deeper. The names the headers bind (read with
`ast` from the rendered headers followed by `pass`: `for` targets, `as` names,
parameters, `case` captures, `:=`) are not free names. A plain chain whose first name a
header of the line binds (`for p in ps: p.na⇥`) gets an `Expr` base with that shadow
instead of the static `Attr`, which would say the name is not defined. Still a function
of the text (P1), and source only (P2)."

### §15

Tree: `syntax/test_nesting.py` (M9: the plan, rows rendered with `→` for a tab);
`compiler/test_nested.py` (M9: the collapse property and the "no nest point, no change"
property).

### §17

Decision 38's row: Decision column, append "M9 designs them in T9.1: decisions 91–96."
New rows: §5 below.

### §18

"In / Statements": "one-line nested compound statements (M9)". "Out (later)": drop
"one-line nested compound statements" from the arrow-lambdas row. "After the MVP", the
M9 entry: "**M9 One-line nested blocks** (decision 38; designed in T9.1,
`NOTES/2026-11-18_nested-blocks-design.md`, decisions 91–96): scanner errors for what
cannot follow a colon or a `;` (§7.3), the nesting plan (§8.1), the rewriting to
indented Python (§9.2), Python's messages at source lines, rows for completion and
highlighting after header colons, and the line's headers in jedi's shadow (§13.9)."

### §19, a risk

"**Rewritten indentation (M9).** Python reads a nested line as several lines indented
with tabs the user never typed. Positions are mapped by offset and line numbers in
Python's messages and warnings by T9.3; a future Python message that quotes indentation
or columns of the rewritten text would read oddly (none known on 3.12–3.14). The
collapse property (§15) guards the equivalence with indented Python."

### §20

Completion: "the headers of earlier lines that enclose the cursor in jedi's shadow
(decision 96 (c))".


## 5. Decisions for §17

| # | Topic | Spec § / tag | Decision (M9) | Rationale | Confirm |
|---|---|---|---|---|---|
| 91 | Nested headers: which, and what may follow a colon | S§2 One-line blocks (M9) | Every compound header's colon may be followed on its line by nothing (a block), a comment, simple statements separated by `;` (Python), or one compound statement (Coconut): `if while for with try def class match` and the `async` forms, and after a clause's own colon. Scanner errors (live): a clause (`elif else except finally`) or `case` after a colon or a `;` ("starts its own line"); a decorator there; a compound statement after a `;`; anything after the colon of `match`. A `case` body may nest (Coconut's may not). | Coconut's grammar (`suite := ':' (block \| stmt)`, checked with Coconut 3.2.0) and Python's rules; each error was already Python's "invalid syntax". | yes (light) |
| 92 | Clause binding after nested headers | S§2, S§15 | A clause line at the indentation of a line of nested headers belongs to the innermost header of that line that accepts it (A§8.1's table): `with`, `def`, `class`, `match` and complete statements are skipped, so clause lines climb outwards; `elif` like `else`; an indented block after a line ending with a header colon is the innermost header's. A clause line may hold nested headers. | Coconut does exactly this (checked); C's dangling `else` agrees for `if`; S§15 already settles "`else` binds to the innermost header". | yes (light) |
| 93 | Ambiguous `else` | S§2 (M9) | Interim: an error when decision 92 gives an `else` to a `for`, `while` or `try` while an outer header of the same line also accepts it ("this `else` would belong to the `for` loop of line N, not to the `if`"; hint: the loop on its own line, or the `if`'s body on the next lines). Options: (a) Coconut: no error, the loop's or the `try`'s `else`; (b) the interim; (c) C's: only an `if` takes the `else` of a nested line. | `if a: for f in fs: g(f)⏎else: y()` reads as the `if`'s `else` to most readers and is the loop's in Coconut; the error keeps (a) and (c) open without changing a working program (A§1 principle 5). | **yes (author)** |
| 94 | Mode after a header colon | A§7.2 (SPEC unchanged: the interim is the MVP's rule) | P, as on the next line, at every depth; the §7.3 rules apply at each statement start; after `;`, decision 53. Options: (a) P (interim, the MVP's rule); (b) U after a colon on a line whose own default is U (top level of a U file): `for f in fs: rm @(f)` and `if $ test -d x: cd x` run commands, but a body changes mode when moved to the next line, P2's target errors apply in one-line bodies (`if a: a, b = b, a`), and `if a: x \|> f` changes meaning; (c) U after every colon. | Python and Coconut; S§2's "blocks are P" holds for the whole block; `$ ` is one keystroke and the highlighting shows the mode while typing. (b) is what a bash or xonsh user types first. | **yes (author)** |
| 95 | Lowering of nested lines | A§8.1, A§9.2 (M9) | Rewrite to indented Python before `ast.parse`: a nest point becomes a newline and leading tabs, one per virtual level, and the lines of its block (and clause lines bound to an inner header) get the same tabs; `syntax.nesting` decides the depths, Python parses the blocks and reports indentation errors. `PosMap` maps offsets; `line N` in Python's messages and the warnings of `ast.parse` are mapped to source lines. Not: building the blocks in the parser. | A§1 principle 2; a leading tab shifts every width uniformly under Python's tab rule and its consistency check; Coconut also compiles to indented text. | no |
| 96 | jedi: the line's headers in the shadow | A§13.9 (M9) | Interim: when the statement at the cursor follows header colons on its line, the shadow carries those headers as indented Python, and a plain chain whose first name a header binds (`for p in ps: p.na⇥`) goes to jedi instead of the static path's "`p` is not defined". Options: (a) nothing (the marker, as M8); (b) the interim; (c) also the headers of earlier lines that enclose the cursor. | the INTENT's own example (`with …: for …: print(line.st⇥`) gets candidates; a function of the text (P1), source only (P2). | yes (light) |


## 6. Safe to build before the author answers

**Verdict: the orchestrator's default is sound.** Build T9.2–T9.6 and T9.8 tonight, T9.7
if time allows, after T9.0c is committed (T9.2 and T9.7 touch files that T9.0b–c touch:
`scan_*`, `highlight.py`, `analyze_p.py`, `shadow.py`). T9.0c was committed as
`be19d37` before this note was folded in.

Uncontroversial (Python and Coconut agree, or no user-visible alternative):

- which headers nest, what may follow a colon or a `;`, and the new errors
  (decision 91): Coconut's grammar plus Python's rules; every new error was an error
  already;
- clause binding to the innermost acceptor, the climb, and the block after a line ending
  with a colon (decision 92): Coconut, C, and S§15's settled sentence;
- the mode after a colon (decision 94 (a)): nothing to build; it is today's behaviour,
  and nesting reuses whatever default the colon gives (one line in
  `scan_p._header_colon`);
- the lowering (decision 95), Python's messages and warnings at source lines (a bug fix,
  T9.3), the backslash after a colon;
- completion and highlighting rows (no expected code change);
- the line's headers in jedi's shadow (decision 96): completion only, light.

Waits for the author, built so that the answer is cheap:

- **93**: built as the error (interim (b)). If the author picks (a) Coconut, delete the
  check in `syntax.nesting` and flip its rows; if (c), the check becomes "skip loops and
  `try` for an `else` on a nested line". No working program changes either way, since
  the interim refuses exactly the disputed texts. The error's wording is final (not "not
  implemented yet"), because (b) is also the proposal.
- **94**: nothing to build now. If the author picks (b), one extra task (outlined after
  T9.7): `_header_colon` keeps the line's default instead of P when the line's default is
  U, P2's target rule then applies after a colon, rows in the scanner, completion and
  highlighting tables, SPEC and XONSH.md. It does change the meaning of some programs
  (`if a: x |> f` at top level), but none written in the meantime matter: the author is
  the only user.
- The SPEC text (§3 above) is the author's to accept; the decision rows carry it as "to
  confirm", as for M7–M8.

Not unwise, with one caution: the rewriting touches the core compile path (parser,
prewrite, posmap). The golden table, the "no nest point, no change" property and the
collapse property (T9.5) are what make it safe; they must land with the code, not
after.


## 7. Tasks T9.2 and later

To paste into `TASKS.md` under "M9", replacing "T9.2 and later (outline …)". The
checklist becomes:

```
- [ ] T9.2 Scanner: what may follow a header colon or a `;`
- [ ] T9.3 Python's messages and warnings at source lines
- [ ] T9.4 The nesting plan (`syntax.nesting`)
- [ ] T9.5 Nested lines lowered
- [ ] T9.6 Completion and highlighting after header colons
- [ ] T9.7 jedi: the line's headers in the shadow
- [ ] T9.8 M9 end to end
```

Milestone table, M9 row: Goal "M8 review fixes (T9.0a–c); Coconut-like one-line nested
blocks (S§2, decisions 91–96): scanner errors, the nesting plan, the rewriting to
indented Python, Python's messages at source lines, rows after header colons, the line's
headers in jedi's shadow." Exit criteria: "S§2's one-line blocks run as specified: the
SPEC §14 nesting lines in `xoxo -c` and at the prompt; the plan table and the collapse
property pass (seeds 1–6); tracebacks and syntax errors (with Python's `line N`) point at
the source; completion and highlighting rows after header colons pass; the suite,
`-m perf` (F1, F4, F8 unchanged) and seeds 1–6 of the scanner properties pass on 3.12
and 3.14; the manual scenarios pass."

Section text after the T9.0/T9.1 entries:

> Order: T9.3 is independent and may come first. T9.2 → T9.4 → T9.5 → T9.6 → T9.7 →
> T9.8. T9.7 is optional (decision 96, light): drop it if time is short, and T9.6's rows
> for header-bound names stay markers. Decisions 93 and 94 wait for the author; T9.4
> builds 93's interim (an error), and nothing is built for 94 (its interim is today's
> behaviour). If the author picks 94 (b), T9.4b below is added after T9.6.
>
> From T9.1 for M9 implementers: Python parses every block; xoxo decides only the depth
> of each line (`syntax.nesting`), and a text with no nest point must lower exactly as
> before (golden table unchanged). The scanner gains no state that crosses a line:
> checkpoints and the highlighting window (decision 90) stay as they are. Run the rule-1,
> statement-start and scan-cache properties with seeds 1–6 after T9.2, and `-m perf`
> after T9.2 and T9.7.

### T9.2 Scanner: what may follow a header colon or a `;`

- **Concern**: the statement starts of a line after a colon or a `;` (A§7.3, decision
  91).
- **Decisions**: 91.
- **Files**: `src/xoxo/syntax/scan_state.py` (`after_stmt`), `src/xoxo/syntax/scan_module.py`,
  `src/xoxo/syntax/scan_p.py` (`_header_colon`), `src/xoxo/syntax/starts.py` (the
  backslash),
  `tests/syntax/test_diagnostics.py`, `tests/syntax/test_statement_start.py`,
  `tests/syntax/test_status.py`, `tests/syntax/test_highlight.py`,
  `tests/syntax/test_rule1.py` and `tests/syntax/test_scan_cache.py` (their generators).
- **Start**: T9.1.
- **Done**:
  1. `ScanState.after_stmt`: what ended the previous statement of the line
     (`HEADER_COLON` with its header word, or `SEMI`), None at a line start; set where
     those tokens are emitted, reset where `statement_mode` is.
  2. The errors of A§7.3's new paragraph. Rows (`test_diagnostics.py`, text → message
     substring and span): `if a: else: b()` → "`else` starts its own line" at `else`;
     `if a: x() else: y()` stays Python's error (no statement start before `else`: the
     row records today's message); `try: x(); except E: y()` → at `except`;
     `if a: elif b: c()`; `if a: finally: b()`; `match x: case 1: f()` → "the cases of
     `match` go on the next lines" at `case`; `match x: y()` → same at `y`;
     `for x in xs: case 1: f()` → "`case` starts its own line"; `x(); if a: y()` → "a
     compound statement cannot follow `;`" at `if`; `if a: @dec` → "a decorator starts
     its own line" at `@`; `x(); @dec` → same. Unchanged: `sleep 1 & for x in y: z()`
     (the `&` error of review P5).
     Not errors: `if a: case(x)`, `if a: match(y)`, `x = 1; match(y)`, `if a: case = 1`,
     `if a: match = {}` (soft keywords without a header colon); `if a: @ x()` (the `@ `
     sigil); `if a: if b: x()`, `with a: for b in c: d()`, `else: for x in y: z()`,
     `def f(): for x in y: yield x`, `async def f(): async for x in g(): await x`,
     `class A: def f(self): return 1`, `case 1: if a: f()` (inside a match block).
  3. The backslash: after a header colon or a `;`, a backslash-newline is skipped before
     the statement is classified. Rows (`test_statement_start.py`): `if a: \⏎  if b: x()`
     → the second `if` is a header (its colon a `HEADER_COLON`); `if a: \⏎  $ ls` → `$ `
     is a sigil; `x = 1; \⏎ y = 2`.
  4. Statement-start rows after colons (`test_statement_start.py`): the mode of each
     statement of `if a: for f in fs: $ wc -l @(f); echo done` (P, P, U, U);
     `if $ test -d x: $ cd x; make` (P, U, U: decision 53 after the `;`);
     `for f in fs: rm @(f)` (P); `if a: x: int = 1` (P, no P2 error).
  5. `status` rows: `if a: for b in c:` `INCOMPLETE` with `continuation_indent` four
     spaces; `    if a: for b in c:` eight; `if a: if b: x()` `COMPLETE`;
     `if a: for b in c:⏎    f(b)` `INCOMPLETE`, with a trailing empty line `COMPLETE`;
     `if a: else: b()` and `if a: @dec` `INVALID` (today `COMPLETE` and `INCOMPLETE`).
  6. Highlighting rows: `if a: else: b()` → `error[else]`; `x(); if a: y()` →
     `error[if]`; the soft-keyword rows of item 2 keep `p.name`.
  7. The fragment pools of the rule-1 and scan-cache generators gain `if a: `,
     `for x in y: `, `else: `, `match x: `, `case 1: `, `; ` and `\⏎` so that the new
     state is exercised; both properties and the statement-start property pass with
     seeds 1–6.
- **Refs**: A§7.1, A§7.3, A§7.6, A§12 (`status`), S§2, decision 91.
- **Pitfalls**: decide the clause and compound errors at the header colon, not at the
  keyword (`case(x)` is a call); `after_stmt` must reset at every line start and newline
  or a resumed scan differs from a full one (scan-cache property); the backslash skip
  must not cross a newline that is not escaped; F1 and F8 (`-m perf`): the change is a
  field test at each statement start.

### T9.3 Python's messages and warnings at source lines

- **Concern**: line numbers inside Python's own texts (A§9.1, A§9.2, A§11). A latent bug
  since M6 (a trailing value pipe joins lines); nesting makes it common.
- **Decisions**: 95 (the part that is not to confirm).
- **Files**: `src/xoxo/compiler/posmap.py`, `src/xoxo/compiler/lower.py`,
  `tests/compiler/test_posmap.py`, `tests/compiler/test_positions.py`.
- **Start**: T9.1 (independent of T9.2).
- **Done**:
  1. `map_syntax_error` replaces each `on line N` of the message by the source line of the
     start of rewritten line N (`PosMap.to_source` of that offset). Rows: `x = [1] |>⏎
     len⏎if x:⏎print(1)` → "expected an indented block after 'if' statement on line 3"
     (today "line 2"); `x = [1] |>⏎  len⏎y = (1,⏎  2]` → "closing parenthesis ']' does
     not match opening parenthesis '(' on line 3"; a message without a line is unchanged.
  2. `_parse` runs `ast.parse` under `warnings.catch_warnings(record=True)` and issues each
     warning again with `warnings.warn_explicit(message, category, src.name,
     source_line)`. Row: `x = [1] |>⏎  len⏎y = "\d"` gives one `SyntaxWarning` at
     `<string>` (or the file's path) line 3 (today `<unknown>:2`); a file run twice in a
     session warns as Python's own filters decide.
  3. The same rows on 3.12 and 3.14 (message texts differ between versions: assert on the
     line number, not the whole message).
- **Refs**: A§9.1, A§9.2, A§11, E5.
- **Pitfalls**: replace only `line N` after `on ` (a message may quote user text with
  digits); compile runs on the main thread only, so `catch_warnings` (process-wide) is
  safe there, but never call it from completion; keep the warning's category.

### T9.4 The nesting plan (`syntax.nesting`)

- **Concern**: the depth of each line of a nested text and the binding of clauses (A§8.1,
  decisions 92, 93).
- **Decisions**: 91 (what a nest point is), 92 (binding), 93 (interim: the error).
- **Files**: `src/xoxo/syntax/nesting.py` (new), `tests/syntax/test_nesting.py` (new),
  `tests/test_layers.py`.
- **Start**: T9.2.
- **Done**:
  1. `plan(text, tokens) -> NestPlan` as A§8.1: logical lines between `NEWLINE` tokens,
     widths with tabs to 8, the stack of levels, the accept table, nest points, the
     decision-93 error, `NestPlan(nests, shifts, diagnostics)`.
  2. A test helper renders a plan as the rewritten skeleton (each `Shift` as `→`×depth at
     its line start, each `Nest` as a newline, `→`×depth and the indentation), so a row
     is one readable string. Rows: `if a: if b: x()⏎else: y()` →
     `if a:⏎→if b: x()⏎→else: y()`; the climb `…⏎else: y()⏎else: z()` (the second `else`
     at depth 0); `if a: with lock: n += 1⏎else: n -= 1` (depth 0); `if a: if b: x()⏎elif
     c: y()⏎else: z()` (both at depth 1); `if a: for x in y: f(x)⏎elif c: g()` (depth 0:
     `for` takes no `elif`); `try: if a: x()⏎except E: y()` (depth 0);
     `if a: try: x()⏎except E: y()⏎finally: z()` (depth 1); `with open(p) as fh: for
     line in fh:⏎    n += 1⏎    print(n)⏎done()` (block lines at depth 1, `done()` at
     0); `if a: for x in y:⏎    f(x)⏎else: z()` → the decision-93 error at `else`;
     `with f() as g: for x in g: h(x)⏎else: z()` (depth 1, no error: `with` takes no
     `else`); `for x in xs: if x: break⏎else: z()` (the `if`'s `else`, depth 1);
     `for x in xs: match x:⏎    case 1: f()⏎    case _: g()` (the cases at depth 1);
     `else: for f in fs: g(f)` after an `if a: x()` line; a nested line inside a
     `def` body (`    if a: for x in y: f(x)⏎    else: g()` → error; with `if b:` →
     depth 1 under the `def`); a tab-indented block; blank and comment-only lines between
     a nested line and its clause; a clause no header accepts (`with a: b()⏎else: c()`:
     depth 0, no diagnostic); a U statement in a nested body
     (`for f in fs: if f: $ rm @(f)`).
  3. Property: a text with no nest point has an empty plan (over the generators of the
     rule-1 property, seeds 1–6).
- **Refs**: A§8.1, S§2, decisions 91–93.
- **Pitfalls**: `NEWLINE` tokens are module-level line ends only (a newline in a form is a
  `SEMI`; check with a row holding a multi-line group and `$(…)`); the plan reads the
  parser's token list (no `CONT`), so indices must come from that list; the plan never
  decides a mode and never reports what Python reports (an unexpected indent, an
  inconsistent dedent, a clause with no header): only decision 93's error is its own.

### T9.5 Nested lines lowered

- **Concern**: the `Nest`/`Shift` pieces and their rewriting (A§6.2, A§9.2, decision 95).
- **Decisions**: 95; through T9.4, 92 and 93.
- **Files**: `src/xoxo/syntax/nodes.py`, `src/xoxo/syntax/parser.py`,
  `src/xoxo/syntax/sexpr.py`, `src/xoxo/compiler/prewrite.py`,
  `tests/syntax/test_parser.py`, `tests/compiler/test_prewrite.py`,
  `tests/compiler/test_lowering.py` (golden), `tests/compiler/test_nested.py` (new),
  `tests/compiler/test_positions.py`, `tests/compiler/test_checks.py`, `tests/cases.py`
  (the SPEC §14 lines of M9), `tests/shell/test_execute.py`, `tests/e2e/test_scripts.py`.
- **Start**: T9.3, T9.4.
- **Done**:
  1. `Nest(span, depth, indent)` and `Shift(span, depth)` pieces; `sexpr` renders them
     `(nest 1)`, `(shift 1)`.
  2. The parser computes `nesting.plan` once per module, raises its first diagnostic, and
     in the module region inserts a `Shift` before the token at each `shifts` index and,
     after a `HEADER_COLON` in `nests`, a `Nest` over the text up to the next statement
     marker (dropped from the `Text` pieces).
  3. `prewrite`: `Nest` → `"\n" + "\t" * depth + indent`, `Shift` → `"\t" * depth`, both
     through `posmap.replace`.
  4. Rows: parser s-expressions and prewrite texts for the lines of T9.4's table; golden
     lowering (`ast.unparse`) for `with open(p) as fh: for line in fh:
     print(line.rstrip())`; `if a: if b: x()⏎else: y()`; `for f in fs: if f.is_file():
     $ wc -l @(f)` (script: `O.check`); `if $ test -d build: for f in $(ls build) |>
     .split(): $ rm build/@(f)`; `def f(x): if x: return $ make`; `try: for h in hosts:
     $ ssh @(h) uptime⏎except Exception as e: print(e)`; a block after a nested line
     and a clause after that block; a nested line in a `def` body; a tab-indented source;
     the SPEC §14 lines of M9 (added to `tests/cases.py`).
  5. Property "no nest point, no change": for texts without a nest point (the existing
     golden table, and the rule-1 generators), `rewrite`'s text and map are those of
     T9.4's parent commit (compare with a copy of the old function in the test, or with
     the golden values).
  6. Collapse property (`test_nested.py`, hypothesis, seeds 1–6): generate a Python
     program with blocks (headers `if/elif/else`, `for/else`, `while`, `with`,
     `try/except/else/finally`, `def`, `class`; simple statements `f()`, `x = 1`,
     `pass`, `break` in loops; four-space indentation); join a header with its sole
     compound child onto one line wherever the parent's next clause, if any, cannot be
     taken by the child (and never so that decision 93 fires), moving the child's clause
     lines to the parent's indentation; the lowering of the joined text (no `__xoxo__`
     names in it) has the same `ast.dump(…, include_attributes=False)` as `ast.parse` of
     the original.
  7. Positions (`test_positions.py`): `for x in [1, 0]: if True: print(1 / x)` →
     `ZeroDivisionError` with carets under `1 / x` on line 1; a file holding `if a: for x
     in y:` and nothing more → "expected an indented block after 'for' statement on
     line 1"; `if a: for x in y:⏎    f(x)⏎  g()` → "unindent does not match any outer
     indentation level" on line 3; `with a: b()⏎else: c()` → Python's "invalid syntax"
     at `else`.
  8. Effect and failure rules in nested bodies (A§9.5): `if True: if True: ls` → the
     effect error at `ls`, in a script and at the prompt; `if True: for f in ["a"]: $
     false` raises `CommandError` at the prompt (FakeBackend, `test_execute.py`) and
     exits 1 in a script (`test_scripts.py`, real `false`).
  9. e2e (`test_scripts.py`): the three SPEC §14 lines of M9 with real commands in one
     `xoxo -c` run, in a temp directory holding `p` (two lines), `src/big.py` (over
     100 000 bytes) and `src/small.py`, made a git repository (`git init`, `git add`;
     skip the third line if `git` is missing); the `try: for h in hosts: …` row of item 4
     is a golden row only.
- **Refs**: A§6.2, A§8.1, A§9.2, A§9.5, A§11, S§2, decision 95.
- **Pitfalls**: a `Nest` replaces blanks (and a backslash-newline), never a comment or
  code; a `Shift` goes before the line's `INDENT`, outside a U statement's hole; the
  `@ ` of a statement after a nest point is dropped after the `Nest` piece (pieces stay
  in text order for the `PosMap`); a `Pipe` that spans a line end is not a line start
  (no `Shift`); a `Shift` is a `PosMap.replace` with an empty source span, the case the
  parentheses of an `expr` region already use; the interactive top level is the module
  body only (`_Substitution.visit_Module`), so a nested statement is never displayed.

### T9.6 Completion and highlighting after header colons

- **Concern**: rows that pin what M8's analysis and highlighting do after each colon
  (A§12.1, A§13.1); no code change is expected (fix what a row shows).
- **Decisions**: 91 (94 (a): the default after a colon is P).
- **Files**: `tests/completion/contexts.py`, `tests/completion/test_shadow.py`,
  `tests/syntax/test_highlight.py`, `tests/shell/test_lexer.py`; if a row fails,
  `src/xoxo/completion/analyze*.py` or `src/xoxo/syntax/highlight.py`.
- **Start**: T9.5.
- **Done**:
  1. Context rows: `if a: for f in fs: ¦` → `Py(Names)`; `if a: for f in fs: pri¦`;
     `if a: if b: $ gi¦` → `CmdName`; `for f in fs: if f: $ wc -l ¦` → `CmdArg`;
     `if $ test -d x: for f in $(ls ¦` → `CmdArg` in the capture; `else: for x in y: ¦`;
     `for f in fs: $ echo @(f); ec¦` → `CmdName` (decision 53); `for p in ps: p.na¦` →
     `Attr(("p",))` with its marker (T9.7 changes it); `with open(p) as fh: fh.re¦`.
  2. Shadow rows: the walk-back stops at a header colon: `if f(x).¦` vs `if a: f(x).¦`
     (source `f(x).`); `for f in xs |> sorted: f.¦` (the chain does not reach into the
     header).
  3. Highlighting rows: `with open(p) as fh: for line in fh: print(line)` (`p.keyword`
     for `with`, `as`, `for`, `in`); `for x in xs: match x:` (`p.keyword[match]`);
     `if a: match = 3` (`p.name[match]`); `if a: $ ls -la` (`sigil u.command[ls]
     u.word[-la]`); `if $ test -d x: $ cd x; make` (`u.command[make]`).
  4. Lexer row: a nested line of three headers is one window: `spans` runs once for the
     line (counted as in T9.0b's rows).
  5. P1, P8 and the cached-equals-uncached property with the nested fragments of T9.2.
- **Refs**: A§12.1, A§13.1, A§13.9, decisions 90, 91.
- **Pitfalls**: none expected to need code; if one does, it is a gap in M8, reported in
  the commit body.

### T9.7 jedi: the line's headers in the shadow (optional)

- **Concern**: names bound by a header of the same line (A§13.9, decision 96).
- **Decisions**: 96. Drop the task if the author answers (a), or if time is short.
- **Files**: `src/xoxo/completion/shadow.py`, `src/xoxo/completion/analyze_p.py`,
  `tests/completion/test_shadow.py`, `tests/completion/contexts.py`,
  `tests/completion/test_jedi.py`, `tests/completion/test_jedi_perf.py`.
- **Start**: T9.6.
- **Done**:
  1. `shadow_of` receives the statement's position on its logical line; when header
     colons precede the statement on the line, the shadow starts with those headers as
     A§13.9's new bullet says (each rendered with `_Render.range`; dummy openers for
     clause headers; a value pipe in a header rendered as T8.6's stage assignments before
     it), then the stage lines and the expression, one level deeper per header.
  2. Names bound by the headers are read with `ast` from the rendered headers followed by
     `pass` (`for` targets, `with`/`except` `as` names, parameters, `case` captures,
     `:=`) and are not free names; a header that does not parse gives no headers (the
     shadow as in M8).
  3. `analyze_p`: a plain chain whose first name a header of the line binds gets
     `Py(Expr(shadow))` instead of `Attr`. Other chains are unchanged (`for p in ps:
     os.pa¦` stays `Attr(("os",))`).
  4. Shadow rows: `for p in ps: p.na¦` → `for p in ps:⏎    p.na`, free `("ps",)`;
     `with open(f) as fh: for line in fh: print(line.st¦` → three lines, free
     `("open", "f")`; `try: x()⏎except OSError as e: e.er¦` (on the `except` line) →
     `try: pass⏎except OSError as e:⏎    e.er`; `def f(x: str): x.up¦`;
     `for i, s in enumerate(xs): if s: s.up¦`; `for f in $(ls) |> .split(): f.up¦` →
     stage assignments, then `for f in __xoxo_v1__:`.
  5. jedi rows (real jedi): `for p in ps: p.na¦` with `ps = [Path("x")]` → `name`;
     `with open(f) as fh: for line in fh: print(line.st¦` → `startswith`, `strip`;
     `def f(x: str): x.up¦` → `upper`; `for f in $(ls) |> .split(): f.up¦` → `upper`;
     `for t in traps: t.¦` over the P2 trap namespace fires nothing; `sys.modules`
     unchanged.
  6. F4 (`-m perf`): one header shape (`for p in ps: p.na`) within the warm p95 budget.
- **Refs**: A§13.3, A§13.9, completion study §4.4, criteria P1, P2, P8, decision 96.
- **Pitfalls**: only headers whose colon precedes the statement at the cursor, on its
  logical line (a statement after `;` in the same body counts); the route change is by
  shape (the name is bound by a header of the text), never by whether the static path
  found something; a header holding `@(…)` or another foreign form gives no headers (as
  `range` returns None).

### T9.4b (only if the author picks decision 94 (b)): U after a header colon at top level

Outline, to detail then: `scan_p._header_colon` keeps the line's default (U for a top-level
line of a U file) instead of P; P2's target errors then apply after a colon; rows in
`test_statement_start.py`, `contexts.py` (`CmdName` after `for f in fs: ¦` at top
level), `test_highlight.py`, the golden table (`for f in fs: rm @(f)` runs `rm`); SPEC
§2 (a sentence on the mode after a colon, which T9.1 left out) and §14, decision 94's
row, XONSH.md §2. After T9.6.

### T9.8 M9 end to end

- **Concern**: the M9 exit check.
- **Files**: `tests/e2e/README.md`, `tests/e2e/test_repl.py`, `README.md` (one example of
  a nested line), `XONSH.md` (the §2 and §8 rows of the design note), `NOTES/STATUS.md`.
- **Start**: T9.7 (or T9.6 if T9.7 is dropped).
- **Done**: on 3.12 and 3.14: the suite, `-m perf`, seeds 1–6 of the three scanner
  properties, of the quoting round trip and of the collapse property; every manual
  scenario of `tests/e2e/README.md` with agent-tui and temp `HOME`/`XDG_*`/`TMPDIR`,
  each result in the commit body with the exact text seen. New scenarios: (22) at the
  prompt, `with open("/etc/hostname") as fh: for line in fh: print(line.rstrip())` ⏎
  prints the host name; `if True: for i in range(2):` ⏎ gives a line indented by four
  spaces, `print(i)` ⏎ ⏎ prints `0` and `1`; `if True: if False: print(1)` Alt+Enter
  `else: print(2)` ⏎ ⏎ prints `2`; `if a: else: b()` shows `else` in the error style
  while typing and, on Enter, "`else` starts its own line"; `if True: for f in fs: g(f)`
  Alt+Enter `else: y()` ⏎ ⏎ shows decision 93's error; (23, if T9.7) `from pathlib
  import Path` ⏎, `ps = [Path("x")]` ⏎, `for p in ps: p.na` Tab offers `name`. A few
  minutes of free use; what is found is fixed if small or listed in `NOTES/STATUS.md`
  for the M9 review. XONSH.md (T9.1 left its rows to this task, so that they describe
  what was built): §8's "One-line nested blocks" row and §2's "Command inside a block"
  row as in Q14 of `NOTES/2026-11-18_nested-blocks-design.md`, with the author's
  answers to decisions 93 and 94 if they have come. README: one nested line among the
  examples.
- **Refs**: M9 exit criteria, A§8.1, A§9.2, A§12, A§13.9, A§15.


## Appendix: probes

### Coconut 3.2.0 (Python 3.12; `coconut.api.parse(src, "block")`, line comments dropped)

| Input | Compiled |
|---|---|
| `if a: if b: x()⏎else: y()` | `else` of `if b` |
| `if a: for f in fs: g(f)⏎else: y()` | `else` of the `for` (for-else) |
| `if a: for f in fs: g(f)⏎elif c: y()` | `elif` of `if a` |
| `if a: x(); y()` / `if a: if b: x(); y()` | both in the innermost block |
| `if a: x(); if b: y()`, `if a: pass; if b: x()` | parse error |
| `if a: for x in y:⏎    body(x)⏎    more()⏎after()` | the block is the `for`'s; `after()` at top level |
| `if a: for x in y:⏎    body(x)⏎else: z()` | `else` of the `for` |
| `try: if a: x()⏎except E: y()` | `except` of the `try` |
| `try: x()⏎except E: if a: y()⏎finally: z()` | nested after `except`; `finally` of the `try` |
| `def f(x): if x: return 1`, `class A: def f(self): return 1`, `async def f(): async with a as b: async for x in b: await x` | nested |
| `for x in xs: match x:⏎    case 1: f()⏎    case _: g()` | the cases are the `match`'s block |
| `match x: case 1: f()`; `match x:⏎    case 1: if a: f()` | parse errors (the second is a Coconut restriction) |
| `if a: @dec⏎def f(): pass` | accepted: decorator and `def` inside the `if` |
| `class A: @property⏎def x(self): return 1` | accepted the same way |
| `if a: else: b()`, `if a: x() else: y()` | parse error |
| `if a: if b: x()⏎else: y()⏎else: z()` | first `else` to `if b`, second to `if a` |
| `while a: if b: break⏎else: done()` | `else` of `if b` |
| `if a:⏎    if b: x()⏎else: y()` | `else` of `if a` (ordinary indentation) |
| `if a: if b: x()⏎  # c⏎else: y()`, with a blank line instead | `else` of `if b` |
| `if a: if b: x()⏎elif c: y()⏎else: z()` | both of `if b` |
| `if a: with b: c()⏎else: d()` | `else` of `if a` |
| `if a: try: x()⏎except: y()⏎else: z()` | `else` of the `try` |
| `if a: x()⏎else: if b: y()⏎else: z()` | the second `else` of `if b` |
| `if a: if b:⏎    f()⏎elif c:⏎    g()` | `elif` of `if b` |
| `if a: match x:⏎    case 1: f()⏎else: g()` | `else` of Coconut's `match` (no such `else` in Python) |

### xonsh 0.25.0 (`--no-rc`)

- `if True: if True: print(1)` → `SyntaxError: code: if`.
- `if True: ls /etc/hostname` → runs `ls` (subprocess guess in a one-line body).

### xoxo at `826ea2f` (T9.0a)

- `if True: if True: print(1)`, `with open(…) as fh: for line in fh: …`,
  `if True: print(1); if True: print(2)`, `if True: else: print(2)`, `if True: @dec`,
  `for x in [1]: match x:⏎    case 1: …` → Python's "invalid syntax" at the inner
  keyword (caret right).
- `if True: ls`, `for f in ["a"]: rm @(f)`, `if $ test -d /tmp: cd /tmp` → "an
  expression statement must be a call", hint `$ `.
- `if $ test -d /tmp: $ cd /tmp; pwd` → prints `/tmp` (decision 53 after the colon).
- `x = [1] |>⏎  len⏎if x:⏎print(1)` → "expected an indented block after 'if' statement
  on line 2" (the `if` is on line 3); `x = [1] |>⏎  len⏎y = "\d"` → `<unknown>:2:
  SyntaxWarning` (line 3 of `<string>`).
- `--dump tokens` of `if a: \⏎  if b: x()` → `STMT_P` at the backslash, then `PY` for the
  second `if` and its `:` (no `HEADER_COLON`).
- `--complete`: `if a: for f in fs: pri` → `Py(Names)`; `if a: if b: $ gi` → `CmdName`;
  `if a: for f in fs: $ wc -l ` → `CmdArg`; `with open(p) as fh: for line in fh:
  print(line.st` and `for p in ps: p.na` → `Attr` with "`line`/`p` is not defined".
- `status()`: `if a: for b in c:` `INCOMPLETE` (indent 4); `if a: if b: x()` `COMPLETE`;
  `if a: else: b()` `COMPLETE`; `x(); if a: y()` `COMPLETE`; `if a: @dec` `INCOMPLETE`.

### Tab-prefixed rewriting (`ast.parse`, Python 3.14)

Space-indented source, tab-indented source, a nested line inside a `def` (`    ` then
`\t    for …`), five virtual levels before a four-space block: all parse. A line between a
virtual level and its block (`\t  g()` after `\t    f(x)`) and a line between the line
and its block (`  g()`) → "unindent does not match any outer indentation level", as the
source. A block mixing `        f(x)` and `\tg(x)` → `TabError`, as the source.

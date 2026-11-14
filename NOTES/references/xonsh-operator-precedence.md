# Xonsh operator precedence

Xonsh has no dedicated precedence table in its docs. Precedence comes from two places in
`xonsh/xonsh/parsers/base.py` (PLY LALR parser):

1. The explicit `precedence` tuple (~line 911), used only to resolve shift/reduce conflicts
   on binary operators.
2. The nesting of the BNF rules in the `p_*` docstrings (`test` → `or_test` → `and_test` →
   `not_test` → `comparison` → `expr` → …). This is inherited from the Python grammar, so
   **Python-mode operators follow the standard Python table**:
   <https://docs.python.org/3/reference/expressions.html#operator-precedence>

## Explicit `precedence` tuple (lowest → highest)

```
left  PIPE                         |
left  XOR                          ^
left  AMPERSAND                    &
left  EQ NE                        ==  !=
left  GT GE LT LE                  >  >=  <  <=
left  RSHIFT LSHIFT                >>  <<
left  PLUS MINUS                   +  -
left  TIMES DIVIDE DOUBLEDIV MOD   *  /  //  %
left  POW                          **
```

This tuple is not the full order. It only covers tokens that need disambiguation.

## Full Python-mode order (lowest → highest)

| Level | Operators | Grammar rule |
|---|---|---|
| 1 | `lambda` | `lambdef` |
| 2 | `x if c else y` | `test` |
| 3 | `or`, `\|\|`* | `or_test` |
| 4 | `and`, `&&`* | `and_test` |
| 5 | `not x` | `not_test` |
| 6 | `in`, `not in`, `is`, `is not`, `<`, `<=`, `>`, `>=`, `!=`, `==` | `comparison` |
| 7 | `\|` | `expr` |
| 8 | `^` | `xor_and_expr` |
| 9 | `&` | `ampersand_shift_expr` |
| 10 | `<<`, `>>` | `shift_expr` |
| 11 | `+`, `-` | `arith_expr` |
| 12 | `*`, `@`, `/`, `//`, `%` | `term` |
| 13 | unary `+x`, `-x`, `~x` | `factor` |
| 14 | `**` | `power` |
| 15 | `await`, subscript, call, attribute | `atom_expr` / `trailer` |
| 16 | `$()`, `$[]`, `!()`, `![]`, `@()`, `$VAR`, `${}` | `atom` (dollar rules) |

\* `&&` and `||` are lexed as the `AND` / `OR` tokens (`parsers/lexer.py:335-336`, via
`handle_double_amps` / `handle_double_pipe`). They therefore share the precedence of
`and` / `or`. The result is a `BoolOp` AST node (`base.py:90`, `_mark_boolop_subproc_values`).

Levels 1–15 are from Python's grammar. Check them against the `p_*` rules before relying on
the exact order. Only levels 3–4 and the tuple above were read in this repo.

## Subprocess mode

Inside `$()`, `![]`, etc. and for bare commands, operators are grammar rules rather than
`precedence` entries (`base.py` ~3633–3680):

| Operator | Rule | Binds |
|---|---|---|
| `\|` (pipe) | `subproc : subproc pipe subproc_atoms` | tighter than `&&` / `\|\|` |
| `&` (background) | `subproc : subproc amper` | trailing, applies to the whole `subproc` |
| `&&`, `\|\|` | `and_test` / `or_test` (see above) | between whole subprocs |
| `;` | statement separator | loosest |
| `>`, `err>`, `2>`, … | handled inside `subproc_atoms` | part of a single command |

So `a | b && c || d` parses as `((a | b) && c) || d`: `&&` and `||` have different
precedence (Python `and` > `or`), unlike in bash where they are equal and left-associative.
This is a real difference from POSIX shells.

Checked with `python -m xonsh --no-rc -c 'true || echo C && echo D'`. It prints nothing,
because it parses as `true || (echo C && echo D)`. Bash prints `D`, since it evaluates
`(true || echo C) && echo D`. `false && echo A || echo B` prints `B` in both.
The `a | b` grouping and the `;` row come from reading the grammar and were not run.

## Where to look

- `xonsh/xonsh/parsers/base.py:909` — `precedence` tuple
- `xonsh/xonsh/parsers/base.py:2240-2330` — `test` / `or_test` / `and_test` / `not_test` / `comparison`
- `xonsh/xonsh/parsers/base.py:3633-3680` — subprocess `amper`, `pipe`, `subproc_atoms`
- `xonsh/xonsh/parsers/lexer.py:335` — `&&` / `||` token mapping
- `xonsh/tests/parsers/` — parser tests

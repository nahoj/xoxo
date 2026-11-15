# xoxo language specification

**Status: DRAFT 0.2 (2026-11-15).** Nothing here is settled. Items tagged
`OPEN-x` are decisions still to be confirmed; they are listed in §14.

## 1. Model

A xoxo program is a Python program with two additions:

- **Unix expressions (U).** A piece of shell syntax (`cmd arg <input`,
  `a | b && c`) is an expression whose value is a Python object, called a
  **recipe**. A recipe describes what to run; building it runs nothing.
- **A few functional extensions to Python (P)**: the pipes `|>` and `<|`,
  the placeholder `it`, arrow lambdas, one-line nested blocks.

A Unix expression is introduced by `$ `. For convenience the `$ ` is implied:

- at the start of a top-level statement;
- after a Unix operator (`|`, `|&`, `&&`, `||`, `!`) whose left side is U.

Conversely `@` introduces Python inside Unix syntax.

Design rules:

1. **Lexical modes.** Whether a character belongs to U or P is found by
   scanning the text left to right, tracking quotes and brackets. It never
   depends on runtime state (defined names, existing commands, aliases).
2. **Two sigils.** `$` introduces Unix, `@` introduces Python, everywhere.
3. **Open and delimited forms.** A switch has an *open* form (`$ `, `@ `,
   with a space) that extends to the right as far as it can, so a line is
   typed left to right without closing anything, and a *delimited* form
   (`$(…)`, `@(…)`) for use in the middle of something else.
4. **No re-interpretation of values.** A value inserted into a command is
   never split on whitespace nor globbed. One value is one argument; a list
   is several.
5. **Unix parts read like bash, Python parts read like Python.** `|`, `&`,
   `<`, `>` keep their bash meaning in U and their Python meaning in P.


## 2. Statements and default mode

A program is a sequence of statements separated by newlines or `;`.

| Statement starts with | It is |
|---|---|
| `$ ` | a U statement |
| `@ ` | a P statement |
| `@name` (decorator line) | P |
| a block keyword: `if` `while` `for` `with` `try` `def` `class` `match` `async` | a P compound statement |
| `WORD = …`, `WORD += …` etc. (`OPEN-1`) | a P assignment |
| anything else | the **default mode** of the context |

The default mode is **U at top level** and **P inside a block** (including
function bodies). `$ ` and `@ ` are valid everywhere, so marked code can be
moved in and out of blocks unchanged.

```
ls -la                     # top level: U by default
@ import json              # P, marked
for h in hosts:            # P, block keyword
    n = len(h)             #   P by default
    $ ssh @(h) uptime      #   U, marked
```

**Switching the top-level default (`OPEN-F`).** A line containing only `@@`
makes P the default for the following top-level statements; a line containing
only `$$` restores U. The directive is allowed at top level only; blocks are
always P by default. A Python-heavy script starts with `@@`. The interactive
shell exposes the current default so the prompt can show it, and records it
with each history entry.

**Assignment rule (`OPEN-1`).** A statement whose first whitespace-delimited
word is followed by a standalone assignment operator (`=`, `+=`, `-=`, …) is
a P assignment: `x = 5`, `$EDITOR = "vim"`, `d["k"] += 1`. Targets containing
spaces (`a, b = …`, `x: int = …`) need `@ `.

**One-line blocks.** A compound statement header may be followed on the same
line by simple statements (Python) or by another compound statement
(Coconut):

```
with open(p) as fh: for line in fh: print(line.rstrip())
```

`elif`, `else`, `except`, `finally`, `case` start their own line.

Outside of statement start, Python keywords mean nothing in U.


## 3. Unix expressions

### 3.1 Grammar

```
u_expr    := pipeline ( ('&&' | '||') pipeline )*
pipeline  := [ '!' ] command ( ('|' | '|&') command )* [ '<|' p_expr ]
           | [ '!' ] '@ ' p_simple_stmt
command   := env_assign* word ( word | redirect )*
env_assign:= NAME '=' word
```

Binding, tightest first: words and redirections; `|` `|&`; `<|`; `!`;
`&&` `||` (equal precedence, left associative, as in bash).

| Operator | Recipe built |
|---|---|
| `a \| b` | stdout of `a` connected to stdin of `b` |
| `a \|& b` | same, with stderr too |
| `a && b` | run `a`; if it succeeds run `b` |
| `a \|\| b` | run `a`; if it fails run `b` |
| `! a` | `a` with success inverted |
| `a <\| x` | `a` with the Python value `x` on its stdin (§8.3) |
| `NAME=v cmd` | `cmd` with `NAME` added to its environment |
| `@ stmt` | a Python statement as a list item; it succeeds per §9.1 |

These operators are operations on recipe objects. `|` is available as such
in P (`r1 | r2` on two recipe values); the others are reached through U
syntax or methods (§12).

Restrictions:

- A statement made only of `NAME=value` is an error (use `$NAME = …`), so
  that a Python assignment typed without spaces does not silently become an
  environment variable.
- A P item cannot be a stage of a `|` pipeline in this version (reserved for
  streaming).
- `(` `)` outside `$(…)`/`@(…)`, `<(`, `>(` and backquotes are reserved.
  There is no subshell or `{ …; }` grouping.

### 3.2 Laziness

Building a recipe runs nothing and expands nothing. When a command starts,
its words are expanded (§5.3), in the Python scope where the recipe was
written, as a lambda would do. So in `cd src && ls *.py` the glob is
expanded after `cd` has run.

A recipe can be run several times; each run expands again.

### 3.3 Recipes in command position

When the first word of a command is `@(expr)`:

| Value of `expr` | Effect |
|---|---|
| a recipe | that recipe; if it is a single command, the following words are appended to its arguments |
| a list of strings | the command and its first arguments |

```
build = $[make -j8]
@(build) && ./run-tests
@(build) clean
```


## 4. Using a recipe

A recipe is run by one of these, and only by these:

| Form | Runs | Value |
|---|---|---|
| the recipe is a whole statement | in the foreground, attached to the terminal | none; status recorded by the runtime |
| same, followed by `&` | in the background | a job |
| `$ U` or `$(U)` used as a value | stdout captured | `str`, trailing newlines stripped |
| `? U` or `?(U)` | attached to the terminal | `Result` with `.rc` |
| `$? U` or `$?(U)` (`OPEN-D`) | stdout and stderr captured | `Result` with `.rc`, `.out`, `.err` |
| `U \|> f` | stdout captured | `f(output)` |
| `$(U)` inside a U word | stdout captured | one argument |
| `$[U]` | not run | the recipe |

"Whole statement" covers a U statement and a P expression statement whose
value is a recipe (`OPEN-C`):

```
ls -la                 # runs
$ ls -la               # runs
@ build                # runs: the value is a recipe
x = $ ls -la           # captures: the value is used
```

So `$ U` means "do it, and give me the output if I use it" (`OPEN-A`). The
output of a command goes to the terminal unless something consumes it.

A `Result` is true when `rc == 0`. A recipe has no truth value: `bool(r)`
raises, to keep `if recipe:` from running or silently skipping a command.

`&` ends a statement like `;` does. `U |> f &` is an error.


## 5. Words

### 5.1 Parts

A word is a run of adjacent parts with no whitespace between them.

| Part | Meaning |
|---|---|
| bare text | literal |
| `\c` | the character `c`, literal (`foo\ bar`, `\*`, `\$`, `\@`, `\;`). Backslash-newline joins lines. |
| `$NAME`, `${NAME}` | value of the environment variable as a string, one argument. Error if unset. |
| `$(u_expr)` | captured stdout, one argument |
| `@(p_expr)` | Python value, converted by §8.1 |
| `@ p_expr` | same, open form; only at the start of a word |
| `*` `?` `[…]` `**` | glob |
| `~`, `~user` | home directory, at the start of a word or of an `env_assign` value |
| `{a,b}`, `{1..5}`, `{a..e}` | brace expansion; `{}` and `{x}` are literal |
| strings | §5.2 |

`@` is special only in `@(` (anywhere in a word) and in `@ ` (start of a
word). Elsewhere it is literal: `user@host`, `@scope/pkg`, `HEAD@{1}`,
`curl -d @file` need no quoting (`OPEN-5`). A lone `@` argument must be
quoted (`git diff '@'`).

`#` at the start of a word begins a comment.

### 5.2 Strings (`OPEN-E`)

| Form | Content |
|---|---|
| `'…'` | literal: no escapes, no substitution |
| `r'…'`, `r"…"` | literal, same as above; the `r` must start the word |
| `"…"` | `$NAME`, `${NAME}`, `$(…)`, `@(…)` are substituted. Escapes: `\\` `\"` `\$` `\@` `\n` `\t` `\r` `\e` `\0` `\xHH` `\uHHHH` and backslash-newline. Any other backslash sequence is an error. |
| `'''…'''`, `"""…"""`, `r'''…'''`, `r"""…"""` | as the one-quote form; may contain newlines and the quote character |

One-quote strings may also span lines. Single quotes stay literal as in bash
because programs passed as arguments (`jq`, `awk`, `sed`, regexes) rely on
it. In double quotes an unknown escape is rejected rather than guessed, so
`"\bfoo"` fails loudly instead of sending a backspace; write `'\bfoo'`.

For Python string semantics (f-strings, other prefixes) use `@ f"…"` or
`@(f"…")`.

### 5.3 Expansion

For each word, when its command starts, in this order:

1. brace expansion (on the source text);
2. tilde expansion;
3. `$NAME`, `$(…)`, `@(…)` substitution. A list value produces one word per
   element, combined with the rest of the word like a brace expansion
   (`@(names).txt`);
4. globbing. Only glob characters written unquoted in the source are active;
   substituted values are matched literally. Names starting with `.` are
   matched only by patterns starting with `.`. A pattern with no match is an
   error; a runtime option will later allow the bash behaviour (pass the
   pattern unchanged).

Results are never split or expanded again.

### 5.4 Redirections

| Syntax | Meaning |
|---|---|
| `< word` | stdin from file |
| `<<< word` | stdin from the string |
| `> word`, `>> word` | stdout to file (truncate, append) |
| `2> word`, `2>> word` | stderr to file |
| `&> word`, `&>> word` | stdout and stderr to file |
| `2>&1`, `1>&2` | merge one stream into the other |

The target must expand to exactly one string. There are no heredocs: use a
triple-quoted string with `<<<`, or `<|`.


## 6. Python extensions

P is Python (the version of the running interpreter) plus the forms below.
It does not depend on the Coconut compiler.

### 6.1 Unix forms

`$ U`, `$(U)`, `? U`, `?(U)`, `$? U`, `$?(U)`, `$[U]` as defined in §4, and:

| Form | Value |
|---|---|
| `$NAME` | environment variable, as the typed Python value held by the runtime (`$PATH` is a list). Assignable and deletable. |

The open forms are operands that extend to the right as far as §7 allows:
`1 + $ echo 2`, `not ? test -f x`, `f($ ls)`.

### 6.2 Pipes `|>` and `<|`

`x |> f` and `f <| x` both apply the function side `f` to the value `x`.

The function side is one of:

| Function side | Result |
|---|---|
| contains the name `it` | evaluated with `it` bound to the value |
| starts with `.` | shorthand for `it.…`: `.splitlines()`, `.name` |
| a Unix expression (`$ U`, `? U`, `$? U`, or bare U in U context) | the recipe is run with the value on stdin (§8.3) |
| any other expression | must evaluate to a callable, called with the value |

The value side, when it is a Unix expression, is run with stdout captured.

```
ls -la |> .splitlines() |> len
curl -s $API/items |> json.loads |> it["items"][:3]
jq '.[] | .name' <| json.dumps(rows)
@ print <| $ git status --short
```

`it` is bound by the nearest enclosing pipe. Elsewhere it is an ordinary
name.

Both pipes bind looser than `|` (bitwise or) and arithmetic, and tighter
than comparisons, `not`, `and`, `or`, the conditional expression and
lambdas: `ls |> len > 3` is `(ls |> len) > 3`. `|>` is left associative,
`<|` is right associative (`print <| len <| xs`). Mixing the two directions
in one chain without parentheses is an error (`OPEN-G`).

In U context `|>` takes the entire Unix expression on its left:
`a && b |> f` passes the output of both `a` and `b` (`OPEN-B`).

### 6.3 Arrow lambdas

`x => expr` and `(x, y) => expr` are `lambda x: expr` and
`lambda x, y: expr`, with the precedence of `lambda`.

### 6.4 Not included

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]`
(they collide with `$(` and `$[`). Left for later, compatible with this
design: starred and none-aware pipes, composition `..`, none-aware
operators. Not planned: implicit application `f x`, operator functions,
pattern matching, `data`, `where`, tail call optimization.

From xonsh: `![…]`, `@$(…)`, `${expr}`, macros, `?`/`??` help suffixes,
backquote globs, `p"…"` path strings, `and`/`or` between commands, the
`e>o` family of redirections.


## 7. Where an open form ends

**Open U** (after `$ `, `? `, `$? ` in P) contains one `u_expr` and ends
before the first of these, when unquoted and not inside brackets opened in
the region:

- `|>`
- `;`, a standalone `&`, end of line
- a closing `)`, `]`, `}` of the enclosing P code
- in the header of a compound statement: a `:` followed by whitespace or end
  of line

Nothing else ends it. `,`, `==`, `and`, `in`, `is`, `>` are command text:

```
x = $ whoami == "root"      # WRONG: runs `whoami == root`
x = $(whoami) == "root"
x = $ whoami |> it == "root"
```

**Open P** (after `@ `, `<|` or `|>` in U) contains one P expression (one
simple statement after `@ ` in command position) and ends before the first
of these, at bracket depth 0:

- `&&`, `||`, `;`, end of line
- a `&` not followed by an operand
- a closing bracket of the enclosing U code

Inside it `|`, `&`, `<`, `>` are Python operators:

```
echo @ x > 3                # prints True or False
echo @(x) > out.txt         # redirection
```

Nothing but `;`, `&` or the end of the line may follow the P part of
`U |> p_expr`.


## 8. Conversions

### 8.1 Python value to arguments (`@(…)`, `@ …`)

| Value | Arguments |
|---|---|
| `str` | one, unchanged |
| `os.PathLike` | one, `os.fspath(v)` |
| `bytes` | one, `os.fsdecode(v)` |
| `int`, `float` | one, `str(v)` |
| a recipe | one: its captured stdout (this is what `$(…)` in a word does) |
| other iterable | one per element, converted by the rows above; empty gives no argument |
| `None`, anything else | error |

### 8.2 Captured output to Python value

Decoded with the runtime's encoding; all trailing newlines removed.

### 8.3 Python value to stdin (`<|`, `x |> $ cmd`)

| Value | Bytes written |
|---|---|
| `str` | encoded |
| `bytes` | unchanged |
| other iterable of `str`/`bytes` | each element followed by a newline |
| anything else | error |


## 9. Evaluation details

### 9.1 Success

`&&`, `||` and `!` look at the success of each item:

- a pipeline succeeds when its exit status is 0 (status of the last command;
  `pipefail` is a runtime option);
- a `@ ` item that is an expression succeeds when its value is true or
  `None`; any other statement succeeds;
- a Python exception is not a failure: it propagates and aborts the
  statement.

### 9.2 Failure of a captured command (`OPEN-8`)

When `$ U` is used as a value and exits with a non-zero status, a
`CommandError` carrying the `Result` is raised. `?` and `$?` never raise.
Whether a failing *statement* raises is a runtime option (off at the prompt,
on in scripts).

### 9.3 Display

In the interactive shell a P expression statement displays its value when it
is neither `None` nor a recipe, as the Python REPL does. This includes
chains ending in P: `ls |> .splitlines() |> len` prints `30`.


## 10. Lines, comments, continuation

- `#` starts a comment in both modes (at the start of a word in U).
- A U expression continues on the next line after a trailing `|`, `|&`,
  `|>`, `<|`, `&&`, `||` or backslash, and inside an unclosed quote or
  bracket.
- P follows Python's rules, plus continuation after a trailing `|>` or `<|`.
- Blocks use Python's indentation rules; continuation lines are exempt.


## 11. Completion

Because of rule 1, the completer knows its position from the text before the
cursor, without guessing and without running anything:

| Position | Candidates |
|---|---|
| U, command position | commands, aliases |
| U, argument position | external completers (carapace, fish, bash), paths |
| after `$` | environment variables |
| P (after `@ `, `@(`, `\|>`, `<\|`, in a block) | Python names and attributes |
| after `\|> .` when the left side is U | `str` attributes |


## 12. Runtime interface

Recipes are plain Python objects. Names below are provisional.

- `Command(words, redirects, env)`, `Pipe(a, b, stderr=False)`,
  `And(a, b)`, `Or(a, b)`, `Not(a)`, `Stdin(a, value)`, `Thunk(fn)` — all
  recipes. `a | b` builds a `Pipe`.
- `recipe.run(capture=False) -> Result`, `recipe.out() -> str`,
  `recipe.bg() -> Job`
- `Result`: `.rc`, `.out`, `.err` (`None` when not captured), true when
  `rc == 0`

The first implementation turns a recipe into calls to the xonsh runtime when
it is run. Aliases, builtins (`cd`, `exit`, …), job control, history, the
prompt and the error-raising options belong to the runtime and have no
syntax.


## 13. Examples

```
ls -la | grep py
EDITOR=vim git rebase -i HEAD~3
test -d .git || git init
find . -name '*.orig' -exec rm {} \;
rg '\bfoo\b' src
ssh user@host uptime
echo "Hello $USER, you have @(len(todo)) items"

ls -la |> .splitlines() |> len
n = $ git rev-list --count HEAD |> int
git commit -m @ f"wip {n}"
rm @($ fd -e pyc |> .splitlines())
jq '.[] | .name' <| json.dumps(rows)

for f in Path("src").rglob("*.py"): $ wc -l @(f)
if ? git diff --quiet: print("clean")
while not ? ping -c1 -W1 @(host) > /dev/null: time.sleep(1)

r = $? make -j8
if not r: print(r.err)

deploy = $[make -j8 && ./run-tests && git push]
@ deploy
```


## 14. Open decisions

| Tag | Question | Draft choice |
|---|---|---|
| `OPEN-A` | Is `$ U` used as a value the captured output, or the recipe itself? | the output; the recipe is `$[U]` |
| `OPEN-B` | Does `\|>` in U take the whole `&&`/`\|\|` list on its left, or only the last pipeline? | the whole list |
| `OPEN-C` | Does a P expression statement whose value is a recipe run it? | yes |
| `OPEN-D` | Spelling of "run captured, give the full result" | `$? U` |
| `OPEN-E` | String rules of §5.2 | as stated |
| `OPEN-F` | `@@` / `$$` limited to the top level | yes |
| `OPEN-G` | `<\|` right associative, no mixing with `\|>`; in U it feeds stdin | yes |
| `OPEN-1` | `WORD = …` at statement start is a P assignment without `@ ` | yes |
| `OPEN-5` | No `@name` shorthand for `@(name)` | no shorthand |
| `OPEN-8` | A failing captured command raises | yes |

Settled so far: `?` rather than `!` for the status form; P extensions
specified here rather than taken from the Coconut package; glob without
match is an error in the first version. `it` is the draft's pipe placeholder
(alternative considered: `$_`).

Candidates left out: a `glob()` helper or word-list form for P, a `lines`
helper, `$'…'`, process substitution `<(…)`, streaming stages (`a | @(f)`),
`$?` as last status, path literals.

# xoxo language specification

**Status: DRAFT 0.3 (2026-11-15).** Nothing here is settled. Items tagged
`OPEN-x` are decisions still to be confirmed; they are listed in §14.

## 1. Model

A xoxo program is a Python program with two additions:

- **Unix stages (U).** A command written in shell syntax (`cmd arg <input`)
  is an operand of an expression. Evaluating it runs the command; its value
  is a `Result`.
- **Operators that chain stages.** Some come from the shell (`|`, `|&`,
  `&&`, `||`), some are functional (`|>`, `<|`, `|$`, `?>`). The Python side
  (P) also gets the placeholder `it`, arrow lambdas and one-line nested
  blocks.

Evaluation is eager and goes left to right, as in Python: a command runs when
evaluation reaches it. There is no deferred command object.

Text is U:

- at the start of a top-level statement;
- after `$ ` or `$(` (and `? `, `$? `, `?(`, `$?(`);
- after `|`, `|&`, `|$ `, `&&`, `||`.

Text is P everywhere else, in particular after `@ `, `@(`, `|>`, `?>`, `<|`.

Design rules:

1. **Lexical modes.** Whether a character belongs to U or P is found by
   scanning the text left to right, tracking quotes and brackets. It never
   depends on runtime state (defined names, existing commands, aliases).
2. **Two sigils.** `$` introduces Unix, `@` introduces Python, everywhere.
3. **Open and delimited forms.** A switch has an *open* form (`$ `, `@ `,
   with a space) that extends to the right as far as it can, so a line is
   typed left to right without closing anything, and a *delimited* form
   (`$(…)`, `@(…)`) for use in the middle of something else. `$(X)` is
   `($ X)`.
4. **No re-interpretation of values.** A value inserted into a command is
   never split on whitespace nor globbed. One value is one argument; a list
   is several.
5. **Unix parts read like bash, Python parts read like Python.** `|`, `&`,
   `<`, `>` keep their bash meaning in U and their Python meaning in P.
6. **Static wiring.** Where the stdin, stdout and stderr of a command go is
   decided by the operators around it and by the enclosing `$`. It is known
   from the text before anything runs.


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

A U statement is an expression statement (a `list`, §3.1) whose first stage
is U. At the start of a statement `$ ` only marks the mode: nothing is
captured (§4).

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


## 3. Expressions

### 3.1 Grammar

```
list      := expr ( ('&&' | '||') expr )*     # the right operand starts in U
expr      := a Python expression, with one more level: chain
chain     := stage ( link stage )*            # left associative
link      := '|>' | '?>' | '<|'               # the next stage is P
           | '|$ '                            # the next stage is U
stage     := pipeline                         # U
           | p_stage                          # P
pipeline  := [ '!' ] command ( ('|' | '|&') command )*
command   := env_assign* word ( word | redirect )*
env_assign:= NAME '=' word
p_stage   := a Python expression made of `|` (bitwise or) and tighter operators
```

The mode of the first stage of an expression comes from the context (§1).
The mode of every other stage comes from the operator before it.

Precedence, tightest first:

1. inside a command: words and redirections;
2. inside a P stage: Python's arithmetic and bitwise operators;
3. `|` `|&` `|>` `?>` `|$` `<|`: one level, left associative;
4. Python's comparisons, `not`, `and`, `or`, conditional expression, lambda
   (`OPEN-H`);
5. `&&` `||`: equal precedence, left associative, as in bash (`OPEN-B`).

A `list` is accepted wherever Python accepts an expression: `x = a && b`,
`f(a || b)`, `if x && test -f y:`.

### 3.2 Operators

- **Form** | **Left, right** | **Meaning**
- `a | b`      | U, U   | one job; stdout of `a` goes to stdin of `b`
- `a |& b`     | U, U   | same, with stderr too
- `x |> f`     | any, P | apply `f` to the value of `x` (§6.2). If `x` is a pipeline, its value here is its captured stdout.
- `p ?> f`     | U, P   | apply `f` to the `Result` of pipeline `p`, run with stdout and stderr captured (`OPEN-D`)
- `x |$ p`     | any, U | run pipeline `p` with the value of `x` on its stdin (§8.3). `\|> $ ` is the same operator.
- `f <| x`     | P, P   | apply `f` to `x`
- `p <| x`     | U, P   | run pipeline `p` with the value of `x` on its stdin
- `a && b`     | any, U | Python's `and`: evaluate `a`; if it is true evaluate `b`
- `a || b`     | any, U | Python's `or`
- `! p`        | U      | `not` applied to the `Result` of pipeline `p`
- `NAME=v cmd` |        | `cmd` with `NAME` added to its environment

`and` and `or` exist in P only and take P on their right. `&&` and `||`
exist in both modes and take U on their right; a P operand on their right is
written `@ expr`:

```
make && @ notify("built")
@ len(todo) > 3 && echo busy
```

A `Result` is true when its exit status is 0 (§9.1).

Lexical details:

- `|$` is the operator only when followed by whitespace. `ls |$PAGER` is a
  pipe into the command named by `$PAGER`.
- In U, `?>` is the operator only when preceded by whitespace. `ls file?>out`
  is a glob followed by a redirection.
- `<|` is not valid in bash nor in Python, so it needs no rule.

Restrictions:

- A statement made only of `NAME=value` is an error (use `$NAME = …`), so
  that a Python assignment typed without spaces does not silently become an
  environment variable.
- A pipeline that receives stdin twice (`x |$ a <| y`, `x |$ a < file`) is
  an error.
- `(` `)` outside `$(…)`/`@(…)`, `<(`, `>(` and backquotes are reserved in
  U. There is no subshell or `{ …; }` grouping.

### 3.3 Evaluation and wiring

Operands are evaluated left to right. `&&` and `||` short-circuit. The words
of a command are expanded (§5.3) when evaluation reaches that command, so in
`cd src && ls *.py` the glob is expanded after `cd` has run.

A pipeline is one job: its commands run concurrently, connected by pipes.
Its words are expanded command by command, left to right. Whether a command
is started before the words of the following commands are expanded is
unspecified.

For each pipeline the wiring is read from the text:

| Stream | Goes to / comes from |
|---|---|
| stdin of the first command | the value on the left of `\|$` or on the right of `<\|`; otherwise inherited |
| stdout of the last command | followed by `\|>`: a private capture. Followed by `?>`: a private capture, with stderr in a second one. Otherwise the **destination of the context**. |
| stderr | inherited, unless `\|&` or `?>` |

The destination of the context is the buffer of the nearest `$ `, `$(`,
`$? ` or `$?(` enclosing the pipeline in the same `list` (§4); without one
it is the terminal. A word substitution (`$(…)`, `@(…)`) and a function body
start a new context.

Redirections written in a command (§5.4) override this wiring for that
command.

### 3.4 Lists in command position

When the first word of a command is `@(expr)`, the value must be a list of
strings: the command and its first arguments.

```
build = ["make", "-j8"]
@(build) clean
```


## 4. Running and capturing

`E` below is a `list` whose first stage is U.

| Form | Output of the U stages of `E` | Value |
|---|---|---|
| `E` is a whole statement | terminal | discarded; the status is recorded by the runtime (display: §9.3) |
| same, followed by `&` | terminal, as a background job | a job |
| `$ E`, `$(E)` as a value | stdout collected | the collected text, trailing newlines stripped; or the value of `E` when it is not a `Result` |
| `? E`, `?(E)` | terminal | the value of `E`: a `Result` with `.rc` |
| `$? E`, `$?(E)` (`OPEN-D`) | stdout and stderr collected | a `Result` with `.rc`, `.out`, `.err` |

`$`, `?` and `$?` cover the whole list, across `&&` and `||` (`OPEN-A`):

```
root = $(cd @(d) && git rev-parse --show-toplevel)
ref  = $(git symbolic-ref -q --short HEAD || git rev-parse --short HEAD)
if ? test -d .git && git diff --quiet: print("clean")
```

When `E` ends in a P stage, its value is a Python value and `$ E` returns it
unchanged; text collected from earlier operands of `&&`/`||` is dropped:

```
files = $(ls |> .splitlines())        # a list
n = $ git rev-list --count HEAD |> int
```

So `$ E` means "evaluate this, starting in Unix, and give me the value".

In a U word, `$(E)` gives the same value, converted to arguments by §8.1, and
`@(X)` is `$(@ X)`.

`&` ends a statement like `;` does. The statement is then evaluated as a
whole in the background and must end in a U stage.

A deferred command is a function: `def deploy(): $ make && git push`.


## 5. Words

### 5.1 Parts

A word is a run of adjacent parts with no whitespace between them.

| Part | Meaning |
|---|---|
| bare text | literal |
| `\c` | the character `c`, literal (`foo\ bar`, `\*`, `\$`, `\@`, `\;`). Backslash-newline joins lines. |
| `$NAME`, `${NAME}` | value of the environment variable as a string, one argument. Error if unset. |
| `$(E)` | value of the list `E`, which starts in U, converted by §8.1. Captured text is one argument. |
| `@(X)` | value of the list `X`, which starts in P, converted by §8.1 |
| `@ X` | same, open form; only at the start of a word |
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

For each word, when its command is reached (§3.3), in this order:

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


## 6. Python side

P is Python (the version of the running interpreter) plus the operators of
§3 and the forms below. It does not depend on the Coconut compiler.

### 6.1 Unix forms

`$ E`, `$(E)`, `? E`, `?(E)`, `$? E`, `$?(E)` as defined in §4, and:

| Form | Value |
|---|---|
| `$NAME` | environment variable, as the typed Python value held by the runtime (`$PATH` is a list). Assignable and deletable. |

The open forms are operands that extend to the right as far as §7 allows:
`1 + $ echo 2`, `not ? test -f x`, `f($ ls)`.

### 6.2 The function side of `|>`, `?>` and `<|`

`x |> f` and `f <| x` apply the function side `f` to the value `x`. It is
one of:

| Function side | Result |
|---|---|
| contains the name `it` | evaluated with `it` bound to the value |
| starts with `.` | shorthand for `it.…`: `.splitlines()`, `.name` |
| any other expression | must evaluate to a callable, called with the value |

```
ls -la |> .splitlines() |> len
curl -s $API/items |> json.loads |> it["items"][:3]
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name' |> .splitlines()
make -j8 ?> .err.splitlines() |> len
```

`it` is bound by the nearest enclosing link. Elsewhere it is an ordinary
name.

A P stage stops before a comparison, `not`, `and`, `or`, `if … else` and
lambda (`OPEN-H`): `ls |> len > 3` is `(ls |> len) > 3`. A stage that needs
one of these is parenthesized: `x |> (it if it else [])`.

All links are left associative at one level (`OPEN-G`): `jq . <| data |>
json.loads` is `(jq . <| data) |> json.loads`. As in Coconut, `f <| g <| x`
is `(f <| g) <| x`; write `x |> g |> f`.

### 6.3 Arrow lambdas

`x => expr` and `(x, y) => expr` are `lambda x: expr` and
`lambda x, y: expr`, with the precedence of `lambda`.

### 6.4 Not included

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]`
(they collide with `$(` and `$[`). Left for later, compatible with this
design: starred and none-aware pipes, composition `..`, none-aware
operators. Not planned: implicit application `f x`, operator functions,
pattern matching, `data`, `where`, tail call optimization.

From xonsh: `![…]`, `$[…]`, `@$(…)`, `${expr}`, macros, `?`/`??` help
suffixes, backquote globs, `p"…"` path strings, `and`/`or` between commands,
the `e>o` family of redirections.


## 7. Where things end

All rules apply to unquoted text outside brackets opened in the region.

**A command** ends before the first of:

- `|`, `|&` (the pipeline continues with another command)
- `|>`, `?>`, `|$ `, `<|`
- `&&`, `||`
- `;`, a standalone `&`, end of line
- a closing `)`, `]`, `}` of the enclosing code
- in the header of a compound statement: a `:` followed by whitespace or end
  of line

Nothing else ends it. `,`, `==`, `and`, `in`, `is`, `>` are command text:

```
x = $ whoami == "root"      # WRONG: runs `whoami == root`
x = $(whoami) == "root"
x = $ whoami |> it == "root"
```

**P text** follows Python's grammar. Scanning left to right, it continues
until `|$ `, `&&` or `||`, after which the text is U, or until `;`, a `&`
not followed by an operand, end of line, or a closing bracket of the
enclosing code. Inside it `|`, `&`, `<`, `>` are Python operators.

**`$ E`, `? E`, `$? E`** contain a whole `list`: they extend to `;`, a
standalone `&`, end of line, the closing bracket of the enclosing code, or
the `:` of a compound statement header. Use the delimited form to stop
earlier.

**`@ X` as a word** contains P text as defined above, so it is the last word
of its command, and a `|` after it is a Python operator:

```
echo @ x > 3                # prints True or False
echo @(x) > out.txt         # redirection
git log --author @ me | head     # WRONG: `me | head` is Python
git log --author @(me) | head
```


## 8. Conversions

### 8.1 Value to arguments (`$(…)`, `@(…)`, `@ …` in a word)

| Value | Arguments |
|---|---|
| `str` | one, unchanged |
| `os.PathLike` | one, `os.fspath(v)` |
| `bytes` | one, `os.fsdecode(v)` |
| `int`, `float` | one, `str(v)` |
| other iterable | one per element, converted by the rows above; empty gives no argument |
| `None`, a `Result`, anything else | error |

### 8.2 Captured output to Python value

Decoded with the runtime's encoding; all trailing newlines removed.

### 8.3 Python value to stdin (`|$`, `<|`)

| Value | Bytes written |
|---|---|
| `str` | encoded |
| `bytes` | unchanged |
| other iterable of `str`/`bytes` | each element followed by a newline |
| anything else | error |

When the left side of `|$` is a pipeline, the value is its captured stdout.


## 9. Evaluation details

### 9.1 Truth

- A `Result` is true when the exit status is 0 (status of the last command
  of the pipeline; `pipefail` is a runtime option).
- `&&` and `||` are Python's `and` and `or`: a P operand counts by its Python
  truth value, so `None` is false (`OPEN-I`). Their value is the value of
  the last operand evaluated.
- A Python exception is not a failure: it propagates and aborts the
  statement.

### 9.2 Failure of a captured command (`OPEN-8`)

A `CommandError` carrying the `Result` is raised:

- by `$ E` used as a value, when the value of `E` is a false `Result`;
- by `p |> f` and `p |$ q`, when the pipeline `p` fails.

`?`, `$?` and `?>` never raise. Whether a failing *statement* raises is a
runtime option (off at the prompt, on in scripts).

### 9.3 Display

In the interactive shell an expression statement displays its value when it
is neither `None` nor a `Result`, as the Python REPL does. This includes
chains ending in P: `ls |> .splitlines() |> len` prints `30`.


## 10. Lines, comments, continuation

- `#` starts a comment in both modes (at the start of a word in U).
- U text continues on the next line after a trailing `|`, `|&`, `|>`, `?>`,
  `|$`, `<|`, `&&`, `||` or backslash, and inside an unclosed quote or
  bracket.
- P follows Python's rules, plus continuation after the same trailing
  operators (except `|`).
- Blocks use Python's indentation rules; continuation lines are exempt.


## 11. Completion

Because of rule 1, the completer knows its position from the text before the
cursor, without guessing and without running anything:

- **Position**                                                                    | **Candidates**
- U, command position (statement start, after `$ `, `|`, `|&`, `|$ `, `&&`, `||`) | commands, aliases
- U, argument position                                                            | external completers (carapace, fish, bash), paths
- after `$`                                                                       | environment variables
- P (after `@ `, `@(`, `|>`, `?>`, `<|`, in a block)                              | Python names and attributes
- after `|> .` when the left side is U                                            | `str` attributes
- after `?> .`                                                                    | `Result` attribute

## 12. Runtime interface

The compiler turns each pipeline into one runtime call, with the wiring of
§3.3 as arguments. Names below are provisional.

- `run(commands, stdin=…, stdout=…, stderr=…, background=False) -> Result`
  where `commands` is a list of `Command(words, redirects, env)` joined by
  `|` or `|&`, and each stream is "inherit", "capture", a buffer or a value
  to write.
- `Result`: `.rc`, `.out`, `.err` (`None` when not captured), true when
  `rc == 0`.
- `CommandError(result)`.

Everything else (`&&`, `||`, `|>`, `<|`, `?>`, `it`) compiles to ordinary
Python.

The first implementation maps `run` onto the xonsh runtime, which takes a
whole pipeline at once. A later runtime may instead make each command a
Python process object and connect them one by one (start `a` with its stdout
on a pipe, then start `b` reading from it); §3.3 leaves the order of starts
unspecified so that both are conforming.

Aliases, builtins (`cd`, `exit`, …), job control, history, the prompt and
the error-raising options belong to the runtime and have no syntax.


## 13. Examples

```
ls -la | grep py
EDITOR=vim git rebase -i HEAD~3
test -d build || mkdir build && cd build
find . -name '*.orig' -exec rm {} \;
rg '\bfoo\b' src
ssh user@host uptime
echo "Hello $USER, you have @(len(todo)) items"

ls -la |> .splitlines() |> len
n = $ git rev-list --count HEAD |> int
git commit -m @ f"wip {n}"
rm $(fd -e pyc |> .splitlines())
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name'
root = $(cd @(d) && git rev-parse --show-toplevel)

for f in Path("src").rglob("*.py"): $ wc -l @(f)
if ? git diff --quiet: print("clean")
while not ? ping -c1 -W1 @(host) > /dev/null: time.sleep(1)

r = $? make -j8
if not r: print(r.err)
make -j8 ?> .err.splitlines() |> len
```


## 14. Open decisions

| Tag | Question | Draft choice |
|---|---|---|
| `OPEN-A` | Do `$ `, `? `, `$? ` cover one pipeline or the whole `&&`/`\|\|` list? | the whole list, so that `$(cd d && cmd)` captures `cmd` |
| `OPEN-B` | Precedence of `&&`/`\|\|`: bash's (equal, left associative, looser than every Python operator) or Python's `and`/`or` levels? | bash's |
| `OPEN-H` | Where do the links sit among Python operators, i.e. how far does a P stage extend? | Coconut's level: looser than `\|`, tighter than comparisons |
| `OPEN-I` | A P operand of `&&`/`\|\|` that is `None` | false, as with `and`/`or` |
| `OPEN-D` | Spelling of "full result": prefix `$? E`, link `?>` (captures, never raises) | as stated |
| `OPEN-G` | All links at one level, left associative; `\|$` needs a space after, `?>` a space before in U | as stated |
| `OPEN-E` | String rules of §5.2 | as stated |
| `OPEN-F` | `@@` / `$$` limited to the top level | yes |
| `OPEN-1` | `WORD = …` at statement start is a P assignment without `@ ` | yes |
| `OPEN-5` | No `@name` shorthand for `@(name)` | no shorthand |
| `OPEN-8` | A failing captured command raises | yes |

Settled so far: eager evaluation, no deferred command objects; `$(X)` is
`($ X)` and, in a word, `@(X)` is `$(@ X)`; `?` rather than `!` for the
status form; P extensions specified here rather than taken from the Coconut
package; glob without match is an error in the first version. `it` is the
draft's pipe placeholder (alternative considered: `$_`).

A pass on the spelling of the operators (`|$`, `?>`, `$?`) is planned once
their semantics are agreed.

Candidates left out: a `glob()` helper or word-list form for P, a `lines`
helper, `$'…'`, process substitution `<(…)`, streaming P stages, `$?` as
last status, path literals.

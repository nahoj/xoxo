# xoxo language specification

**Status: DRAFT 0.4 (2026-11-15).** Nothing here is settled. Items tagged
`OPEN-x` are decisions still to be confirmed; they are listed in §15.

Changes from 0.3:

- Open forms (`$ `, `@ `) only at the start of a statement, of an operand of
  `&&`/`||`, after `return`, in a compound statement header, or as an operand
  of `not`/`and`/`or`/a comparison. Never in an assignment value, inside
  brackets opened in P, or as a word of a command (§7). With parentheses,
  the mode sigil is written outside: `$(…)`, `?(…)`, `@(…)`.
- Mode and capture are separate: an open form only switches the mode; `$ L`
  and `?(L)` give a `Result`, `$(L)` gives the captured text (§4).
- Captures are written as redirections without a target (`make 2> ?> .err`)
  and replace `? E`, `$? E`, `$?(E)` and the implicit capture of `?>` (§4.3).
- `$?` is the last status (§5.1, §6.1).
- `( L )` is a subshell without fork; `$(L)` runs as a subshell; the
  destination of output is dynamically scoped (§3.3, §4.4).
- `&&`/`||` only in a list that starts in U (§3.1). Whether their right
  operand may be Python is open (`OPEN-J`).
- Statement start: every Python keyword, soft keywords included, means P
  (§2). `else` binds to the innermost header (§2).
- Python equivalents of every construct (§12). Process objects are
  asynchronous (§13).
- "Links" are renamed *value pipes*. The `|> $ ` alias of `|$` is removed.
- Display rule: by the root of the expression (§9.3). `! p` gives a `Result`.
- Smaller: a `str` written to stdin ends with a newline; `>&2`; bash rules in
  double quotes and no `r'…'` (`OPEN-E`); `it` counts free occurrences only;
  `@` is matrix multiplication in P; `[` `]` `{` `}` are word characters in U.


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
evaluation reaches it. Running a command creates a process object (§13);
the language waits for it immediately, unless the list ends with `&`.

Text is U:

- at the start of a top-level statement (§2);
- after `$ `, and inside `$(…)`, `?(…)`, `${ … }` and `( … )` groups;
- after `|`, `|&`, `|$ `, `&&`, `||`.

Text is P everywhere else, in particular after `@ `, inside `@(…)`, and after
`|>`, `?>`, `<|`.

Design rules:

1. **Lexical modes.** Whether a character belongs to U or P is found by
   scanning the text left to right, tracking quotes and brackets. It never
   depends on runtime state (defined names, existing commands, aliases).
2. **Sigils.** `$` introduces Unix and `@` introduces Python. `?` (in `?(` and
   `?>`) asks for a `Result`. In P, `@` after an operand stays Python's
   matrix multiplication.
3. **Open and delimited forms.** An open form (`$ `, `@ `, with a space)
   switches the mode and extends to the right as far as it can, so a line is
   typed left to right without closing anything. It is allowed only where
   an expression starts and nothing can follow it (§7). A delimited form
   (`$(…)`, `?(…)`, `@(…)`) is used inside something else; its sigil is
   always written outside the parentheses. Open forms never capture;
   `$(…)` captures.
4. **No re-interpretation of values.** A value inserted into a command is
   never split on whitespace nor globbed. One value is one argument; a list
   is several.
5. **Unix parts read like bash, Python parts read like Python.** `|`, `&`,
   `<`, `>` keep their bash meaning in U and their Python meaning in P.
6. **Visible wiring.** Where the stdin, stdout and stderr of a pipeline go,
   relative to the current destination, is decided by the operators around
   it and known from the text. The current destination itself is dynamically
   scoped, as in bash and with `contextlib.redirect_stdout` (§3.3).
7. **Python semantics.** Every construct is defined by a Python equivalent
   (§12), even when the runtime implements it differently.


## 2. Statements and default mode

A program is a sequence of statements separated by newlines or `;`.

| Statement starts with | It is |
|---|---|
| `$ ` | a U statement |
| `@ ` | a P statement |
| `@name` (decorator line) | P |
| `WORD = …`, `WORD += …` etc. (`OPEN-1`) | a P assignment |
| a Python keyword (list below) | P |
| anything else | the **default mode** of the context |

The rows are tried in this order, so `match = …` and `type = …` are
assignments.

The keywords are fixed by this specification, not taken from the running
interpreter, so that the meaning of a script does not change with the Python
version: `False` `None` `True` `and` `as` `assert` `async` `await` `break`
`case` `class` `continue` `def` `del` `elif` `else` `except` `finally` `for`
`from` `global` `if` `import` `in` `is` `lambda` `match` `nonlocal` `not`
`or` `pass` `raise` `return` `try` `type` `while` `with` `yield`. Commands
with these names are run with `$ ` (`$ type ls`, `$ import`).

The default mode is **U at top level** and **P inside a block** (including
function bodies). `$ ` and `@ ` are valid everywhere, so marked code can be
moved in and out of blocks unchanged.

```
ls -la                     # top level: U by default
@ x = compute()            # P, marked
import json                # P, keyword
for h in hosts:            # P, block keyword
    n = len(h)             #   P by default
    $ ssh @(h) uptime      #   U, marked
```

A U statement is a `list` (§3.1). `$ L` as a statement is the same as `L` in
U mode.

A decorator line starts with `@` immediately followed by a name. In U mode,
a statement starting with `@(` is a command (§3.4); decorators of the form
`@(expr)` are only available where the default mode is P.

**Statements without effect.** In P, an expression statement must
have an effect: a call, `await`, `yield`, a U form, a value pipe, a string
(docstring) or `...`. Anything else is a compile error with a hint. This
catches shell text that is also valid Python, such as `make`, `ls -la`
(`ls - la`) or `wc -l @(f)` (`wc - (l @ f)`) in a block. At the top level of
the interactive shell, expression statements are displayed (§9.3) and the
rule does not apply.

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

`elif`, `else`, `except`, `finally`, `case` start their own line. After a
line holding several headers, such a clause belongs to the innermost one, as
in Coconut and C:

```
if a: if b: x()
else: y()                  # else of `if b`
```

Outside of statement start, Python keywords mean nothing in U.


## 3. Expressions

### 3.1 Grammar

```
list      := expr ( ('&&' | '||') expr )*      # each expr starts with a U stage
expr      := a Python expression, with one more level: chain
chain     := stage ( vpipe stage )*            # left associative
vpipe     := '|>' | '?>' | '<|'                # the next stage is P
           | '|$ '                             # the next stage is U
stage     := pipeline                          # U
           | p_stage                           # P
           | '@ ' p_stage                      # P, as an operand of && / || (OPEN-J)
pipeline  := [ '!' ] element ( ('|' | '|&') element )* capture*
element   := command | group
group     := '(' list ( ';' list )* ')' redirect*
command   := env_assign* word ( word | redirect )*
env_assign:= NAME '=' word
capture   := '>' | '2>' | '&>'                 # without a target (§4.3)
p_stage   := a Python expression made of `|` (bitwise or) and tighter operators
```

A `list` starts in U. It appears as a U statement, after `$ `, and inside
`$(…)`, `?(…)`, `${ … }` and groups. `&&` and `||` exist only in a list: in
P text they are a syntax error, with a hint to use `and`/`or`. So
`if found && size > limit:` is rejected instead of running the command
`size` with its output redirected to a file named `limit`.

The mode of the first stage of a chain comes from the context (§1). The mode
of every other stage comes from the operator before it.

Precedence, tightest first:

1. inside a command: words and redirections;
2. inside a P stage: Python's arithmetic and bitwise operators;
3. `|` `|&` `|>` `?>` `|$` `<|`: one level, left associative;
4. Python's comparisons, `not`, `and`, `or`, conditional expression, lambda
   (`OPEN-H`);
5. `&&` `||`: equal precedence, left associative, as in bash (`OPEN-B`);
6. `&`, `;`.

### 3.2 Operators

`|`, `|&` are **stream pipes**: their commands run concurrently, connected
by pipes. `|>`, `?>`, `<|`, `|$` are **value pipes**: the stage on the left
finishes, its value is computed and passed to the right.

| Form | Left, right | Meaning |
|---|---|---|
| `a \| b` | U, U | one job; stdout of `a` goes to stdin of `b` |
| `a \|& b` | U, U | same, with stderr too |
| `x \|> f` | any, P | apply `f` to the value of `x` (§6.2). If `x` is a pipeline, its value here is its stdout, captured as text. |
| `p ?> f` | U, P | apply `f` to the `Result` of pipeline `p`. Nothing is captured unless `p` ends with a capture (§4.3). |
| `x \|$ p` | any, U | run pipeline `p` with the value of `x` on its stdin (§8.3) |
| `f <\| x` | P, P | apply `f` to `x` |
| `p <\| x` | U, P | run pipeline `p` with the value of `x` on its stdin |
| `a && b` | U list | evaluate `a`; if it is true evaluate `b` (Python's `and`) |
| `a \|\| b` | U list | Python's `or` |
| `! p` | U | the `Result` of `p` with its status inverted, as in bash |
| `NAME=v cmd` | | `cmd` with `NAME` added to its environment |
| `( L )` | U | run `L` as a subshell (§4.4) |

A P operand of `&&`/`||` is written `@ expr` (`OPEN-J`):

```
make && @ notify("built")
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
- A command whose first word starts with `$NAME=` is an error with the hint
  `NAME=value cmd`: it is xonsh's spelling of the environment prefix, and
  would otherwise run a command named after the value of `$NAME`.
- A pipeline that receives stdin twice (`x |$ a <| y`, `x |$ a < file`) is
  an error.
- In the first version a group is a whole pipeline: `( a; b ) | c` is an
  error.
- `<(`, `>(`, backquotes and `{ …; }` grouping are reserved in U.

### 3.3 Evaluation and wiring

Operands are evaluated left to right. `&&` and `||` short-circuit. The words
of a command are expanded (§5.3) when evaluation reaches that command, so in
`cd src && ls *.py` the glob is expanded after `cd` has run.

A pipeline is one job: its commands run concurrently, connected by pipes.
Its words are expanded command by command, left to right. Whether a command
is started before the words of the following commands are expanded is
unspecified.

The **current destination** is where the stdout of commands goes by default.
It is the terminal, except during the evaluation of `$(…)` (a capture
buffer) and of a redirected group (`( L ) > file`). It is dynamically
scoped: it also applies to commands run by functions called during that
evaluation, and Python's `sys.stdout` follows it. It is fixed when a job is
started, so a background job keeps the destination it started with.

For each pipeline the wiring is read from the text:

| Stream | Goes to / comes from |
|---|---|
| stdin of the first command | the value on the left of `\|$` or on the right of `<\|`; otherwise inherited |
| stdout of the last command | followed by `\|>`: captured as text. Ending with `>` or `&>`: into the `Result` (§4.3). Otherwise the current destination. |
| stderr | inherited, unless `\|&`, `2>` or `&>` |

Redirections written in a command (§5.4) override this wiring for that
command.

### 3.4 Lists in command position

When the first word of a command is `@(expr)`, the value is converted by §8.1
like any other word: a string is the command name, a list of strings is the
command and its first arguments (as in xonsh).

```
build = ["make", "-j8"]
@(build) clean
```


## 4. Running and capturing

`L` below is a `list`.

### 4.1 Forms

| Form | stdout of the commands | Value |
|---|---|---|
| `L` or `$ L` as a statement | current destination | discarded; recorded as `$?` (display: §9.3) |
| `L &` as a statement | current destination | a job, registered with the runtime |
| `$ L` as a P value (§7) | current destination | the value of `L`: a `Result`, or a Python value when `L` ends in P |
| `?(L)` | current destination | same as `$ L` |
| `?(L &)` | current destination | the job; `.wait()` gives its `Result` |
| `$(L)` | captured; runs as a subshell | the captured text, trailing newlines stripped; or the value of `L` when it is not a `Result` |
| `${ L }` (post-MVP) | captured, in the current context | same as `$(L)` |

`$ L` and `?(L)` are the same thing, open and delimited. Where an open form
is not allowed (an assignment value, inside brackets), `?(L)` is used:

```
if $ git diff --quiet: print("clean")
ok = ?(git diff --quiet)
```

`$(…)`, `?(…)` and `$ ` cover the whole list, across `&&` and `||`
(`OPEN-A`):

```
root = $(cd @(d) && git rev-parse --show-toplevel)    # cwd is unchanged afterwards
ref  = $(git symbolic-ref -q --short HEAD || git rev-parse --short HEAD)
```

In `$(L)`, the captured text is everything written to the capture buffer
while `L` is evaluated, by every command of the list. When `L` ends in a P
stage its value is returned unchanged and the text is dropped:

```
files = $(ls |> .splitlines())        # a list
n = $(git rev-list --count HEAD |> int)
```

In a U word, `$(L)` gives the same value, converted to arguments by §8.1,
and `@(X)` is the value of `X`, converted the same way.

### 4.2 Background

`&` ends a statement like `;` does. The statement is then evaluated as a
whole in the background and must end in a U stage. Inside `?(…)`, a final
`&` makes the value the job instead of its `Result`: `j = ?(make &)`.

### 4.3 Captures (`OPEN-K`)

A redirection operator with no target, followed by whitespace and then the
end of the pipeline, is a **capture**. It puts output into the `Result`:

| Capture | Into the `Result` |
|---|---|
| `>` | stdout of the last command, as `.out` |
| `2>` | stderr of every command of the pipeline, as `.err` |
| `&>` (same as `> 2>`) | both, plus `.outerr`: both streams interleaved in the order they were read (exact within each stream, best effort between them) |

Without a capture, `.out` and `.err` are `None`.

A capture is allowed only at the end of a pipeline whose `Result` is
delivered to Python:

- the last pipeline of `?(…)`, or of `$ L` used as a P value;
- a pipeline followed by `?>`;
- a pipeline followed by `&` (the job's `Result` holds the capture).

Anywhere else it is an error, because the capture would be lost (end of a
statement, before `&&`, `||`, `|`, `|>`, `|$`, inside `$(…)`). To discard a
stream, redirect it to `/dev/null`.

```
r = ?(make -j8 &>)
if not r: print(r.err)
make -j8 2> ?> .err.splitlines() |> len
pytest 2> &
```

A capture at the end of a pipeline applies to the whole pipeline: in
`a | b 2>` the stderr of `a` and `b` is captured, whereas `a | b 2> f`
redirects only the stderr of `b`.

### 4.4 Subshells

A group `( L )` and `$(L)` run as a **subshell**, without a fork: the working
directory, the environment variables and the directory stack are saved
before and restored after. `exit` inside a subshell leaves the subshell with
that status. Python state is not isolated: a P operand that mutates an
object has a visible effect.

```
(cd src && make)
(cd build && cmake .. && make) > build.log
```

`${ L }` (post-MVP) captures like `$(L)` but in the current context, as
ksh93's and bash 5.3's `${ cmd; }`. It is told apart from `${NAME}` by the
whitespace after `{`.

A deferred command is a function: `def deploy(): $ make && git push`.


## 5. Words

### 5.1 Parts

A word is a run of adjacent parts with no whitespace between them.

| Part | Meaning |
|---|---|
| bare text | literal |
| `\c` | the character `c`, literal (`foo\ bar`, `\*`, `\$`, `\@`, `\;`). Backslash-newline joins lines. |
| `$NAME`, `${NAME}` | value of the environment variable as a string, one argument. Error if unset. |
| `${NAME:-default}` | the value, or `default` when unset or empty |
| `$?` | the exit status of the last command, as a string |
| `$(L)` | value of the list `L`, converted by §8.1. Captured text is one argument. |
| `@(X)` | value of the Python expression `X`, converted by §8.1 |
| `*` `?` `[…]` `**` | glob |
| `~`, `~user` | home directory, at the start of a word or of an `env_assign` value |
| `{a,b}`, `{1..5}`, `{a..e}` | brace expansion; `{}` and `{x}` are literal |
| strings | §5.2 |

`$` followed by anything else (whitespace, end of word) is an error: write
`\$` or quote it.

`@` is special only in `@(`. Elsewhere it is literal: `user@host`,
`@scope/pkg`, `HEAD@{1}`, `curl -d @file` need no quoting (`OPEN-5`).

`(` inside a word is an error, except in `$(`, `@(`.

xonsh's forms are reserved so that they can come back as sugar (§6.4)
without changing a working program: a word starting with `$[`, `![`, `!(` or
`@$(` is an error whose hint gives the xoxo form (`cmd` or `$ cmd`; `?(…)`;
`?(… &>)`; `@($(…).split())`). `@$(` inside a word (`user@$(hostname)`) stays
a literal `@` followed by a substitution.

A glob in command position is an error.

`#` at the start of a word begins a comment.

`$NAME` is never split. A variable holding a command with arguments
(`EDITOR="code -w"`) is used as `@(shlex.split($EDITOR)) file`; a shorter
form is `OPEN-M`.

### 5.2 Strings (`OPEN-E`)

| Form | Content |
|---|---|
| `'…'` | literal: no escapes, no substitution |
| `"…"` | `$NAME`, `${NAME}`, `$?`, `$(…)`, `@(…)` are substituted. `\\`, `\"`, `\$`, `\@` and backslash-newline are escapes; any other backslash is kept literally, as in bash. Backquotes are literal. |
| `'''…'''`, `"""…"""` | as the one-quote form; may contain newlines and the quote character |

One-quote strings may also span lines. Single quotes stay literal as in bash
because programs passed as arguments (`jq`, `awk`, `sed`, regexes) rely on
it. Double quotes follow bash for the same reason: `"\bfoo"`, `"\d+"`,
`"a\|b"` reach the program unchanged.

Inside `$(…)` and `@(…)` within double quotes, scanning starts afresh, so
quotes nest: `"$(git log -1 --format="%h")"`.

For C escapes or Python string semantics (f-strings), use `@("…\n")` or
`@(f"…")`.

### 5.3 Expansion

For each word, when its command is reached (§3.3), in this order:

1. brace expansion (on the source text);
2. tilde expansion;
3. `$NAME`, `$?`, `$(…)`, `@(…)` substitution. A list value produces one
   word per element, combined with the rest of the word like a brace
   expansion (`@(names).txt`);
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
| `<<< word` | stdin from the string, followed by a newline |
| `> word`, `>> word` | stdout to file (truncate, append) |
| `2> word`, `2>> word` | stderr to file |
| `&> word`, `&>> word` | stdout and stderr to file |
| `2>&1`, `1>&2`, `>&2` | merge one stream into the other; written without spaces |
| `>`, `2>`, `&>` without a target | capture (§4.3) |

The target must expand to exactly one string. There are no heredocs: use a
triple-quoted string with `<<<`, or `<|`.


## 6. Python side

P is Python (the version of the running interpreter) plus the operators of
§3 and the forms below. It does not depend on the Coconut compiler.

### 6.1 Unix forms

| Form | Value |
|---|---|
| `$ L` | where allowed (§7): the value of `L` (§4.1) |
| `$(L)`, `?(L)` | §4.1 |
| `$NAME` | environment variable, as the typed Python value held by the runtime (`$PATH` is a list). Assignable and deletable. |
| `$?` | the `Result` of the last command |

`$?` is a `Result` rather than an `int`, so that `if $?:` means success as
`if $ cmd:` does. Comparing a `Result` with an `int` raises `TypeError`, so
`$? == 0` fails loudly; write `$?.rc == 0`.

In P, `@` and `@=` after an operand are Python's matrix multiplication.

### 6.2 The function side of `|>`, `?>` and `<|`

`x |> f` and `f <| x` apply the function side `f` to the value `x`. It is
one of:

| Function side | Result |
|---|---|
| contains a free occurrence of the name `it` | evaluated with `it` bound to the value |
| starts with `.` | shorthand for `it.…`: `.splitlines()`, `.name` |
| any other expression | must evaluate to a callable, called with the value |

An occurrence of `it` is free when it is not bound inside the function side
by a lambda, an arrow lambda, a comprehension or a nested value pipe. So
`x |> (it => it * 2)` calls the lambda with `x`.

```
ls -la |> .splitlines() |> len
curl -s $API/items |> json.loads |> it["items"][:3]
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name' |> .splitlines()
make -j8 2> ?> .err.splitlines() |> len
```

`it` is bound by the nearest enclosing value pipe. Elsewhere it is an
ordinary name. (`_`, as in Coconut's implicit lambdas, was considered; it
conflicts with the throwaway variable, `case _:`, gettext and the REPL's
last value.)

A P stage stops before a comparison, `not`, `and`, `or`, `if … else` and
lambda (`OPEN-H`): `ls |> len > 3` is `(ls |> len) > 3`. A stage that needs
one of these is parenthesized: `x |> (it if it else [])`.

All value pipes are at one level, left associative (`OPEN-G`):
`jq . <| data |> json.loads` is `(jq . <| data) |> json.loads`. As in
Coconut, `f <| g <| x` is `(f <| g) <| x`; write `x |> g |> f`.

### 6.3 Arrow lambdas

`x => expr` and `(x, y) => expr` are `lambda x: expr` and
`lambda x, y: expr`, with the precedence of `lambda`.

### 6.4 Not included

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]`
(they collide with `$(` and `$[`). Left for later, compatible with this
design: starred and none-aware pipes, composition `..`, none-aware
operators, implicit lambdas `(=> _ + 1)`. Not planned: implicit application
`f x`, operator functions, pattern matching, `data`, `where`, tail call
optimization.

From xonsh: `$[…]`, `![…]`, `!(…)`, `@$(…)` may come back later as sugar;
they are reserved meanwhile (§5.1). `XONSH.md` lists every difference from
xonsh visible to a user.
`! (…)` with a space is a negated group. Not planned: `${expr}`, macros,
`?`/`??` help suffixes, backquote globs, `p"…"` path strings, `and`/`or`
between commands, the `e>o` family of redirections.


## 7. Where things end

All rules apply to unquoted text outside brackets opened in the region.

**A command** ends before the first of:

- `|`, `|&` (the pipeline continues with another command)
- `|>`, `?>`, `|$ `, `<|`
- `&&`, `||`
- `;`, a standalone `&`, end of line
- the `)` closing the enclosing `$(`, `?(`, `@(` or group
- in the header of a compound statement: a `:` followed by whitespace or end
  of line

Nothing else ends it. `,`, `==`, `and`, `in`, `is`, `>`, `]`, `}` are
command text:

```
if $ whoami == "root":      # WRONG: runs `whoami == root`
if $(whoami) == "root":
if $ whoami |> it == "root":
```

**P text** follows Python's grammar. Scanning left to right, it continues
until `|$ `, `&&` or `||`, after which the text is U, or until `;`, a `&`
not followed by an operand, end of line, or a closing bracket of the
enclosing code. Inside it `|`, `&`, `<`, `>` are Python operators.

**Open forms.** `$ L` contains a whole `list` and `@ X` the rest of the P
text: they extend to `;`, a standalone `&`, end of line, the `)` of the
enclosing delimited form, or the `:` of a compound statement header. They
are allowed only:

- at the start of a statement;
- at the start of an operand of `&&` or `||` (`@ ` only, `OPEN-J`);
- in P: after `return`; in a compound statement header (`if`, `elif`,
  `while`, `for … in`, `with`); as the operand of `not`, `and`, `or` or a
  comparison.

They are not allowed in the value of an assignment (`=`, augmented,
annotated, `:=`), inside brackets opened in P (call arguments, displays,
subscripts, parentheses), or as a word of a command. Use `?(…)`, `$(…)`,
`@(…)` there: with parentheses, the sigil is written outside, so `($ L)`
and `(@ X)` are errors.

```
if $ test -d .git && git diff --quiet: print("clean")
while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)
return $ make
x = ?(make)                 # not: x = $ make, nor x = ($ make)
print($(ls))                # not: print($ ls)
```


## 8. Conversions

### 8.1 Value to arguments (`$(…)`, `@(…)` in a word)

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
| `str` | encoded, followed by a newline unless empty or already ending with one |
| `bytes` | unchanged |
| other iterable of `str`/`bytes` | each element followed by a newline |
| anything else | error |

When the left side of `|$` is a pipeline, the value is its captured stdout.
The newline rule makes `ls |> it.upper() |$ wc -l` count every line, as
`<<<` does in bash.


## 9. Evaluation details

### 9.1 Truth

- A `Result` is true when the exit status is 0 (status of the last command
  of the pipeline; `pipefail` is a runtime option).
- `&&` and `||` are Python's `and` and `or`: a P operand counts by its Python
  truth value, so `None` is false (`OPEN-I`). Their value is the value of
  the last operand evaluated.
- A Python exception is not a failure: it propagates and aborts the
  statement.

### 9.2 Failure of a command (`OPEN-8`)

Not decided. The questions are:

- whether `$(L)` and `p |> f` raise a `CommandError` carrying the `Result`
  when the command fails, rather than returning the text of a failed
  command;
- whether a failing statement raises, at the prompt and in scripts, and in a
  `&&`/`||` list which failure counts. Bash's `set -e` ignores a failure
  that is not the last operand of the list, so `test -f x && source x` does
  not abort. xonsh (`$XONSH_SUBPROC_RAISE_ERROR`, on by default, also at the
  prompt) checks the last command executed, so the same line raises.

`?(…)`, `$ L` used as a value and `?>` never raise: their value is the
`Result`. At the prompt, the status of a statement is recorded as `$?` for
the prompt to show.

### 9.3 Display

In the interactive shell, an expression statement displays its value when
the root of the expression is a P node and the value is not `None`, as the
Python REPL does. A U statement (a `list`, whatever it contains) displays
nothing.

```
ls |> .splitlines() |> len        # root is a value pipe ending in P: prints 30
@ True and $ true                 # root is `and`: prints <rc=0>
true && @ True                    # root is &&: prints nothing
```

A `Result` displays compactly: `<rc=0>`, `<rc=1 err='…'>`.


## 10. Lines, comments, continuation

- `#` starts a comment in both modes (at the start of a word in U).
- U text continues on the next line after a trailing `|`, `|&`, `|>`, `?>`,
  `|$`, `<|`, `&&`, `||` or backslash, and inside an unclosed quote,
  `$(`, `?(`, `@(` or group.
- A capture (`>`, `2>`, `&>`) at the end of a line is not a continuation.
- P follows Python's rules, plus continuation after the same trailing
  operators (except `|`).
- Blocks use Python's indentation rules; continuation lines are exempt.


## 11. Completion

Because of rule 1, the completer knows its position from the text before the
cursor, without guessing and without running anything:

| Position | Candidates |
|---|---|
| U, command position (statement start, after `$ `, `$(`, `?(`, `(`, `\|`, `\|&`, `\|$ `, `&&`, `\|\|`) | commands, aliases |
| U, argument position | external completers (carapace, fish, bash), paths |
| after `$` | environment variables |
| P (after `@ `, `@(`, `\|>`, `?>`, `<\|`, in a block) | Python names and attributes |
| after `\|> .` when the left side is U | `str` attributes |
| after `?> .` | `Result` attributes |


## 12. Python equivalents

Each construct is defined by the Python below. `run`, `capture`, `subshell`,
`destination`, `last_result` and `CAPTURE` are runtime helpers (§13); names
are provisional. `P` stands for the list of `Command(words, redirects, env)`
of a pipeline, its words expanded when reached.

| xoxo | Python |
|---|---|
| `p` | `run(P).wait()` |
| `p &` | `run(P)` |
| `p 2>` (capture) | `run(P, stderr=CAPTURE).wait()` |
| `! p` | `run(P).wait().inverted()` |
| `a && b`, `a \|\| b` | `A and B`, `A or B` |
| `x \|> f` | `f(X)` |
| `x \|> g(it)` | `(lambda it: g(it))(X)` |
| `x \|> .m()` | `X.m()` |
| `p \|> f` | `f(run(P, stdout=CAPTURE).wait().text())` |
| `p ?> f` | `f(run(P, …captures…).wait())` |
| `x \|$ p`, `p <\| x` | `run(P, stdin=X).wait()` |
| `f <\| x` | `f(X)` |
| `$ L`, `?(L)` | `L` |
| `$(L)` | `capture(lambda: L)` |
| `( L )` | `with subshell(): L` |
| `( L ) > f` | `with subshell(), destination(open(f, "w")): L` |
| `$?` | `last_result()` |
| `$NAME` | `env["NAME"]` |

with

```python
def capture(thunk):
    with subshell(), destination(Buffer()) as buf:
        value = thunk()
    return buf.text() if isinstance(value, Result) else value
```

`destination` sets the current destination (§3.3) in a `ContextVar`.
`sys.stdout` is replaced once by a proxy that writes to the current
destination, which keeps `print` correct across threads and asyncio tasks.


## 13. Runtime interface

The compiler turns each pipeline into one runtime call. Names below are
provisional.

- `run(commands, stdin=…, stdout=…, stderr=…) -> Job` where `commands` is a
  list of `Command(words, redirects, env)` joined by `|` or `|&`, and each
  stream is "inherit", "capture", a destination or a value to write. The job
  starts at once and runs asynchronously.
- `Job`: a running pipeline. `.wait()` blocks and returns the `Result`; a
  job is also awaitable (`await job`), for asynchronous Python code. The
  language waits implicitly, so code that runs commands is ordinary
  synchronous Python.
- `Result`: `.rc` (last command, or `pipefail`), `.rcs` (every command),
  `.out`, `.err`, `.outerr` (`None` when not captured), true when `rc == 0`,
  `.inverted()`.
- `CommandError(result)`.
- `subshell()`, `destination(d)`: context managers (§12).

Everything else (`&&`, `||`, `|>`, `<|`, `?>`, `it`) compiles to ordinary
Python.

The first implementation maps `run` onto the xonsh runtime, which takes a
whole pipeline at once. A later runtime may instead make each command a
Python process object and connect them one by one (start `a` with its stdout
on a pipe, then start `b` reading from it); §3.3 leaves the order of starts
unspecified so that both are conforming.

Aliases, builtins (`cd`, `exit`, …), job control, history, the prompt and
the error-raising options belong to the runtime and have no syntax.


## 14. Examples

```
ls -la | grep py
EDITOR=vim git rebase -i HEAD~3
test -d build || mkdir build && cd build
find . -name '*.orig' -exec rm {} \;
rg '\bfoo\b' src
ssh user@host uptime
echo "Hello $USER, you have @(len(todo)) items"
echo "exit status: $?"
(cd src && make)
$ type ls

ls -la |> .splitlines() |> len
n = $(git rev-list --count HEAD |> int)
git commit -m @(f"wip {n}")
rm $(fd -e pyc |> .splitlines())
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name'
root = $(cd @(d) && git rev-parse --show-toplevel)

for f in Path("src").rglob("*.py"): $ wc -l @(f)
if $ git diff --quiet: print("clean")
while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)

r = ?(make -j8 &>)
if not r: print(r.err)
make -j8 2> ?> .err.splitlines() |> len
```


## 15. Open decisions

| Tag | Question | Draft choice |
|---|---|---|
| `OPEN-A` | Do `$ `, `$(`, `?(` cover one pipeline or the whole `&&`/`\|\|` list? | the whole list, so that `$(cd d && cmd)` captures `cmd` |
| `OPEN-B` | Precedence of `&&`/`\|\|`: bash's (equal, left associative, looser than every Python operator) or Python's `and`/`or` levels? | bash's |
| `OPEN-H` | Where do value pipes sit among Python operators, i.e. how far does a P stage extend? | Coconut's level: looser than `\|`, tighter than comparisons |
| `OPEN-I` | A P operand of `&&`/`\|\|` that is `None` | false, as with `and`/`or` |
| `OPEN-J` | After `&&`/`\|\|`, is `@ X` a Python operand (`make && @ notify()`), or a command given as a value, like `@(build) clean` (`true && @ True` runs `True`)? In the second reading `&&`/`\|\|` join only commands, `OPEN-I` disappears, and a Python action after a command is written `if $ make: notify()`. | to think about |
| `OPEN-K` | Spelling and scope of the `Result` forms: `?(L)`, `?>`, captures without a target (`>`, `2>`, `&>`) | as stated |
| `OPEN-G` | All value pipes at one level, left associative; `\|$` needs a space after, `?>` a space before in U | as stated |
| `OPEN-E` | String rules of §5.2 (bash rules in double quotes, no `r'…'`) | as stated |
| `OPEN-F` | `@@` / `$$` limited to the top level | yes |
| `OPEN-M` | A short form for an env var holding a command with arguments (`$EDITOR`) | to find |
| `OPEN-1` | `WORD = …` at statement start is a P assignment without `@ ` | yes |
| `OPEN-5` | No `@name` shorthand for `@(name)` | no shorthand |
| `OPEN-8` | When does a failing command raise (§9.2)? | none yet |

Settled so far: eager evaluation, no deferred command objects; open forms
switch the mode and never capture, `$(…)` captures, `?(L)` is `$ L`
delimited, sigils are written outside parentheses; where open forms are allowed (§7); `$(…)` and `( … )` are
subshells without fork; the current destination is dynamically scoped;
every Python keyword means P at statement start; `else` binds to the
innermost header; `$?` is the last status; the display rule of §9.3;
expression statements without effect are an error in P;
`${NAME:-default}`; P
extensions specified here rather than taken from the Coconut package; glob
without match is an error in the first version; `it` is the pipe
placeholder.

A pass on the spelling of the operators (`|$`, `?>`, `?(`) is planned once
their semantics are agreed.

Candidates left out: a `glob()` helper or word-list form for P, a `lines`
helper, `$'…'`, process substitution `<(…)`, streaming P stages, path
literals, `{ …; }` grouping, groups as stages of a pipeline, captures in the
middle of a pipeline.

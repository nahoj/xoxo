# xoxo language specification

**Status: DRAFT 0.1 (2026-11-15).** Nothing here is settled. Items tagged
`OPEN-n` are decisions still to be confirmed; they are listed in §12.

xoxo is a shell language made of two sublanguages that stay visibly separate:

- **U**, a Unix command language (words, pipes, redirections), close to bash/zsh;
- **P**, Python plus a few functional extensions inspired by Coconut.

It runs on the xonsh runtime (environment, aliases, process pipelines, jobs,
history), but the language itself is defined independently of xonsh (§10).


## 1. Design rules

1. **Lexical modes.** Every character of a program belongs to U or to P. The
   mode at any position is found by scanning the text left to right, tracking
   quotes and brackets. It never depends on runtime state (which names are
   defined, which commands exist, which aliases are set).
2. **Two sigils.** `$` introduces something from the Unix world, `@`
   something from the Python world, in both modes.
3. **Open and delimited forms.** A mode switch has an *open* form (`$ `, `@ `,
   with a space) that runs to the end of the current pipeline, so that a line
   can be typed left to right without closing anything, and a *delimited* form
   (`$(…)`, `@(…)`) for use in the middle of something else.
4. **No re-interpretation of values.** A value inserted into a command is
   never split on whitespace nor globbed. One value is one argument; a list is
   several arguments.
5. **Unix parts read like bash, Python parts read like Python.** The
   characters both languages use as operators (`|`, `&`, `<`, `>`) keep their
   bash meaning in U and their Python meaning in P. xoxo's own additions
   (`$`, `@`, `?`, `|>`) mean the same thing wherever they are allowed.


## 2. Statements and mode selection

A program is a sequence of statements separated by newlines or `;`.

The mode of a statement is decided by its first characters:

| Statement starts with | Mode |
|---|---|
| `$ ` (dollar, space) | U |
| `@ ` (at, space) | P |
| `@name` (decorator line) | P |
| a block keyword: `if` `while` `for` `with` `try` `def` `class` `match` `async` | P (compound statement) |
| `WORD = …`, `WORD += …` etc. (`OPEN-1`) | P (assignment) |
| anything else | the **default mode** of the context |

The default mode is **U at top level** (prompt, top level of a script) and
**P inside the block of a compound statement** (including function bodies).

The explicit markers `$ ` and `@ ` are valid in every context, so marked code
can be moved in and out of blocks unchanged.

```
ls -la                     # top level: U by default
@ import json              # P, marked
for h in hosts:            # P, block keyword
    n = len(h)             #   P by default inside the block
    $ ssh @(h) uptime      #   U, marked
```

Outside of statement start, Python keywords have no special meaning in U
(`echo if for in` prints `if for in`).

**Assignment rule (`OPEN-1`).** A statement whose first whitespace-delimited
word is followed by a standalone assignment operator (`=`, `+=`, `-=`, `*=`,
`/=`, `//=`, `%=`, `**=`, `|=`, `&=`, `^=`, `>>=`, `<<=`, `@=`) is a P
assignment: `x = 5`, `$EDITOR = "vim"`, `d["k"] += 1`. Targets containing
spaces (`a, b = …`, `x: int = …`) need `@ `.

**One-line blocks.** As in Python, a compound statement header may be followed
on the same line by simple statements. As in Coconut, it may also be followed
by another compound statement:

```
with open(p) as fh: for line in fh: print(line.rstrip())
```

`elif`, `else`, `except`, `finally` and `case` clauses start their own line.


## 3. Regions: where a mode switch ends

**Open U region** (after `$ ` or `? ` in P). It contains one U pipeline and
ends before the first of the following, when unquoted and not nested in
brackets opened inside the region:

- `|>`
- `&&`, `||`, `;`, a standalone `&`, end of line
- a closing `)`, `]` or `}` that belongs to the enclosing P code
- in the header of a compound statement: a `:` followed by whitespace or end
  of line

Nothing else ends it. In particular `,`, `==`, `and`, `in`, `is`, `>` are
ordinary command text:

```
x = $ whoami == "root"      # WRONG: runs `whoami == root`
x = $(whoami) == "root"     # delimited form
x = $ whoami |> it == "root"
```

**Open P region** (after `@ ` in U, or after `|>` in U). It contains one P
expression (one simple statement when `@ ` is in command position) and ends
before the first of the following, at bracket depth 0:

- `&&`, `||`, `;`, end of line
- a `&` that is not followed by an operand
- a closing bracket that belongs to the enclosing U code

Inside it `|`, `&`, `<`, `>` are Python operators:

```
echo @ x > 3                # prints True or False
echo @(x) > out.txt         # redirection
```

**Delimited forms** `$(…)`, `?(…)`, `@(…)`, `$[…]` end at their matching
bracket and can appear anywhere.


## 4. The Unix sublanguage (U)

### 4.1 Grammar

```
u_stmt    := u_list [ '&' ]
u_list    := u_item ( ('&&' | '||') u_item )*
u_item    := [ '!' ] ( pipeline | '@ ' p_simple_stmt )
pipeline  := command ( ('|' | '|&') command )* [ '|>' p_expr ]
command   := env_assign* word ( word | redirect )*
env_assign:= NAME '=' word
```

Binding, tightest first: words and redirections; `|` `|&` `|>`; `!`;
`&&` `||` (equal precedence, left associative, as in bash); `&`; `;` and
newline.

- `a | b` connects stdout of `a` to stdin of `b`. `a |& b` also connects
  stderr.
- `a | b |> f` captures the stdout of the pipeline and passes it to the P
  expression on the right (§5.2). It is exactly `@ $ a | b |> f`.
- `! pipeline` inverts success, as in bash.
- `a && b` runs `b` if `a` succeeded; `a || b` runs `b` if `a` failed (§7.2).
- A trailing `&` runs the list in the background. It is an error if the list
  contains P code.
- `NAME=value cmd args` runs `cmd` with `NAME` added to its environment. A
  statement made only of `NAME=value` is an error (use `$NAME = …`), so that a
  Python assignment typed without spaces is not silently turned into an
  environment variable.
- `a | @ f` (a P stage after `|`) is reserved for streaming and is an error
  in this version.
- `(` and `)` outside `$(…)`/`@(…)`, `<(`, `>(` and backquotes are reserved.
  There is no subshell or `{ …; }` grouping.

### 4.2 Words

A word is a run of adjacent parts with no whitespace between them:

| Part | Meaning |
|---|---|
| bare text | literal |
| `\c` | the character `c`, literal (`foo\ bar`, `\*`, `\$`, `\@`, `\;`). Backslash-newline joins lines. |
| `'…'` | literal, no escapes, may span lines |
| `"…"` | literal except `$NAME`, `${NAME}`, `$(…)`, `@(…)`; backslash is literal except before `$` `@` `"` `\` and newline (`OPEN-6`) |
| `$NAME`, `${NAME}` | value of the environment variable as a string, one argument. Error if unset. |
| `$(u_list)` | runs it, captures stdout, strips trailing newlines, one argument |
| `@(p_expr)` | Python value, converted by §6.1 |
| `@ p_expr` | same, open form; only at the start of a word, and necessarily the last word of its pipeline |
| `*` `?` `[…]` `**` | glob |
| `~`, `~user` | home directory, at the start of a word or of an `env_assign` value |
| `{a,b}`, `{1..5}`, `{a..e}` | brace expansion; `{}` and `{x}` are literal |

`@` is special only in `@(` (anywhere in a word) and in `@ ` (start of a
word). Elsewhere it is literal: `user@host`, `@scope/pkg`, `HEAD@{1}`,
`curl -d @file` need no quoting (`OPEN-5`). A lone `@` argument must be
quoted (`git diff '@'`).

`#` at the start of a word begins a comment.

There are no string prefixes in U (`r'…'` is the word `r…`). Python strings
are written `@ f"…"` or `@(r"…")`.

### 4.3 Expansion

For each word, in this order:

1. brace expansion (on the source text);
2. tilde expansion;
3. `$NAME`, `$(…)`, `@(…)` substitution. A list value produces one word per
   element, combined with the rest of the word like a brace expansion
   (`@(names).txt`);
4. globbing. Only glob characters written unquoted in the source are active;
   substituted values are matched literally. A pattern with no match is an
   error (`OPEN-6`). Names starting with `.` are matched only by patterns
   that start with `.`.

Results are never split or expanded again.

### 4.4 Redirections

| Syntax | Meaning |
|---|---|
| `< word` | stdin from file |
| `<<< word` | stdin from the string |
| `> word`, `>> word` | stdout to file (truncate, append) |
| `2> word`, `2>> word` | stderr to file |
| `&> word`, `&>> word` | stdout and stderr to file |
| `2>&1`, `1>&2` | merge one stream into the other |

The target word must expand to exactly one string. There are no heredocs: use
a Python string and `|> $ cmd`. xonsh's `e>o`, `a>`, `o>` spellings are not
supported.


## 5. The Python sublanguage (P)

P is Python (the version of the running interpreter) with the additions below.
It does not depend on the Coconut compiler (`OPEN-3`).

### 5.1 Unix forms in P

| Form | Value |
|---|---|
| `$NAME` | environment variable, as the typed Python value held by the runtime (`$PATH` is a list). Assignable and deletable: `$NAME = v`, `del $NAME`. |
| `$ pipeline`, `$(u_list)` | runs it; captured stdout as `str`, trailing newlines stripped |
| `? pipeline`, `?(u_list)` | runs it attached to the terminal; a `Result` with `.rc`, true when `rc == 0`. Never raises. (`OPEN-4`) |
| `$[word …]` | the expanded words as a `list[str]`; nothing is run (`OPEN-7`) |

The open forms are operands that extend to the right as far as §3 allows:
`1 + $ echo 2`, `not ? test -f x`, `f($ ls)`.

At statement start, `$ ` introduces a full U statement (`&&`, `||`, `&`
allowed), not just a pipeline.

### 5.2 Forward pipe `|>`

`x |> rhs` passes the value of `x` to `rhs`. The right-hand side is one of:

| Right-hand side | Result |
|---|---|
| contains the name `it` | `rhs` evaluated with `it` bound to the value |
| starts with `.` | shorthand for `it.…`: `.splitlines()`, `.name` |
| `$ pipeline` or `? pipeline` | the pipeline is run with the value on stdin (§6.3) |
| any other expression | must evaluate to a callable, which is called with the value |

```
ls -la |> .splitlines() |> len
curl -s $API/items |> json.loads |> it["items"][:3]
@ rows |> json.dumps |> $ jq '.[] | .name'
```

`it` is bound by the nearest enclosing `|>` right-hand side. Outside of one
it is an ordinary name.

`|>` is left associative. It binds looser than `|` (bitwise or) and all
arithmetic, and tighter than comparisons, `not`, `and`, `or`, the conditional
expression and lambdas. So `ls |> len > 3` is `(ls |> len) > 3`.

### 5.3 Arrow lambdas

`x => expr` and `(x, y) => expr` are `lambda x: expr` and
`lambda x, y: expr`. Same precedence as `lambda`; parenthesize when used as
the right-hand side of `|>`.

### 5.4 Not included

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]`
(they collide with `$(` and `$[`), composition `..`, backward and starred
pipes, implicit application `f x`, operator functions, pattern matching,
`data`, `where`, tail call optimization, none-aware operators.

From xonsh: `![…]` and `$[…]` as uncaptured forms (a U statement is already
uncaptured), `@$(…)`, `${expr}`, macros, `?`/`??` help suffixes, backquote
globs, `p"…"` path strings, `and`/`or` between commands.


## 6. Crossing the boundary

### 6.1 Python value to arguments (`@(…)`, `@ …`)

| Value | Arguments |
|---|---|
| `str` | one, unchanged |
| `os.PathLike` | one, `os.fspath(v)` |
| `bytes` | one, `os.fsdecode(v)` |
| `int`, `float` | one, `str(v)` |
| other iterable | one per element, each converted by the rows above; an empty iterable gives no argument |
| `None`, anything else | error |

### 6.2 Captured output to Python value

Stdout is decoded with the runtime's encoding and all trailing newlines are
removed. Stderr is not captured.

### 6.3 Python value to stdin (`x |> $ cmd`)

| Value | Bytes written |
|---|---|
| `str` | encoded |
| `bytes` | unchanged |
| other iterable of `str`/`bytes` | each element followed by a newline |
| anything else | error |


## 7. Evaluation

### 7.1 Where output goes

The stdout of a pipeline goes to the terminal unless something consumes it:

- a `|>` to its right;
- an enclosing expression (`x = $ cmd`, `f($(cmd))`, `"…$(cmd)…"`).

So `ls`, `$ ls` as a statement, and the last command of
`@ data |> json.dumps |> $ jq .` are all attached to the terminal, while
`x = $ ls` and `ls |> len` capture.

In the interactive shell, a P expression statement displays its value when it
is not `None`, as the Python REPL does. This includes chains ending in P:
`ls |> .splitlines() |> len` prints `30`.

### 7.2 Success

`&&`, `||` and `!` look at the success of each item:

- a U pipeline succeeds when its exit status is 0 (the status of the last
  command; a `pipefail` option belongs to the runtime);
- a P expression succeeds when its value is true or `None`;
- any other P statement succeeds;
- a Python exception is not a failure: it propagates and aborts the statement.

### 7.3 Failure of a captured command (`OPEN-8`)

When `$ cmd` or `$(cmd)` is used as a value and `cmd` exits with a non-zero
status, a `CommandError` carrying `.rc` and the captured output is raised.
`?` never raises. Whether a failing *statement* raises is a runtime option
(off at the prompt, on in scripts).


## 8. Lines, comments, continuation

- `#` starts a comment in both modes (at the start of a word in U).
- A U statement continues on the next line after a trailing `|`, `|&`, `|>`,
  `&&`, `||` or backslash, and inside an unclosed quote or bracket.
- P follows Python's rules, plus continuation after a trailing `|>`.
- Blocks use Python's indentation rules. Continuation lines are not subject
  to them.


## 9. Why completion is predictable

Because of rule 1, the completer knows from the text before the cursor which
of these positions it is in, without guessing and without running anything:

| Position | Candidates |
|---|---|
| U, command position | commands, aliases |
| U, argument position | external completers (carapace, fish, bash), paths |
| after `$` | environment variables |
| P (after `@ `, `@(`, `|>`, in a block) | Python names and attributes |
| after `|> .` when the left side is a U pipeline | `str` attributes |


## 10. Runtime interface

The language needs only these operations from its runtime. The first
implementation maps them to xonsh; another runtime could build each command as
a Python object and compose them with ordinary operators.

- `command(argv, env_overlay, redirects)`, `pipe(commands, stderr_too)`
- `run(pipeline, stdin=None, capture=False, background=False) -> Result`
- `expand(word) -> list[str]` (brace, tilde, glob)
- `env` mapping (typed read/write, string view for children)
- command lookup: aliases, builtins (`cd`, `exit`, …), `$PATH`

Aliases, builtins, job control, history, prompt and error-raising options are
runtime concerns and have no syntax.


## 11. Examples

```
ls -la | grep py
EDITOR=vim git rebase -i HEAD~3
test -d .git || git init
find . -name '*.orig' -exec rm {} \;
rg "\bfoo\b" src
ssh user@host uptime
echo "Hello $USER, you have @(len(todo)) items"

ls -la |> .splitlines() |> len
n = $ git rev-list --count HEAD |> int
git commit -m @ f"wip {n}"
rm @($ fd -e pyc |> .splitlines())

for f in $[src/**/*.py]: $ wc -l @(f)
if ? git diff --quiet: print("clean")
while not ? ping -c1 -W1 @(host) > /dev/null: time.sleep(1)

@ rows |> json.dumps |> $ jq '.[] | .name'
curl -s $API/items |> json.loads |> it["items"] |> len
```


## 12. Open decisions

| Tag | Question | Draft choice |
|---|---|---|
| `OPEN-1` | Is `WORD = …` at statement start a P assignment without `@ `? | yes |
| `OPEN-2` | Open regions are one pipeline long; `|>` binds like `|` in U | yes |
| `OPEN-3` | P extensions are specified here and implemented without Coconut; `f$(x)` is dropped; `it` and leading `.` replace implicit partials | yes |
| `OPEN-4` | Status operator spelled `?` rather than `!`, because `if ! cmd:` reads as a negation to bash users | `?` |
| `OPEN-5` | No `@name` shorthand for `@(name)`, to keep `user@host`, `@scope/pkg`, `curl -d @file` literal | no shorthand |
| `OPEN-6` | Backslash is literal in `"…"` (bash rule, keeps `"\bfoo"` intact); a glob with no match is an error (zsh/fish rule) | as stated |
| `OPEN-7` | `$[words]` as a word-list literal in P | yes |
| `OPEN-8` | A failing captured command raises | yes |

Candidates left out of this draft: `$'…'` strings with C escapes, a `lines`
helper (`$ ls |> lines`), process substitution `<(…)`, streaming stages
(`a | @ f`), a lazy command object, `$?`, path literals.

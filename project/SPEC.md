# xoxo language specification

**Status: DRAFT 0.4 (2026-11-15), amended 2026-11-17, 2026-11-18, 2026-11-19 and 2026-11-22.**
Nothing here is settled. Items tagged `OPEN-x` are decisions still to be confirmed; they are listed in §15. Amendments since 0.4 are listed in `ARCHITECTURE.md` §17; the most visible are the capture forms (`![…]`, `!(…)`, flags), which replace `?(…)`, `?>` and target-less captures, and one-line nested blocks (§2, 2026-11-18; clauses in Python's columns 2026-11-19, to review: the block's indentation is an interim). 2026-11-22: `![…]` holds several lists, the groups `{ L }` and `${ L }` (§4.4), and brackets that match in U (§5.1). 2026-11-22, later: string aliases are xoxo U, `alias`/`unalias`, function aliases (§13.1, decisions 135–137); glob classes are bash's, through wcmatch, with `dotglob`, `nocaseglob`, `globfollow` (§5.1, §5.3, decision 138; built).

Changes from 0.3:

- Open forms (`$ `, `@ `) only at the start of a statement, of an operand of `&&`/`||`, after `return`, in a compound statement header, or as an operand of `not`/`and`/`or`/a comparison. Never in an assignment value, inside brackets opened in P, or as a word of a command (§7). With parentheses, the mode sigil is written outside: `$(…)`, `?(…)`, `@(…)`.
- Mode and capture are separate: an open form only switches the mode; `$ L` and `?(L)` give a `Result`, `$(L)` gives the captured text (§4).
- Captures are written as redirections without a target (`make 2> ?> .err`) and replace `? E`, `$? E`, `$?(E)` and the implicit capture of `?>` (§4.3).
- `$?` is the last status (§5.1, §6.1).
- `( L )` is a subshell without fork; `$(L)` runs as a subshell; the destination of output is dynamically scoped (§3.3, §4.4).
- `&&`/`||` only in a list that starts in U (§3.1). Whether their right operand may be Python is open (`OPEN-J`).
- Statement start: every Python keyword, soft keywords included, means P (§2). `else` binds to the innermost header (§2).
- Python equivalents of every construct (§12). Process objects are asynchronous (§13).
- "Links" are renamed *value pipes*. The `|> $ ` alias of `|$` is removed.
- Display rule: by the root of the expression (§9.3). `! p` gives a `Result`.
- Smaller: a `str` written to stdin ends with a newline; `>&2`; bash rules in double quotes and no `r'…'` (`OPEN-E`); `it` counts free occurrences only; `@` is matrix multiplication in P; `[` `]` `{` `}` are word characters in U, which must match (§5.1).


## 1. Model

A xoxo program is a Python program with two additions:

- **Unix stages (U).** A command written in shell syntax (`cmd arg <input`) is an operand of an expression. Evaluating it runs the command; its value is a `Result`.
- **Operators that chain stages.** Some come from the shell (`|`, `|&`, `&&`, `||`), some are functional (`|>`, `<|`, `|$`). The Python side (P) also gets the placeholder `it`, arrow lambdas and one-line nested blocks.

Evaluation is eager and goes left to right, as in Python: a command runs when evaluation reaches it. Running a command creates a process object (§13); the language waits for it immediately, unless the list ends with `&`.

Text is U:

- at the start of a top-level statement (§2);
- after `$ `, and inside `$(…)`, `![…]`, `!(…)`, `${ … }`, `( … )` and `{ … }` groups;
- after `|`, `|&`, `|$ `, `&&`, `||`.

Text is P everywhere else, in particular after `@ `, inside `@(…)`, and after `|>`, `<|`.

Design rules:

1. **Lexical modes.** Whether a character belongs to U or P is found by scanning the text left to right, tracking quotes and brackets. It never depends on runtime state (defined names, existing commands, aliases).
2. **Sigils.** `$` introduces Unix and `@` introduces Python. `!` (in `![` and `!(`) asks for a process object: a `Result` or a `Job`. In P, `@` after an operand stays Python's matrix multiplication.
3. **Open and delimited forms.** An open form (`$ `, `@ `, with a space) switches the mode and extends to the right as far as it can, so a line is typed left to right without closing anything. It is allowed only where an expression starts and nothing can follow it (§7). A delimited form (`$(…)`, `![…]`, `!(…)`, `@(…)`) is used inside something else; its sigil is always written outside the brackets. Open forms never capture; `$(…)` captures stdout, and flags right after the opening bracket of `$(`, `![`, `!(` change what is captured (§4.3).
4. **No re-interpretation of values.** A value inserted into a command is never split on whitespace nor globbed. One value is one argument; a list is several.
5. **Unix parts read like a Unix shell, Python parts read like Python.** `|`, `&`, `<`, `>` keep their shell meaning in U and their Python meaning in P. xoxo aims to be better than both bash and xonsh: where they differ, neither has priority, and the better design is chosen case by case (PO, 2026-11-17).
6. **Visible wiring.** Where the stdin, stdout and stderr of a pipeline go, relative to the current destination, is decided by the operators around it and known from the text. The current destination itself is dynamically scoped, as in bash and with `contextlib.redirect_stdout` (§3.3).
7. **Python semantics.** Every construct is defined by a Python equivalent (§12), even when the runtime implements it differently.


## 2. Statements and default mode

A program is a sequence of statements separated by newlines or `;`.

| Statement starts with | It is |
|---|---|
| `$ ` | a U statement |
| `@ ` | a P statement |
| `@name` (decorator line, nothing after it) | P |
| `@.name` (§6.5) | P |
| `WORD = …`, `WORD += …` etc. (`OPEN-1`) | a P assignment |
| a Python keyword (list below) | P |
| a first word containing an unquoted `(` other than in `$(`, `@(`, or starting with `![` | P |
| anything else | the **default mode** of the context |

The rows are tried in this order, so `match = …` and `type = …` are assignments.

**Calls at statement start.** The first word is lexed with U rules; when it contains a `(` that does not open `$(` or `@(`, the statement is P: `print(x)`, `os.chdir(d)`, `$PATH.append(p)`, `json.loads(s)["k"]`, `!(make)`. The same holds for a first word starting with `![` (`![-e make].err`). Elsewhere in a U word these are errors (§5.1), so the rule gives a meaning to text that had none. A statement starting with `(` is a group (§4.4), and one starting with `@(` is a command (§3.4).

The keywords are fixed by this specification, not taken from the running interpreter, so that the meaning of a script does not change with the Python version: `False` `None` `True` `and` `as` `assert` `async` `await` `break` `case` `class` `continue` `def` `del` `elif` `else` `except` `finally` `for` `from` `global` `if` `import` `in` `is` `lambda` `match` `nonlocal` `not` `or` `pass` `raise` `return` `try` `type` `while` `with` `yield`. Commands with these names are run with `$ ` (`$ type ls`, `$ import`).

The default mode is **U at top level** and **P inside a block** (including function bodies). `$ ` and `@ ` are valid everywhere, so marked code can be moved in and out of blocks unchanged.

After `;`, the default mode of the next statement is the mode the previous statement started in, whatever made it so (sigil, keyword, assignment, call, default). The other rows of the table still apply. So `@ x = 3; print(x)` and `import os; os.getcwd()` are P throughout, `ls; cd src` is U throughout, and in a block `$ make; echo done` runs two commands. At the start of a line, the default mode is the context's again.

```
ls -la                     # top level: U by default
@ x = compute()            # P, marked
import json                # P, keyword
for h in hosts:            # P, block keyword
    n = len(h)             #   P by default
    $ ssh @(h) uptime      #   U, marked
```

A U statement is a `list` (§3.1). `$ L` as a statement is the same as `L` in U mode.

A decorator line starts with `@` immediately followed by a name, and ends after the decorator expression, as in Python. The expression may itself start with `@.` (§6.5): `@@.imp.functools.cache` is the decorator `@.imp.functools.cache` (`@@` alone on the first line of a file is still the default switch below). `@name` followed by more text on the same line is an error: it is how xonsh writes its decorator aliases (`@thread cmd`, `@json curl …`), which xoxo does not have; the hint gives the xoxo form (a value pipe such as `curl … |> json.loads`, or nothing for `@thread`/`@unthread`, since capture behaviour is fixed, §4.3). In U mode, a statement starting with `@(` is a command (§3.4); decorators of the form `@(expr)` are only available where the default mode is P.

**Statements without effect.** In P, an expression statement must have an effect: a call, `await`, `yield`, a U form, a value pipe, a string (docstring) or `...`. Anything else is a compile error with a hint. This catches shell text that is also valid Python, such as `make`, `ls -la` (`ls - la`) or `wc -l @(f)` (`wc - (l @ f)`) in a block. At the top level of the interactive shell, expression statements are displayed (§9.3) and the rule does not apply.

**Switching the top-level default (`OPEN-F`).** A line containing only `@@` makes P the default for the following top-level statements; a line containing only `$$` restores U. The directive is allowed at top level only; blocks are always P by default. A Python-heavy script starts with `@@`. The interactive shell exposes the current default so the prompt can show it, and records it with each history entry.

**Assignment rule (`OPEN-1`).** A statement whose first whitespace-delimited word is followed by a standalone assignment operator (`=`, `+=`, `-=`, …) is a P assignment: `x = 5`, `$EDITOR = "vim"`, `d["k"] += 1`. Targets containing spaces (`a, b = …`, `x: int = …`) need `@ `.

**One-line blocks.** The colon of a compound statement header may be followed on the same line by simple statements separated by `;` (Python), or by another compound statement (Coconut), whose colon may again be followed the same way:

```
with open(p) as fh: for line in fh: print(line.rstrip())
def tidy(d): for f in Path(d).iterdir(): if f.name.endswith("~"): f.unlink()
for f in files: if f.suffix == ".py": $ wc -l @(f)
```

Any compound header may stand there (`if`, `while`, `for`, `with`, `try`, `def`, `class`, `match` and the `async` forms), and a clause line may hold one after its own colon (`else: for f in fs: g(f)`). The statements after the last colon, separated by `;`, are all in the innermost block: `if a: if b: x(); y()` runs `y()` only when `b` holds.

A compound statement cannot follow `;` (`x(); if a: y()`), as in Python. Right after a colon or a `;`, a clause (`elif`, `else`, `except`, `finally`), `case` and a decorator are errors (`if a: else: y()`). Nothing follows the colon of `match` on its line: its `case` lines come in its indented block.

A line of nested headers means what it means with each header that follows a colon moved to a line of its own, at the column where it starts. Python's indentation rules then apply to the lines that follow: a clause lines up with its header, a statement at a header's column is in the block that holds that header, and the block of a line that ends with a colon is indented past the column of its innermost header, by any width, as in Python:

```
if a: for f in fs: g(f)
else: y()                  # else of `if a`

if a: for f in fs: g(f)
      else: y()            # else of the loop
      h()                  # in the block of `if a`, after the loop

if a: with lock: n += 1
else: n -= 1

with open(p) as fh: for line in fh:
                        n += 1
                        print(n, line.rstrip())
```

A column is counted from the start of the line, a tab to the next multiple of 8, as Python counts indentation. A clause at the column of no header is an error, and so is a clause at the column of a header that cannot take it (`with`, `def`, `class`, `match`, or a statement that has its `else` already).

The column of a header written after `@ ` is that of its keyword, and so is the column of a clause:

```
@ if a: x()
  else: y()                # lines up with `if`

@ if a: x()
else: y()                  # error: `if` starts at column 2
```

**A clause on the same line** follows a simple statement of a line that has a header colon before it, and belongs to the innermost header of that line that can take it; headers that cannot are skipped (the PO's choice, as in Coconut):

```
if a: if b: x() else: y()             # else of `if b`
if a: for f in fs: g(f) else: y()     # else of the loop
if a: with lock: n += 1 else: n -= 1  # else of `if a`
try: x() except OSError: y()
```

There `else` is a clause only when a colon follows it, so a conditional expression keeps its meaning (`if a: v = 1 if c else 2 else: v = 0`). A command takes the rest of its line (§7), so no clause follows a U statement: write the command in `![…]` (`if a: ![make] else: print("no")`) or the clause on the next line. A word `else`, `elif`, `except` or `finally` (with or without a colon) in such a command is an error, so that a clause is never an argument by mistake (§7).

Outside of statement start, Python keywords mean nothing in U.


## 3. Expressions

### 3.1 Grammar

```
list      := expr ( ('&&' | '||') expr )*      # each expr starts with a U stage
expr      := a Python expression, with one more level: chain
chain     := stage ( vpipe stage )*            # left associative
vpipe     := '|>' | '<|'                       # the next stage is P
           | '|$ '                             # the next stage is U
stage     := pipeline                          # U
           | p_stage                           # P
           | '@ ' p_stage                      # P, as an operand of && / || (OPEN-J)
pipeline  := [ '!' ] element ( ('|' | '|&') element )*
element   := command | group
group     := '(' list ( ';' list )* ')' redirect*
           | '{' list ( ';' list )* '}' redirect*     # `{` and `}` as words (§4.4)
command   := env_assign* word ( word | redirect )*
env_assign:= NAME '=' word
p_stage   := a Python expression made of `|` (bitwise or) and tighter operators
```

A `list` starts in U. It appears as a U statement, after `$ `, and inside `$(…)`, `![…]`, `!(…)`, `${ … }` and groups. `&&` and `||` exist only in a list: in P text they are a syntax error, with a hint to use `and`/`or`. So `if found && size > limit:` is rejected instead of running the command `size` with its output redirected to a file named `limit`.

The mode of the first stage of a chain comes from the context (§1). The mode of every other stage comes from the operator before it.

Precedence, tightest first:

1. inside a command: words and redirections;
2. inside a P stage: Python's arithmetic and bitwise operators;
3. `|` `|&` `|>` `|$` `<|`: one level, left associative;
4. Python's comparisons, `not`, `and`, `or`, conditional expression, lambda (`OPEN-H`);
5. `&&` `||`: equal precedence, left associative, as in bash (`OPEN-B`);
6. `&`, `;`.

### 3.2 Operators

`|`, `|&` are **stream pipes**: their commands run concurrently, connected by pipes. `|>`, `<|`, `|$` are **value pipes**: the stage on the left finishes, its value is computed and passed to the right.

| Form | Left, right | Meaning |
|---|---|---|
| `a \| b` | U, U | one job; stdout of `a` goes to stdin of `b` |
| `a \|& b` | U, U | same, with stderr too |
| `x \|> f` | any, P | apply `f` to the value of `x` (§6.2). If `x` is a pipeline, its value here is its stdout, captured as text. |
| `x \|$ p` | any, U | run pipeline `p` with the value of `x` on its stdin (§8.3) |
| `f <\| x` | P, P | apply `f` to `x` |
| `p <\| x` | U, P | run pipeline `p` with the value of `x` on its stdin |
| `a && b` | U list | evaluate `a`; if it is true evaluate `b` (Python's `and`) |
| `a \|\| b` | U list | Python's `or` |
| `! p` | U | the `Result` of `p` with its status inverted, as in bash |
| `NAME=v cmd` | | `cmd` with `NAME` added to its environment |
| `( L )` | U | run `L` as a subshell (§4.4) |
| `{ L }` | U | run `L` in the current context (§4.4) |

A P operand of `&&`/`||` is written `@ expr` (`OPEN-J`):

```
make && @ notify("built")
```

A `Result` is true when its exit status is 0 (§9.1).

Lexical details:

- `|$` is the operator only when followed by whitespace. `ls |$PAGER` is a pipe into the command named by `$PAGER`.
- `<|` is not valid in bash nor in Python, so it needs no rule.

Restrictions:

- A statement made only of `NAME=value` is an error (use `$NAME = …`), so that a Python assignment typed without spaces does not silently become an environment variable.
- A command whose first word starts with `$NAME=` is an error with the hint `NAME=value cmd`: it is xonsh's spelling of the environment prefix, and would otherwise run a command named after the value of `$NAME`.
- A pipeline that receives stdin twice (`x |$ a <| y`, `x |$ a < file`) is an error.
- In the first version a group is a whole pipeline: `( a; b ) | c` is an error.
- `<(`, `>(` and backquotes are reserved in U.

### 3.3 Evaluation and wiring

Operands are evaluated left to right. `&&` and `||` short-circuit. The words of a command are expanded (§5.3) when evaluation reaches that command, so in `cd src && ls *.py` the glob is expanded after `cd` has run.

A pipeline is one job: its commands run concurrently, connected by pipes. Its words are expanded command by command, left to right. Whether a command is started before the words of the following commands are expanded is unspecified.

The **current destination** is where the stdout of commands goes by default. It is the terminal, except during the evaluation of a form that captures stdout (a capture buffer, §4.3) and of a redirected group (`( L ) > file`). It is dynamically scoped: it also applies to commands run by functions called during that evaluation, and Python's `sys.stdout` follows it. It is fixed when a job is started, so a background job keeps the destination it started with.

For each pipeline the wiring is read from the text:

| Stream | Goes to / comes from |
|---|---|
| stdin of the first command | the value on the left of `\|$` or on the right of `<\|`; otherwise inherited |
| stdout of the last command | followed by `\|>`: captured as text. Otherwise the current destination. |
| stderr | inherited, unless `\|&` or a capture flag (§4.3) |

Redirections written in a command (§5.4) override this wiring for that command.

### 3.4 Lists in command position

When the first word of a command is `@(expr)`, the value is converted by §8.1 like any other word: a string is the command name, a list of strings is the command and its first arguments (as in xonsh).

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
| `![L]` | current destination, unless flags (§4.3) | the `Result` of `L`, after it ends |
| `!(p)` | current destination, unless flags | a `Job`: `p` is started and not waited for |
| `$(L)` | captured; runs as a subshell | the captured text, a `str`, trailing newlines stripped |
| `${ L }` | captured, in the current context | same as `$(L)` |

Each delimited form has one type: `$(…)` is a `str`, `![…]` a `Result`, `!(…)` a `Job`. So `L` must end in a U stage there; a list ending in P is an error whose hint moves the P part out (`$(ls) |> .splitlines()`). In `!(p)`, `p` is one pipeline of commands (no `&&`, `||`, group or value pipe), like a background statement (§4.2).

`![L]` is the delimited form of `$ L`. Like `$(…)` it may hold several lists separated by `;` or newlines (`![-o make; make test]`): they run in turn, a capture covers all of them, and the value is the `Result` of the last (2026-11-22). Where an open form is not allowed (an assignment value, inside brackets), `![L]` is used:

```
if $ git diff --quiet: print("clean")
ok = ![git diff --quiet]
```

`$(…)`, `![…]` and `$ ` cover the whole list, across `&&` and `||` (`OPEN-A`):

```
root = $(cd @(d) && git rev-parse --show-toplevel)    # cwd is unchanged afterwards
ref  = $(git symbolic-ref -q --short HEAD || git rev-parse --short HEAD)
```

In `$(L)`, the captured text is everything written to the capture buffer while `L` is evaluated, by every command of the list. A value pipe applies to it from outside:

```
files = $(ls) |> .splitlines()
n = $(git rev-list --count HEAD) |> int
```

In a U word, `$(L)` gives the same value, converted to arguments by §8.1, and `@(X)` is the value of `X`, converted the same way. `![…]` and `!(…)` are not words: a `Result` or a `Job` is not an argument.

### 4.2 Background

`&` ends a statement like `;` does. The statement is then evaluated as a whole in the background and must end in a U stage. To keep the job as a value, use `!(p)`: `j = !(make)`, then `j.wait()` gives its `Result`. `&` inside `$(…)`, `![…]` or `!(…)` is an error.

A `Job` is not a `Result`: its truth value and the `Result` attributes (`.returncode`, `.out`, …) are errors whose hint is `.wait()` or `![…]`, so that no wait is hidden in an attribute access.

### 4.3 Capture flags

A word made of `-` and letters, written right after the opening bracket of `$(`, `![` or `!(`, says which streams are captured. `o` is stdout and `e` stderr. A lowercase letter adds the stream to the form's default, an uppercase one removes it.

| Form | Default | With flags |
|---|---|---|
| `$(…)` | stdout | `$(-e L)`: stdout and stderr in one text, in the order written; `$(-eO L)`: stderr only |
| `![…]`, `!(…)` | nothing | `-o`: stdout into `.out`; `-e`: stderr into `.err`; `-oe`: both, separately |

A flag that changes nothing (`$(-o …)`, `![-O …]`), one that leaves `$(…)` with nothing to capture (`$(-O …)`) and any other letter are errors; the other letters are kept for later variants. A command name never starts with `-`, so the flag word takes nothing that works.

The behaviour of a form does not depend on the command: `![vim f]` and `!(fzf)` capture nothing, so interactive programs keep the terminal. A stream not captured goes to the current destination (stdout) or is inherited (stderr).

A capture covers what every command of the list writes to that stream: in `![-e a | b]` the stderr of `a` and `b` is captured, whereas `a | b 2> f` redirects only that of `b`.

Reading `.out` or `.err` of a `Result` that did not capture that stream is an error whose hint gives the flag (`![-o …]`); it is not `None`. A xonsh user who writes `![cmd].out` is told, rather than handed `None`.

```
r = ![-oe make -j8]
if not r: print(r.err)
log = $(-e make -j8)
n = ![-e make -j8].err.splitlines() |> len
j = !(-o pytest -x)
```

### 4.4 Subshells

A group `( L )` and `$(L)` run as a **subshell**, without a fork: the working directory, the environment variables and the directory stack are saved before and restored after. `exit` inside a subshell leaves the subshell with that status. Python state is not isolated: a P operand that mutates an object has a visible effect.

```
(cd src && make)
(cd build && cmake .. && make) > build.log
```

A group `{ L }` runs `L` in the **current context**, as bash's `{ L; }`: a `cd` or an assignment inside stays, and `exit` leaves the shell. It takes redirections like `( L )`: `{ make; make test; } > log`. `{` opens it only as a whole word at command position, followed by whitespace; it ends at the `}` that matches it (§5.1), so the `;` before it is optional and the `}` may touch the last word (`{ a; b }`, `{ a; b; }`, `{ a; b}`). A `{` or `}` of a word inside is matched like any other (`{ echo {x} }`); escape or quote one that is alone (`{ echo \} }`). Lists inside are separated by `;` or newlines. As with `( L )`, a statement that starts with `{` where the default mode is P (a block) is Python, a dict or set display: write `$ { … }` there.

`${ L }` captures like `$(L)` but in the current context, as ksh93's and bash 5.3's `${ cmd; }` (2026-11-22). It is told apart from `${NAME}` by the whitespace after `{`. It ends at the `}` that matches it (§5.1), and the word around it goes on: `"${ pwd; }/x"`, `${ pwd}/x`, `${ ls }.splitlines()`. It takes no capture flags.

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
| `$(L)`, `${ L }` | value of the list `L`, converted by §8.1. Captured text is one argument. |
| `@(X)` | value of the Python expression `X`, converted by §8.1 |
| `*` `?` `[…]` `**` | glob |
| `~`, `~user` | home directory, at the start of a word and after an unquoted `=` (`NAME=~/x`, `--prefix=~/x`, as in xonsh). A `~name` that starts a word and names no user is an error (quote or escape the `~` to keep it); after an `=` it stays text, and so do bash's `~-`, `~+` and `~N` |
| `{a,b}`, `{1..5}`, `{a..e}` | brace expansion (§5.3); `{}` and `{x}` are literal |
| strings | §5.2 |

`$` followed by anything else (whitespace, end of word) is an error: write `\$` or quote it. `$((` is an error too, in a word and in `"…"`: arithmetic is Python's (`@(n + 1)`), and `$(L)` is already a subshell, so a group right inside it is written with a blank, `$( (…) )`.

`@` is special only in `@(`. Elsewhere it is literal: `user@host`, `@scope/pkg`, `HEAD@{1}`, `curl -d @file` need no quoting (`OPEN-5`).

`(` inside a word is an error, except in `$(`, `@(`, in a glob class (below), and in the first word of a statement, which it makes P (§2).

**Brackets match (2026-11-22).** In U text, every `(`, `)`, `[`, `]`, `{`, `}` that is not quoted, escaped, in a comment, in the default of `${NAME:-default}` or inside a glob class must be matched by one of its kind, properly nested (`[{]}` is an error), within its command: one still open at a `;`, `|`, `&&`, `||` or at the closer of the form around it is an error, and so is a closer that matches nothing (`echo }`, `echo a]`, `tr { [`: write `\}`, `'['`). A newline inside an open bracket continues the line, as a blank (`[ -f x` then `]` on the next line). Each form has its own brackets: `$(…)`, `@(…)` and `"…"` hide theirs from the word around them. Once matched, a bracket plays the role its context gives it: `(` opens a group (§4.4) or a form; `[` is a glob class, the command `[` and its last argument `]`, or opens `![`; `{` is a brace expansion (§5.3), a literal pair (`{}`, `{x}`, `HEAD@{1}`, `{{ .Title }}`), a group `{ L }` or `${ L }`. A command name follows the same rule and needs nothing else: `{}` is a command name like any word.

A **glob class** is a `[` and the `]` that ends it in the same piece of bare text, as bash and the wcmatch library read it (decision 138): `!` or `^` right after `[` negates it (`[^a]` is `[!a]`); a `]` right after `[`, `[!` or `[^` is a member (`[]a]`, `[!]a]`); `[:alpha:]` and the other POSIX classes (`alnum`, `alpha`, `ascii`, `blank`, `cntrl`, `digit`, `graph`, `lower`, `print`, `punct`, `space`, `upper`, `word`, `xdigit`) are members (`[[:alpha:]]`, `[[:alpha:][:digit:]_]`); a `/` is not a member, so `[a/b]` is no class. Its content is no bracket, so it may hold `(`, `)`, `{`, `}`, `[` (`*.[(]`, `*[[]*`). It holds no blank, quote, escape, `$`, `@(` or operator. A class whose first member is `]` is an error where a `]` could also end something (directly in `![…]`, and in `$[…]` when it comes, or inside an open `[`): write the command in a group, `![{ ls []a] }]`.

A word starting with `$[` (xonsh's uncaptured run) or `@$(` (xonsh's splitting capture) is an error whose hint gives the xoxo form (`cmd` or `$ cmd`; `@($(…).split())`); `@$(` may come back as sugar (§6.4). `@$(` inside a word (`user@$(hostname)`) stays a literal `@` followed by a substitution. A word starting with `![` or `!(` is an error except as the first word of a statement, which is then P (§2): their values are not arguments (§8.1).

A glob in command position is an error.

`#` at the start of a word begins a comment.

`$NAME` is never split. A variable holding a command with arguments (`EDITOR="code -w"`) is used as `@(shlex.split($EDITOR)) file`; a shorter form is `OPEN-M`.

### 5.2 Strings (`OPEN-E`)

| Form | Content |
|---|---|
| `'…'` | literal: no escapes, no substitution |
| `"…"` | `$NAME`, `${NAME}`, `$?`, `$(…)`, `${ … }`, `@(…)` are substituted. `\\`, `\"`, `\$`, `\@` and backslash-newline are escapes; any other backslash is kept literally, as in bash. Backquotes are literal. |
| `'''…'''`, `"""…"""` | as the one-quote form; may contain newlines and the quote character |

One-quote strings may also span lines. Single quotes stay literal as in bash because programs passed as arguments (`jq`, `awk`, `sed`, regexes) rely on it. Double quotes follow bash for the same reason: `"\bfoo"`, `"\d+"`, `"a\|b"` reach the program unchanged.

Inside `$(…)` and `@(…)` within double quotes, scanning starts afresh, so quotes nest: `"$(git log -1 --format="%h")"`.

For C escapes or Python string semantics (f-strings), use `@("…\n")` or `@(f"…")`.

### 5.3 Expansion

For each word, when its command is reached (§3.3), in this order:

1. brace expansion (on the source text);
2. tilde expansion;
3. `$NAME`, `$?`, `$(…)`, `@(…)` substitution. A list value produces one word per element, combined with the rest of the word like a brace expansion (`@(names).txt`);
4. globbing. Only glob characters written unquoted in the source are active; substituted values are matched literally. `*`, `?` and classes (§5.1) as in bash; `**` matches any number of directories, and descends into symbolic links to directories unless `config.globfollow = False` (bash does not since 4.3). Names starting with `.` are matched only by patterns starting with `.`, unless `config.dotglob` (bash's `dotglob`; `.` and `..` never). Matching is case-sensitive unless `config.nocaseglob` (bash's). A pattern with no match is an error, as with bash's `failglob`, except in a word with braces (below); `config.failglob = False` passes it unchanged, as bash does by default.

Results are never split or expanded again.

Brace expansion follows bash, as the `bracex` library implements it. An unquoted `{` and its matching unquoted `}` with at least one unquoted comma between them, at their own nesting level, give one word per alternative, left to right; alternatives may be empty and may nest: `f{,.bak}` gives `f f.bak`, `{a,b}{1,2}` gives `a1 a2 b1 b2`, `{a,b{c,d}}` gives `a bc bd`. Quotes, escapes, `$(…)`, `@(…)` and `${…}` hide the `{`, `,` and `}` inside them, and an alternative may hold them: `{a,"b c",$X}`. `{X..Y}` and `{X..Y..S}` are sequences of integers (`{5..1}`, `{1..10..2}`; a leading zero pads every number to the widest, `{01..10}`) or of single letters of the same case (`{a..e}`). An unmatched brace is an error (§5.1): `\{a,b` gives `{a,b`. Any other pair of braces is literal (`{}`, `{x}`, `HEAD@{1}`) and the braces inside it still expand: `{x{a,b}}` gives `{xa} {xb}`. Where `bracex` differs from bash, xoxo follows `bracex` (a step of 0 counts as 1). A word whose braces would give more than 1000 words is an error.

Each word that brace expansion gives then goes through steps 2–4 on its own: `~` starts a word again (`{~,/tmp}/x`), and only the words that hold a glob are globbed. In a word without braces each glob needs a match, an `@(list)` alternative included. In a word with a brace expansion a glob with no match is dropped (`*.{py,md}` with `a.py` and no `.md` file gives `a.py`), and the word is an error only when none of its globs matches (`*.{zz,yy}`: "no match for '*.zz', '*.yy'"; a quoted or glob-free alternative does not count). With `config.failglob = False`, a glob with no match is passed as typed, as in bash and xonsh (`*.{py,md}` gives `a.py *.md`, in the order of the alternatives). A brace expansion is an error in command position (as a glob) and as a redirection target (a target is one word); in the value of `NAME=value` before a command it is literal, as in bash.

### 5.4 Redirections

| Syntax | Meaning |
|---|---|
| `< word` | stdin from file |
| `<<< word` | stdin from the string, followed by a newline |
| `> word`, `>> word` | stdout to file (truncate, append) |
| `2> word`, `2>> word` | stderr to file |
| `&> word`, `&>> word` | stdout and stderr to file |
| `2>&1`, `1>&2`, `>&2` | merge one stream into the other; written without spaces |

Every redirection operator has a target, which must expand to exactly one string. There are no heredocs: use a triple-quoted string with `<<<`, or `<|`.

xonsh's named redirections are errors whose hint gives the bash spelling: a word that is exactly `o`, `e`, `a`, `out`, `err` or `all` directly followed by `>` or `>>` (`cmd e> f` → `cmd 2> f`), and the words made of two of these names around `>` or `>&` (`e>o`, `err>out`, `o>&e` → `2>&1`, `1>&2`). Bash reads `e> f` as the argument `e` with stdout into `f`; nobody writes that on purpose, and `echo e >f` or `echo 'e'>f` still say it.


## 6. Python side

P is Python (the version of the running interpreter) plus the operators of §3 and the forms below. It does not depend on the Coconut compiler.

### 6.1 Unix forms

| Form | Value |
|---|---|
| `$ L` | where allowed (§7): the value of `L` (§4.1) |
| `$(L)`, `${ L }`, `![L]`, `!(p)` | §4.1 |
| `$NAME` | environment variable, as the typed Python value held by the runtime (`$PATH` is a list). Assignable and deletable. |
| `$?` | the `Result` of the last command |

`$?` is a `Result` rather than an `int`, so that `if $?:` means success as `if $ cmd:` does. Comparing a `Result` with an `int` raises `TypeError`, so `$? == 0` fails loudly; write `$?.returncode == 0`.

The runtime also keeps the environment variable `$LAST_RETURN_CODE` (an `int`, as in xonsh) equal to `$?.returncode`.

A top-level statement whose root is P (an assignment, `if`, `def`, `print($?)`, an expression) that ends without an exception sets `$?` to `<returncode=0>` once it has ended, so `false` then `print($?)` prints the failure and only then resets it. A statement of commands (a list, `$ L`, `![L]`) leaves `$?` as it set it, and an exception keeps today's rule. In scripts it is the same: a script whose last statement is P exits 0. Interim, to decide (decision 144): this also holds when the statement ran commands that did not raise: `r = ![false]`, `if $ false: pass` and a `try` that caught a failed `$(…)` give 0 (bash's rule would give 1 for the first). `x = $(false)` raises (§9.2), so it keeps the failure.

In P, `@` and `@=` after an operand are Python's matrix multiplication.

### 6.2 The function side of `|>` and `<|`

`x |> f` and `f <| x` apply the function side `f` to the value `x`. It is one of:

| Function side | Result |
|---|---|
| contains a free occurrence of the name `it` | evaluated with `it` bound to the value |
| starts with `.` | shorthand for `it.…`: `.splitlines()`, `.name` |
| any other expression | must evaluate to a callable, called with the value |

An occurrence of `it` is free when it is not bound inside the function side by a lambda, an arrow lambda, a comprehension or a nested value pipe. So `x |> (it => it * 2)` calls the lambda with `x`.

```
ls -la |> .splitlines() |> len
curl -s $API/items |> json.loads |> it["items"][:3]
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name' |> .splitlines()
![-e make -j8] |> .err.splitlines() |> len
```

`it` is bound by the nearest enclosing value pipe. Elsewhere it is an ordinary name. (`_`, as in Coconut's implicit lambdas, was considered; it conflicts with the throwaway variable, `case _:`, gettext and the REPL's last value.)

A P stage stops before a comparison, `not`, `and`, `or`, `if … else` and lambda (`OPEN-H`): `ls |> len > 3` is `(ls |> len) > 3`. A stage that needs one of these is parenthesized: `x |> (it if it else [])`.

All value pipes are at one level, left associative (`OPEN-G`): `jq . <| data |> json.loads` is `(jq . <| data) |> json.loads`. As in Coconut, `f <| g <| x` is `(f <| g) <| x`; write `x |> g |> f`.

### 6.3 Arrow lambdas

`x => expr` and `(x, y) => expr` are `lambda x: expr` and `lambda x, y: expr`, with the precedence of `lambda`.

### 6.4 Not included

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]` (they collide with `$(` and `$[`). Left for later, compatible with this design: starred and none-aware pipes, composition `..`, none-aware operators, implicit lambdas `(=> _ + 1)`. Not planned: implicit application `f x`, operator functions, pattern matching, `data`, `where`, tail call optimization.

From xonsh: `![…]` and `!(…)` are xoxo forms, with fixed capture rules instead of xonsh's (§4.3); `@$(…)` may come back later as sugar and is reserved meanwhile; `$[…]` is an error (§5.1). `docs/differences_from_xonsh.g.md` lists every difference from xonsh visible to a user. `! (…)` with a space is a negated group. Not planned: `${expr}` (`${ L }` with a space is a capture, §4.4), macros, `?`/`??` help suffixes, backquote globs, `p"…"` path strings, `and`/`or` between commands, decorator aliases (§2), the `e>o` family of redirections (errors, §5.4), extended globs (`*.@(py|md)`: `@(` is always Python; use braces or one glob per pattern; decision 139: a syntax that a run-time option turned on would break rule 1, so there is no `extglob` option; interim: none).

### 6.5 The session object `@.`

`@.` followed by a name, where a Python operand starts (after `=`, `(`, `,`, an operator, `return`, `|>`, inside `@(…)`, in an f-string field, after `@ `), is xoxo's session object, in the spelling that xonsh uses. It has three attributes:

- `env`: the environment as a mapping: `[]`, `get`, `in`, `del`, iteration. `swap(**values)` is a context manager that sets the values and, on exit (also after an exception), restores the previous ones or removes the names that were unset. `help(name)` prints what the runtime documents about the variable.
- `imp`: inline import: `@.imp.json.dumps(x)`, `@.imp.os.path.join(a, b)`. The attribute is the module that `importlib.import_module` gives; a missing attribute of a module is its submodule, imported on the spot (`@.imp.xml.etree.ElementTree`). `@.imp.m` stands for the module: attributes read and set go to it; `importlib.reload` takes `sys.modules['m']`. `@.imp.m` stands for the module: attributes read and set go to it; `importlib.reload` takes `sys.modules['m']`.
- `lastcmd`: the `Result` of the last command, the object that `$?` is.

Any other attribute is an `AttributeError` that names the three; for xonsh's own (`ctx`, `shell`, `execer`, `history`, `aliases`, `builtins`, `commands_cache`, `subproc_captured_*`, …) it also says that xoxo does not expose xonsh's session.

After an operand `@` is the matrix product (`a @.5` is `a @ 0.5`, as in Python). A statement that starts with `@.` is P (§2). In a U word `@` is a plain character, except in `@(`: `echo @.env` prints `@.env`; in `"…"` nothing changes.


## 7. Where things end

All rules apply to unquoted text outside brackets opened in the region.

**A command** ends before the first of:

- `|`, `|&` (the pipeline continues with another command)
- `|>`, `|$ `, `<|`
- `&&`, `||`
- `;`, a standalone `&`, end of line
- the `)` closing the enclosing `$(`, `!(`, `@(` or group, the `]` closing the enclosing `![`, or the word `}` closing the enclosing `{ … }` or `${ … }` (§4.4)
- in the header of a compound statement: a `:` followed by whitespace or end of line

Nothing else ends it. `,`, `==`, `and`, `in`, `is`, `>`, `]`, `}` are command text:

```
if $ whoami == "root":      # WRONG: runs `whoami == root`
if $(whoami) == "root":
if $ whoami |> it == "root":
```

So that a Python word is never an argument by mistake, a word that Python could read as the rest of the line (`and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`) cannot start an unquoted word of a `$ ` command that follows Python code on its line: after a header colon, in a header, as an operand. `if $ echo and True:` and `if a: $ rm x else: y()` are errors; quote the word (`"and"`) or write the command as `![…]`. The word's unquoted start is what counts: `and$(f)` is refused, `android` and `-and` pass. Other keywords stay words (`if a: $ type ls`), and after `;` the rule does not apply.

Inside `![…]`, `[` and `]` match (§5.1), so a `]` ends the form only when every `[` opened inside it is closed: `![[ -f x ]]`, `![ls *.[ch]]`.

**P text** follows Python's grammar. Scanning left to right, it continues until `|$ `, `&&` or `||`, after which the text is U, or until `;`, a `&` not followed by an operand, end of line, or a closing bracket of the enclosing code. Inside it `|`, `&`, `<`, `>` are Python operators.

**Open forms.** `$ L` contains a whole `list` and `@ X` the rest of the P text: they extend to `;`, a standalone `&`, end of line, the `)` of the enclosing delimited form, or the `:` of a compound statement header. They are allowed only:

- at the start of a statement;
- at the start of an operand of `&&` or `||` (`@ ` only, `OPEN-J`);
- in P: after `return`; in a compound statement header (`if`, `elif`, `while`, `for … in`, `with`); as the operand of `not`, `and`, `or` or a comparison.

They are not allowed in the value of an assignment (`=`, augmented, annotated, `:=`), inside brackets opened in P (call arguments, displays, subscripts, parentheses), or as a word of a command. Use `![…]`, `$(…)`, `@(…)` there: with parentheses, the sigil is written outside, so `($ L)` and `(@ X)` are errors.

```
if $ test -d .git && git diff --quiet: print("clean")
while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)
return $ make
x = ![make]                 # not: x = $ make, nor x = ($ make)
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
| `None`, a `Result`, a `Job`, anything else | error |

### 8.2 Captured output to Python value

Decoded with the runtime's encoding; all trailing newlines removed.

### 8.3 Python value to stdin (`|$`, `<|`)

| Value | Bytes written |
|---|---|
| `str` | encoded, followed by a newline unless empty or already ending with one |
| `bytes` | unchanged |
| other iterable of `str`/`bytes` | each element followed by a newline |
| anything else | error |

When the left side of `|$` is a pipeline, the value is its captured stdout. The newline rule makes `ls |> it.upper() |$ wc -l` count every line, as `<<<` does in bash.


## 9. Evaluation details

### 9.1 Truth

- A `Result` is true when the exit status is 0 (status of the last command of the pipeline; `pipefail` is a runtime option).
- `&&` and `||` are Python's `and` and `or`: a P operand counts by its Python truth value, so `None` is false (`OPEN-I`). Their value is the value of the last operand evaluated.
- A Python exception is not a failure: it propagates and aborts the statement.

### 9.2 Failure of a command (`OPEN-8`)

Not decided. The questions are:

- whether `$(L)` and `p |> f` raise a `CommandError` carrying the `Result` when the command fails, rather than returning the text of a failed command;
- whether a failing statement raises, at the prompt and in scripts, and in a `&&`/`||` list which failure counts. Bash's `set -e` ignores a failure that is not the last operand of the list, so `test -f x && source x` does not abort. xonsh (`$XONSH_SUBPROC_RAISE_ERROR`, on by default, also at the prompt) checks the last command executed, so the same line raises.

`![…]`, `$ L` used as a value and `Job.wait()` never raise: their value is the `Result`. At the prompt, the status of a statement is recorded as `$?` for the prompt to show.

### 9.3 Display

In the interactive shell, an expression statement displays its value when the root of the expression is a P node and the value is not `None`, as the Python REPL does. A U statement (a `list`, whatever it contains) displays nothing.

```
ls |> .splitlines() |> len        # root is a value pipe ending in P: prints 30
@ True and $ true                 # root is `and`: prints <returncode=0>
true && @ True                    # root is &&: prints nothing
```

A `Result` displays compactly: `<returncode=0>`, `<returncode=1 err='…'>`.


## 10. Lines, comments, continuation

- Source text is UTF-8. A file or standard input that is not gets one error line naming the line and the byte, and status 2.
- `#` starts a comment in both modes (at the start of a word in U).
- U text continues on the next line after a trailing `|`, `|&`, `|>`, `|$`, `<|`, `&&`, `||` or backslash, and inside an unclosed quote, `$(`, `${ `, `![`, `!(`, `@(`, group (`( … )`, `{ … }`) or bracket of a word (`[`, `{`, §5.1). A comment may end a line that goes on (`ls | # c`).
- P follows Python's rules, plus continuation after the same trailing operators (except `|`).
- Blocks use Python's indentation rules; continuation lines are exempt. After a line of nested headers, an indented block belongs to the innermost one and is indented past its column (§2).


## 11. Completion

Because of rule 1, the completer knows its position from the text before the cursor, without guessing and without running anything:

| Position | Candidates |
|---|---|
| U, command position (statement start, after `$ `, `$(`, `${ `, `![`, `!(`, `(`, `{ `, `\|`, `\|&`, `\|$ `, `&&`, `\|\|`, after a flag word) | commands, aliases |
| right after `$(-`, `![-`, `!(-` | capture flags |
| U, argument position | external completers (carapace, fish, bash), paths |
| after `$` | environment variables |
| P (after `@ `, `@(`, `\|>`, `<\|`, in a block) | Python names and attributes |
| after `\|> .` when the left side is U, after `$(…).` | `str` attributes |
| after `![…].` | `Result` attributes |
| after `!(…).` | `Job` attributes |


## 12. Python equivalents

Each construct is defined by the Python below. `run`, `capture`, `subshell`, `destination`, `last_result` and `CAPTURE` are runtime helpers (§13); names are provisional. `P` stands for the list of `Command(words, redirects, env)` of a pipeline, its words expanded when reached.

| xoxo | Python |
|---|---|
| `p` | `run(P).wait()` |
| `p &`, `!(p)` | `run(P)` |
| `![-e p]` | `run(P, stderr=CAPTURE).wait()` |
| `! p` | `run(P).wait().inverted()` |
| `a && b`, `a \|\| b` | `A and B`, `A or B` |
| `x \|> f` | `f(X)` |
| `x \|> g(it)` | `(lambda it: g(it))(X)` |
| `x \|> .m()` | `X.m()` |
| `p \|> f` | `f(run(P, stdout=CAPTURE).wait().text())` |
| `x \|$ p`, `p <\| x` | `run(P, stdin=X).wait()` |
| `f <\| x` | `f(X)` |
| `$ L`, `![L]` | `L` |
| `$(L)` | `capture(lambda: L)` |
| `${ L }` | `capture(lambda: L)`, without the subshell |
| `( L )` | `with subshell(): L` |
| `{ L }` | `L` |
| `( L ) > f` | `with subshell(), destination(open(f, "w")): L` |
| `$?` | `last_result()` |
| `$NAME` | `env["NAME"]` |

with

```python
def capture(thunk):
    with subshell(), destination(Buffer()) as buf:
        thunk()                     # L ends in U: its value is a Result
    return buf.text()
```

`destination` sets the current destination (§3.3) in a `ContextVar`. `sys.stdout` is replaced once by a proxy that writes to the current destination, which keeps `print` correct across threads and asyncio tasks.


## 13. Runtime interface

The compiler turns each pipeline into one runtime call. Names below are provisional.

- `run(commands, stdin=…, stdout=…, stderr=…) -> Job` where `commands` is a list of `Command(words, redirects, env)` joined by `|` or `|&`, and each stream is "inherit", "capture", a destination or a value to write. The job starts at once and runs asynchronously.
- `Job`: a running pipeline, the value of `!(p)`. `.wait()` blocks and returns the `Result` (again on later calls); a job is also awaitable (`await job`), for asynchronous Python code. A `Job` will also give access to its captured streams while it runs (streaming, post-MVP). The language waits implicitly, so code that runs commands is ordinary synchronous Python.
- `Result`: `.returncode` (last command, or `pipefail`), `.pipestatus` (every command), `.out`, `.err` (an error when not captured, §4.3), true when `returncode == 0`, `.inverted()`. The names are those of xonsh's `CommandPipeline` and Python's `CompletedProcess`.
- `CommandError(result)`.
- `subshell()`, `destination(d)`: context managers (§12).

Everything else (`&&`, `||`, `|>`, `<|`, `it`) compiles to ordinary Python.

The implementation maps `run` onto the xonsh runtime, which takes a whole pipeline at once. §3.3 leaves the order of starts unspecified, so a runtime that starts commands one by one, connecting each to the previous one, would also conform.

Builtins (`cd`, `exit`, …), job control, history, the prompt and the error-raising options belong to the runtime and have no syntax. Aliases have none either, but the text of a string alias is xoxo (§13.1).

`docs/builtin_unix_commands.md` acts as a spec for builtin xoxo commands.

### 13.1 Aliases (decisions 135–137, 2026-11-22)

`aliases` is xonsh's mapping from a command name to an alias (§1 rule 1: what a command runs depends on it, never how the text is scanned). A command whose first word, after expansion, names an alias runs the alias. `command NAME` bypasses aliases (decision 114).

A **string alias** (`aliases["ll"] = "ls -la"`, or `alias ll='ls -la'`) is xoxo U text, whoever sets it (also a xonsh file): what `![…]` may hold (§4.1), lists separated by `;` or newlines, each ending in U. A Python statement, `&`, `@@`/`$$`, an empty text or a list ending in P is an error. The text is compiled when it is set: a syntax error is raised by the assignment, its location named `<alias NAME>`. Python inside it (`@(x)`) is evaluated when the alias runs, in the session's namespace (where top-level code runs), not at the call site. By its shape, an alias is:

- a **command** (one simple command): the command that names it is replaced by the alias's command, followed by its own words; the alias's redirections and `NAME=value` come before the command's. It may stand wherever a command may: `ll src | less`, `ll &`, `$(ll)`.
- a **pipeline** (two or more commands joined by `|`, `|&`): its commands replace the one command in its pipeline (`psg ssh | wc -l` with `alias psg='ps aux | grep'` is `ps aux | grep ssh | wc -l`); the command's words and redirections go to the alias's last command, its `NAME=value` to every command of the alias.
- a **list** (anything else: `&&`, `||`, `;`, a newline, a group, `!`, a value pipe): it runs as a group `{ L }` (§4.4) in the current context, with the command's words after its last command, the command's redirections and stdin on the group, and its `NAME=value` set for the duration of the group. A list alias is a whole pipeline, like a group: as a stage of a pipeline, in `!(…)` or with `&` it is an error (interim, decision 135; bash reads its text into the pipeline). A list whose last command is a group takes no words.

The words of a command are always appended (bash's rule); there is no `$args`. After a replacement, the first word of each new command is looked up again, except the names already expanded on the way (`alias ls='ls --color'` runs the program `ls`); while an alias's body runs, its own name is no alias for the commands inside it. A **list alias** (`aliases["ll"] = ["ls", "-la"]`) is a command alias whose words are literal: they are not expanded again (rule 4; xonsh expands `$NAME` and `~` in them).

`alias NAME=TEXT…` defines string aliases, `alias` and `alias -p` print every alias that is not a builtin as `alias NAME='TEXT'` lines, `alias NAME…` prints those, `unalias NAME…` removes them (decision 136). A bad text prints its error and gives status 1; the other arguments are still done.

A **function alias** (`aliases["f"] = f`, `@aliases.register("f")`) follows xonsh's protocol: `f` takes any of `args`, `stdin`, `stdout`, `stderr`, `spec`, `stack`, … and returns `None`, a status, a string for stdout, or `(out, err[, status])`. When the command is the whole pipeline (`f a`, `f > log`, `$(f)`, `![-o f]`, `x |$ f`), `f` is called in the current context like a group: its `print`, its commands and the programs they start have the destination and the terminal, `stdout` and `stderr` are `sys.stdout` and `sys.stderr`, `stdin` is `sys.stdin` when the command's stdin is redirected (else `None`), `spec` and `stack` are `None`, and an exception propagates as from a call (§9.1). As a stage of a pipeline, in `!(…)` or with `&`, it runs in xonsh's thread with the stage's streams as `stdin`/`stdout`/`stderr`; the commands it runs inherit the shell's streams, not the stage's; an exception is reported and gives status 1 (interim, decision 137).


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
n = $(git rev-list --count HEAD) |> int
git commit -m @(f"wip {n}")
rm @($(fd -e pyc).splitlines())
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name'
root = $(cd @(d) && git rev-parse --show-toplevel)

for f in Path("src").rglob("*.py"): $ wc -l @(f)
if $ git diff --quiet: print("clean")
while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)

with open(p) as fh: for line in fh: print(line.rstrip())
for f in Path("src").rglob("*.py"): if f.stat().st_size > 100_000: $ wc -l @(f)
if $ test -d .git: for f in $(git ls-files) |> .splitlines(): $ wc -l @(f)

r = ![-oe make -j8]
if not r: print(r.err)
![-e make -j8].err.splitlines() |> len
j = !(make -j8)
```


## 15. Open decisions

| Tag | Question | Draft choice |
|---|---|---|
| `OPEN-A` | Do `$ `, `$(`, `![` cover one pipeline or the whole `&&`/`\|\|` list? | the whole list, so that `$(cd d && cmd)` captures `cmd` |
| `OPEN-B` | Precedence of `&&`/`\|\|`: bash's (equal, left associative, looser than every Python operator) or Python's `and`/`or` levels? | bash's |
| `OPEN-H` | Where do value pipes sit among Python operators, i.e. how far does a P stage extend? | Coconut's level: looser than `\|`, tighter than comparisons |
| `OPEN-I` | A P operand of `&&`/`\|\|` that is `None` | false, as with `and`/`or` |
| `OPEN-J` | After `&&`/`\|\|`, is `@ X` a Python operand (`make && @ notify()`), or a command given as a value, like `@(build) clean` (`true && @ True` runs `True`)? In the second reading `&&`/`\|\|` join only commands, `OPEN-I` disappears, and a Python action after a command is written `if $ make: notify()`. | to think about |
| `OPEN-G` | All value pipes at one level, left associative; `\|$` needs a space after | as stated |
| `OPEN-E` | String rules of §5.2 (bash rules in double quotes, no `r'…'`) | as stated |
| `OPEN-F` | `@@` / `$$` limited to the top level | yes |
| `OPEN-M` | A short form for an env var holding a command with arguments (`$EDITOR`) | to find |
| `OPEN-1` | `WORD = …` at statement start is a P assignment without `@ ` | yes |
| `OPEN-5` | No `@name` shorthand for `@(name)` | no shorthand |
| `OPEN-8` | When does a failing command raise (§9.2)? | none yet |

Settled so far: eager evaluation, no deferred command objects; open forms switch the mode and never capture, `$(…)` captures, `![L]` is `$ L` delimited, sigils are written outside brackets; where open forms are allowed (§7); `$(…)` and `( … )` are subshells without fork; the current destination is dynamically scoped; every Python keyword means P at statement start; a clause on the line after a line of nested headers lines up with its header, and a clause on the same line binds to the innermost header that can take it (§2); `$?` is the last status; the display rule of §9.3; expression statements without effect are an error in P; the capture forms `$(…)`, `![…]`, `!(…)` with flags (was `OPEN-K`); `${NAME:-default}`; P extensions specified here rather than taken from the Coconut package; glob without match is an error in the first version; `it` is the pipe placeholder.

A pass on the spelling of `|$` is planned once its semantics are agreed.

Candidates left out: a `glob()` helper or word-list form for P, a `lines` helper, `$'…'`, process substitution `<(…)`, streaming P stages, path literals, groups as stages of a pipeline, captures in the middle of a pipeline.

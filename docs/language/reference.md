# The language: reference

The exact rules of the language, for when [the tour](tour.md) is not enough: how a statement is read, what each operator means, what a command's words become (that part is in [Words](words.md)). The words used here are defined in the [glossary](../technical/glossary.md). The behaviour of each rule is pinned by the case files of `../../tests/cases` and by the tests; the reasons of the choices are in `../project/decisions.md`.

## Model

A xoxo program is a Python program with two additions:

- **Unix stages (U).** A command written in shell syntax (`cmd arg <input`) is an operand of an expression. Evaluating it runs the command; its value is a `Result`.
- **Operators that chain stages.** Some come from the shell (`|`, `|&`, `&&`, `||`), some are functional (`|>`, `<|`, `|$`). The Python side (P) also gets arrow lambdas and one-line nested blocks.

Evaluation is eager and goes left to right, as in Python: a command runs when evaluation reaches it. The language waits for it immediately, unless the list ends with `&`.

Text is U:

- at the start of a top-level statement;
- after `$ `, and inside `!(…)`;
- at the start of a statement in the body of `( … )`, `{ … }`, `$(…)`, `${ … }`, `<(…)`, `![…]` and `$[…]` (Statements in a body);
- after `|`, `|&`, `|$ `, `&&`, `||`.

Text is P everywhere else, in particular after `@ `, inside `@(…)`, and after `|>`, `<|`.

### Design rules

- **Lexical modes.** Whether a character belongs to U or P is found by scanning the text left to right, tracking quotes and brackets. It never depends on runtime state (defined names, existing commands, aliases).
- **Sigils.** `$` introduces Unix and `@` introduces Python. `!` (in `![` and `!(`) asks for a process object: a `Result` or a `Job`. In P, `@` after an operand stays Python's matrix multiplication.
- **Open and delimited forms.** An open form (`$ `, `@ `, with a space) switches the mode and extends to the right as far as it can, so a line is typed left to right without closing anything. It is allowed only where an expression starts and nothing can follow it. A delimited form (`$(…)`, `![…]`, `$[…]`, `!(…)`, `@(…)`) is used inside something else; its sigil is always written outside the brackets. Open forms never capture; `$(…)` captures stdout, and flags right after the opening bracket of `$(`, `![`, `!(` change what is captured.
- **No re-interpretation of values.** A value inserted into a command is never split on whitespace nor globbed. One value is one argument; a list is several.
- **Unix parts read like a Unix shell, Python parts read like Python.** `|`, `&`, `<`, `>` keep their shell meaning in U and their Python meaning in P. Where bash and Xonsh differ, neither has priority: the better design is chosen case by case.
- **Visible wiring.** Where the stdin, stdout and stderr of a pipeline go, relative to the current destination, is decided by the operators around it and known from the text. The current destination itself is dynamically scoped, as in bash and with `contextlib.redirect_stdout`.
- **Python semantics.** Every construct is defined by the Python that runs it: `../../src/xoxo/runtime/semantics.py`.

## Statements and the default mode

A program is a sequence of statements separated by newlines or `;`.

### How a statement starts

The rows are tried in this order:

- `$ `: a U statement.
- `@ `: a P statement.
- `@name` (a decorator line, nothing after it) and `@.name` (the session object): P.
- `export` or `local -x`, then a blank: [the statement](#export-and-local--x), P in its `export X = v` form, else U. `export = 1` and `export(x)` are an assignment and a call.
- `WORD = …`, `WORD += …` and the other assignments: a P assignment. `match = …` and `type = …` are assignments.
- A Python keyword (list below): P.
- A first word containing an unquoted `(` other than in `$(` or `@(`, or starting with `![` or `$[`: P.
- Anything else: the **default mode** of the context.

**Calls at statement start.** The first word is lexed with U rules; when it contains a `(` that does not open `$(` or `@(`, the statement is P: `print(x)`, `os.chdir(d)`, `$PATH.append(p)`, `json.loads(s)["k"]`, `!(make)`. The same holds for a first word starting with `![` (`![make |-e].err`) or `$[`. Elsewhere in a U word these are errors, so the rule gives a meaning to text that had none. A statement starting with `(` is a subshell, and one starting with `@(` is a command.

**Assignments.** A statement whose first whitespace-delimited word is followed by a standalone assignment operator (`=`, `+=`, `-=`, …) is a P assignment: `x = 5`, `$EDITOR = "vim"`, `d["k"] += 1`. Targets containing spaces (`a, b = …`, `x: int = …`) need `@ `.

**Keywords.** The list is fixed by xoxo, not taken from the running interpreter, so that the meaning of a script does not change with the Python version: `False` `None` `True` `assert` `async` `await` `break` `case` `class` `continue` `def` `del` `elif` `else` `except` `finally` `for` `from` `global` `if` `import` `lambda` `match` `nonlocal` `not` `pass` `raise` `return` `try` `type` `while` `with` `yield`. `and`, `as`, `in`, `is` and `or` cannot start a Python statement: at the start of a statement they are command names. A command with one of these names is run with `$ `. Outside the start of a statement, Python keywords mean nothing in U. Two more words are soft keywords, names except where they start [a statement of their own](#export-and-local--x): `export` and `local`.

```xoxo
ls -la                    # U: the default at top level
x = 5                     # P: an assignment
$EDITOR = "vim"           # P: an assignment
print(x)                  # P: a `(` in the first word
import os                 # P: a keyword
echo user@host HEAD@{1}   # U: `@` is special only in `@(`
```

### The default mode

The default mode is **U at top level** and **P inside a block** (including function bodies). `$ ` and `@ ` are valid everywhere, so marked code can be moved in and out of blocks unchanged.

After `;`, the default mode of the next statement is the mode the previous statement started in, whatever made it so (sigil, keyword, assignment, call, default). The other rows still apply. So `@ x = 3; print(x)` and `import os; os.getcwd()` are P throughout, `ls; cd src` is U throughout, and in a block `$ make; echo done` runs two commands. At the start of a line, the default mode is the context's again. [In a body](#statements-in-a-body), less carries over `;`.

```xoxo
ls -la                     # top level: U by default
@ x = compute()            # P, marked
import json                # P, keyword
for h in hosts:            # P, block keyword
    n = len(h)             #   P by default
    $ ssh @(h) uptime      #   U, marked
```

A U statement is a list (see Expressions). `$ L` as a statement is the same as `L` in U mode.

**Switching the top-level default.** `@@` alone on the first statement line of a file, or of an input at the prompt, makes P the default for its top-level statements; blocks are always P by default. A Python-heavy script starts with `@@`. The prompt can show the default ([mode marks](../interactive.md#mode-marks)).

### Statements in a body

The body of `( … )`, `{ … }`, `$(…)`, `${ … }`, `<(…)`, `![…]` and `$[…]` is a sequence of statements separated by `;` or newlines. What Python code binds in a body, the body's value and its checks: [Subshells](#subshells).

Each one starts as a statement at the start of a line does ([How a statement starts](#how-a-statement-starts)). Its default mode:

- **First in the body, or at the start of a line at the base** (below): U, whatever the mode around the form.
- **After the colon of a header, and in the lines of its block**: P, as at the top level, `;` included.
- **After `;` or `&` elsewhere**: the mode of the last `$ ` or `@ ` that started a statement on the line, else U. Python recognized without `@ ` (an assignment, a keyword, a call, etc.) ends at its `;`.

```xoxo
( x = 2; locale )                                 # `locale` is a command
( echo a; @ x = "bc"; y, z = x; print(z) )        # Python from `@ ` on
( @ x = 1; $ echo a; echo b )                     # `echo b` is a command
( for f in g"*.py": $ wc -l @(f); echo done )     # `$ ` carries: `echo done` runs in the loop
$($ import shot.png)                              # a command named like a keyword needs `$ `
```

In `( for f in g"*.py": print(f); echo done )`, `echo done` is Python: an error.

Lines are placed by the **base** of the body: the column of its first statement that is on a line of its own, or, when the line of the opener opens a block, of its first statement on that line.

- A line at the base is a new statement.
- A deeper line is in the block of a header above it, P by default.
- A line left of the base is an error, except the closer's.

```xoxo
{
    for f in g"*.py":
        print(f)
    echo done              # at the base: a command
} > log
```

A Python statement takes the rest of its line, so capture flags that follow one go on a line of their own.

`!(p)` holds one pipeline, and a string alias holds U lists.

### Decorators

A decorator line starts with `@` immediately followed by a name, and ends after the decorator expression, as in Python. The expression may itself start with `@.`: `@@.imp.functools.cache` is the decorator `@.imp.functools.cache` (`@@` alone on the first line of a file is still the default switch). `@name` followed by more text on the same line is an error: it is how Xonsh writes its decorator aliases (`@thread cmd`, `@json curl …`), which xoxo does not have. Their output formats are [methods](#converters) (`![curl … |-o].json()`); nothing replaces `@thread` and `@unthread`, since capture behaviour is fixed. In U mode, a statement starting with `@(` is a command; decorators of the form `@(expr)` are only available where the default mode is P.

```xoxo
@functools.cache
def f(x): ...
@@.imp.functools.cache    # the decorator `@.imp.functools.cache`
def g(x): ...
@thread ls                # error: Xonsh's decorator alias
```

### Statements without effect

In P, an expression statement must have an effect: a call, `await`, `yield`, a U form, a value pipe, a string (docstring) or `...`. Anything else is a compile error. This catches shell text that is also valid Python, such as `make`, `ls -la` (`ls - la`) or `wc -l @(f)` (`wc - (l @ f)`) in a block. At the prompt, expression statements are displayed, in a block too (see Display), and the rule does not apply, except in a `def` or `class` body; a command typed that way fails with a `NameError`.

```xoxo
for f in files:
    wc -l @(f)            # error: prefix with `$ `
    $ wc -l @(f)          # a command
    print(f)              # a call
```

### One-line blocks

The colon of a compound statement header may be followed on the same line by simple statements separated by `;` (Python), or by another compound statement (as in Coconut), whose colon may again be followed the same way:

```xoxo
with open(p) as fh: for line in fh: print(line.rstrip())
```
```xoxo
def tidy(d): for f in Path(d).iterdir(): if f.name.endswith("~"): f.unlink()
```
```xoxo
for f in files: if f.suffix == ".py": $ wc -l @(f)
```

Any compound header may stand there (`if`, `while`, `for`, `with`, `try`, `def`, `class`, `match` and the `async` forms), and a clause line may hold one after its own colon (`else: for f in fs: g(f)`). The statements after the last colon, separated by `;`, are all in the innermost block: `if a: if b: x(); y()` runs `y()` only when `b` holds.

A compound statement after `;` is a statement of the block that holds the statement before the `;`: it means what it means moved to a line of its own at that block's indentation. Its column, for a clause on a later line and for the indentation of its block, is its keyword's, as for a header written after `@ `. The statements after its last colon are in its innermost block.

```xoxo
x(); if a: y()            # x(), then if a: y()
x(); if a: y()
     else: z()            # lines up with `if`
if a: x(); for b in c: d()   # the loop is in the block of `if a`, after x()
x(); for f in fs:
         print(f)         # the block is past the column of `for`
```

Right after a colon or a `;`, a clause (`elif`, `else`, `except`, `finally`), `case` and a decorator are errors (`if a: else: y()`). Nothing follows the colon of `match` on its line: its `case` lines come in its indented block.

A line of nested headers means what it means with each header that follows a colon moved to a line of its own, at the column where it starts. Python's indentation rules then apply to the lines that follow: a clause lines up with its header, a statement at a header's column is in the block that holds that header, and the block of a line that ends with a colon is indented past the column of its innermost header, by any width, as in Python:

```xoxo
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

```xoxo
@ if a: x()
  else: y()                # lines up with `if`

@ if a: x()
else: y()                  # error: `if` starts at column 2
```

**A clause on the same line** follows a simple statement of a line that has a header colon before it, and belongs to the innermost header of that line that can take it; headers that cannot are skipped, as in Coconut:

```xoxo
if a: if b: x() else: y()             # else of `if b`
if a: for f in fs: g(f) else: y()     # else of the loop
if a: with lock: n += 1 else: n -= 1  # else of `if a`
try: x() except OSError: y()
```

There `else` is a clause only when a colon follows it, so a conditional expression keeps its meaning (`if a: v = 1 if c else 2 else: v = 0`). A command takes the rest of its line, so no clause follows a U statement: write the command in `![…]` (`if a: ![make] else: print("no")`) or the clause on the next line. A word `else`, `elif`, `except` or `finally` (with or without a colon) in such a command is an error, so that a clause is never an argument by mistake.

## Expressions

### Grammar

```ebnf
list      := expr ( ('&&' | '||') expr )*      # each expr starts with a U stage
expr      := a Python expression, with one more level: chain
chain     := stage ( vpipe stage )*            # left associative
vpipe     := '|>' | '<|'                       # the next stage is P
           | '|$ '                             # the next stage is U
stage     := pipeline                          # U
           | p_stage                           # P
           | '@ ' p_stage                      # P, as an operand of && / ||
pipeline  := [ '!' ] element ( ('|' | '|&') element )*
element   := command | compound
compound  := '(' body ')' redirect*
           | '{' body '}' redirect*
body      := statement ( ( ';' | NEWLINE ) statement )*   # Statements in a body
form      := '$(' body ')' | '${ ' body '}' | '<(' body ')' | '![' body ']' | '$[' body ']'    # flags aside
command   := env_assign* word ( word | redirect )*
env_assign:= NAME '=' word
p_stage   := a Python expression made of `|` (bitwise or) and tighter operators
           | arrow lambda                     # Arrow lambdas
```

A `list` starts in U. It appears as a U statement, after `$ `, and inside `$(…)`, `![…]`, `$[…]`, `!(…)`, `${ … }`, subshells and groups. `&&` and `||` exist only in a list: in P text they are a syntax error: use `and`/`or`. So `if found && size > limit:` is rejected instead of running the command `size` with its output redirected to a file named `limit`.

The mode of the first stage of a chain comes from the context. The mode of every other stage comes from the operator before it.

Precedence, tightest first:

1. inside a command: words and redirections;
2. inside a P stage: Python's arithmetic and bitwise operators;
3. `|` `|&` `|>` `|$` `<|`: one level, left associative;
4. Python's comparisons, `not`, `and`, `or`, conditional expression, lambda, arrow lambda (but see [a stage](#arrow-lambdas));
5. `&&` `||`: equal precedence, left associative, as in bash;
6. `&`, `;`.

### Operators

`|` and `|&` are **stream pipes**: their commands run concurrently, connected by pipes. `|>`, `<|` and `|$` are **value pipes**: the stage on the left finishes, its value is computed and passed to the right.

- `a | b` (U, U)
  - one job; stdout of `a` goes to stdin of `b`
- `a |& b` (U, U)
  - the same, with stderr too
- `x |> f` (any, P)
  - apply `f` to the value of `x`. If `x` is a pipeline, its value here is its stdout, captured as text
- `x |$ p` (any, U)
  - run pipeline `p` with the value of `x` on its stdin
- `f <| x` (P, P)
  - apply `f` to `x`
- `p <| x` (U, P)
  - run pipeline `p` with the value of `x` on its stdin
- `a && b` (U list)
  - evaluate `a`; if it is true evaluate `b` (Python's `and`)
- `a || b` (U list)
  - Python's `or`
- `! p` (U)
  - the `Result` of `p`, a pipeline of commands, subshells and groups, with its status inverted, as in bash: `! ( grep -q x f )`
- `NAME=v cmd`
  - `cmd` with `NAME` added to its environment
- `NAME=v` (U)
  - assign the string `v` to `NAME` ([`NAME=word` alone](#nameword-alone))
- `( L )` (U)
  - run `L` in a subshell
- `{ L }` (U)
  - run `L` in the current context
- `[[ E ]]` (U)
  - bash's conditional expression `E`, run by bash ([Conditional expressions](#conditional-expressions))

A P operand of `&&` or `||` is written `@ expr`: `make && @ notify("built")`. A `Result` is true when its exit status is 0.

Lexical details:

- `|$` is the operator only when followed by whitespace. `ls |$PAGER` is a pipe into the command named by `$PAGER`.
- `<|` is not valid in bash nor in Python, so it needs no rule.

    ls |$PAGER                # a pipe into the command named by $PAGER
    echo hi |$ cat            # the operator: followed by a blank

Restrictions:

- A command whose first word starts with `$NAME=` is an error: write `NAME=value cmd`. It is Xonsh's spelling of the environment prefix, and would otherwise run a command named after the value of `$NAME`.
- A pipeline that receives stdin twice (`x |$ a <| y`, `x |$ a < file`) is an error.
- `>(` and backquotes are reserved in U; `<<(` is an error (`cat < <(L)` has a blank).

    x=3 | cat                 # error: `NAME=value` alone has no effect here
    echo `ls`                 # error: backquotes are reserved, write `$(ls)`

### Evaluation and wiring

Operands are evaluated left to right. `&&` and `||` short-circuit. The words of a command are expanded when evaluation reaches that command, so in `cd src && ls *.py` the glob is expanded after `cd` has run.

A pipeline is one job: its commands run concurrently, connected by pipes. Its words are expanded command by command, left to right. Whether a command is started before the words of the following commands are expanded is unspecified.

The **current destination** is where the stdout of commands goes by default. It is the terminal, except during the evaluation of a form that captures stdout (a pipe) and of a redirected subshell or group (`( L ) > file`). It is dynamically scoped: it also applies to commands run by functions called during that evaluation, and Python's `sys.stdout` follows it. It is fixed when a job is started, so a background job keeps the destination it started with.

For each pipeline the wiring is read from the text:

- stdin of the first command
  - the value on the left of `|$` or on the right of `<|`; otherwise inherited
- stdout of the last command
  - followed by `|>`: captured as text; otherwise the current destination
- stderr
  - inherited, unless `|&` or a capture flag

Redirections written in a command override this wiring for that command.

```xoxo
cd src && ls *.py                 # the glob is expanded after the `cd`
ls |> .splitlines() |> len        # stdout of `ls` is captured as text
echo hi |& cat                    # stderr goes into the pipe too
```

### Lists in command position

When the first word of a command is `@(expr)`, the value is converted like any other word: a string is the command name, a list of strings is the command and its first arguments (as in Xonsh).

```xoxo
build = ["make", "-j8"]
@(build) clean
```

## Running and capturing

`L` below is a list.

### Forms

- `L` or `$ L` as a statement
  - stdout goes to the current destination; the value is discarded and recorded as `$?`
- `L &` as a statement
  - stdout goes to the current destination; a job, registered with the runtime
- `$ L` as a P value
  - stdout goes to the current destination; the value of `L`: a `Result`, or a Python value when `L` ends in P
- `![L]`
  - the current destination, unless flags; the `Result` of `L`, after it ends
- `$[L]`
  - the shell's own stdout and stderr, whatever captures or redirections surround it; the `Result` of `L`, after it ends
- `!(p)`
  - the current destination, unless flags; a `Job`: `p` is started and not waited for
- `$(L)`
  - captured; runs in a subshell; the captured text, a `str`, trailing newlines stripped
- `${ L }`
  - captured, in the current context; the same as `$(L)`

Each delimited form has one type: `$(…)` is a `str`, `![…]` a `Result`, `!(…)` a `Job`. So `L` must end in a U stage there; a list ending in P is an error: move the P part out (`$(ls) |> .splitlines()`). In `!(p)`, `p` is one pipeline of commands (no `&&`, `||`, subshell, group or value pipe).

`![L]` is the delimited form of `$ L`. Like `$(…)` it may hold several lists separated by `;` or newlines (`![make; make test |-o]`): they run in turn, a capture covers all of them, and the value is the `Result` of the last. Where an open form is not allowed (an assignment value, inside brackets), `![L]` is used:

```xoxo
if $ git diff --quiet: print("clean")
ok = ![git diff --quiet]
```

`$[L]` is `![L]` with the output on the shell's own stdout and stderr (as they were when the session started), whatever captures or redirections surround it, here or in a caller. A function alias that runs `$[echo working]` shows `working` even inside `x = $(f)`; the captured text holds only what the alias wrote otherwise. Standard input is unchanged. There are no capture flags and no `&`; like `![…]` it raises only where its `Result` is dropped.

`$(…)`, `![…]` and `$ ` cover the whole list, across `&&` and `||`:

```xoxo
root = $(cd @(d) && git rev-parse --show-toplevel)    # cwd is unchanged afterwards
ref  = $(git symbolic-ref -q --short HEAD || git rev-parse --short HEAD)
```

In `$(L)`, the captured text is everything written to the capture's pipe while `L` is evaluated, by every command of the list. A value pipe applies to it from outside:

```xoxo
files = $(ls) |> .splitlines()
n = $(git rev-list --count HEAD) |> int
```

A capture is a pipe, as in other shells: `$(…)`, `${ … }` and a `![…]` with flags end when everything that holds the captured stream has closed it. So, as in bash, they wait for a background command or job started inside that keeps it: `$(sh -c 'server &')` waits for `server`, which `server > log &` does not do. ^C ends the wait. After ^Z a capture does not wait for the stopped command: it has what has come by then, and what the command writes once resumed is dropped.

In a U word, `$(L)` gives the same value, converted to arguments, and `@(X)` is the value of `X`, converted the same way. `![…]`, `$[…]` and `!(…)` are not words: a `Result` or a `Job` is not an argument.

### Background

`&` ends a statement like `;` does. The statement is then evaluated as a whole in the background and must end in a U stage. To keep the job as a value, use `!(p)`: `j = !(make)`, then `j.wait()` gives its [`Result`](../python_api.g.md#result). `&` inside `$(…)`, `![…]` or `!(…)` is an error. A redirection with no target before `&` (`make 2> &1`) is the error of the redirection: write `2>&1`.

`&` follows one pipeline of commands, or one [subshell or group](#subshells) alone: `a && b &` is an error: write `( a && b ) &`. A job that is a subshell, a group or a function alias runs in a thread of the shell, and starts with the variables and the directory of that moment. It has a number and no pid: the shell says `[1]`, `jobs` lists it (`( … ) &`), and the shell says when it ends. It is not a process of its own:

- it sees what the shell does later to the environment and to globals (Python objects are shared)
- its stdout and stderr stay where the shell's were at its start: a later capture or redirection does not take them, and a capture that it started in [waits for it](#running-and-capturing). A program of it still has a terminal as its stdout, when the shell's was one. To keep this, a file that is one of them is from then on appended to, by the shell too. A socket, which cannot be opened again, is not kept: the job writes where the shell writes at the time
- its stdin is `/dev/null` unless redirected, as for a background command of a bash script
- `fg` waits for it and gives its status. ^C then interrupts it as a foreground stage (below), with the status 130; if it goes on, as after a `time.sleep` or a blocking read, a second ^C gives the prompt back and leaves it in the background. `bg` has nothing to do: it runs already. There is nothing for `kill` to signal: kill its commands by pid
- ^Z does not stop it: under `fg` it gives the prompt back (status 148) and the job goes on. A ^C during Python code at the prompt or under `fg` also sends `SIGINT` to the commands of the other such jobs, but does not stop their Python code
- leaving xoxo waits for it to end, `disown` or not
- a program of it that opens the terminal itself (`sudo`, `ssh`) competes with the prompt, until `fg` gives it the terminal alone

The captured streams of `!(p)` are pipes, which nothing reads before `.wait()`, `.lines()` or `.chunks()`: as a bash coproc, a job that fills one is blocked until then. So `!(server |-OE)` is the job whose output should just show. On Linux, once a pipe has been full and unread for 5 s, a warning on stderr names the blocked job. `.wait()` reads both streams at once, to their end: like `$(…)`, it also waits for a background command that keeps one. A `Job` that is discarded stays blocked; leaving xoxo closes the pipes, so that a program that still writes gets `SIGPIPE`, and a function alias `BrokenPipeError`.

A [`Job`](../python_api.g.md#job) is not a `Result`: its truth value and the `Result` attributes (`.returncode`, `.out`, …) are errors (use `.wait()` or `![…]`), so that no wait is hidden in an attribute access. `.pid` is the pid of the pipeline's last process, as bash's `$!`, or `None` when it has none of its own (a callable alias runs inside the shell).

```xoxo
sleep 30 &                # the shell says when it ends
sleep 30 & echo started   # then echo runs at once
j = !(make)               # a Job
@ j.wait()                # a Result, once make has ended
print(j.returncode)       # error: use `.wait().returncode`, or `![…]` to run and wait
```

`j.lines()` and `j.chunks()` give the job's stdout while it runs: lines as text without their newline, or the bytes of each read; `j.jsonl()` and `j.paths()` make a value of each line ([converters](#converters)). A slow loop holds the job back. None of it is kept: after them `.wait()` gives the status and `.err`, and `.out` is an error. At the end they wait for the job and raise `CommandError` if it failed, as `$(…)` does. Closing one early (`break`, an exception, ^C) ends the job's processes with `SIGTERM` and closes its stdout, and its status raises nothing. One reader per job: a second call, or one after `.wait()`, is a `RuntimeError`; `!(p |-O)` has no stdout to read.

```xoxo
for line in !(tail -f log).lines():
    if "ready" in line: break     # ends tail
```

### Capture flags

A word made of `-` and letters, written after a `|` and last in `$(…)`, `![…]` or `!(…)`, says which streams are captured; blanks may surround it (`$(ls |-e)`, `$(ls | -e )`). It covers every list of the form. `o` is stdout and `e` stderr. A lowercase letter adds the stream to the form's default, an uppercase one removes it.

- `$(…)`: stdout by default
  - `$(L |-e)`: stdout and stderr in one text, in the order written
  - `$(L |-eO)`: stderr only
- `![…]`: nothing by default
  - `-o`: stdout into `.out`; `-e`: stderr into `.err`; `-oe`: both, separately
- `!(…)`: stdout and stderr, separately, by default
  - `-E`: no `.err`; `-O`: no `.out`; `-OE`: nothing

A flag that changes nothing is accepted (`$(… |-o)`, `![… |-O]`, `!(… |-oe)`); one that leaves `$(…)` with nothing to capture (`$(… |-O)`) and any other letter are errors (the other letters are kept for later variants). After a `|` on the same line, an unquoted `-` and letters is always the flag word, and an error anywhere but last in one of the three forms (`$(a |-e b)`, `ls |-e`, `${ ls |-e }`): a command of that name is quoted (`$(a |'-e')`).

The behaviour of a form does not depend on the command: `![vim f]` captures nothing and `!(fzf |-OE)` neither, so interactive programs keep the terminal. A stream not captured goes to the current destination (stdout) or is inherited (stderr).

A capture covers what every command of the list writes to that stream: in `![a | b |-e]` the stderr of `a` and `b` is captured, whereas `a | b 2> f` redirects only that of `b`.

Reading `.out`, `.err`, `.raw_out` or `.raw_err` of a [`Result`](../python_api.g.md#result) that did not capture that stream is an error (add the flag: `![… |-o]`); it is not `None`. A Xonsh user who writes `![cmd].out` is told, rather than handed `None`.

```xoxo
r = ![make -j8 |-oe]
if not r: print(r.err)
log = $(make -j8 |-e)
n = ![make -j8 |-e].err.splitlines() |> len
data = ![gzip -c f |-o].raw_out    # bytes
j = !(pytest -x)          # j.wait().out and .err
```

### Subshells

A **subshell** `( L )`, and `$(L)`, run without a fork: they have their own variables and aliases ([below](#a-subshells-variables)), and the working directory, the umask and the directory stack are restored after. `exit` inside a subshell leaves the subshell with that status. Python objects are shared, exported variables aside: a P operand that mutates one has a visible effect. What the Python statements of a body bind is [below](#what-python-binds-in-a-body).

```xoxo
(cd src && make)
(cd build && cmake .. && make) > build.log
```

`((` followed by `))` is an error where a command starts, as `$((` is: bash reads `((i++))` and `(( n > 3 ))` as arithmetic, which is written `@(n + 1)` here. The rule is bash's: it applies when the subshell that opens right after the first `(` ends right before the last `)`, so `((cd d && ls))` is an error too, while `((a || b) && c)`, `((a); (b))` and `( (cd d) )` are subshells in a subshell. A parenthesis in quotes does not count.

A subshell or a group in a pipeline (`( a; b ) | c`, `a | { b; c }`, `a |& ( b )`), or alone before `&` (`( a; b ) &`, `{ a; b; } > log &`), runs as a function alias does there (Aliases): in a thread of the shell, with the stage's streams (`sys.stdin` and `input()` read its input), in its own subshell, a group too (bash runs every stage in one). Its [variables](#a-subshells-variables) are its own, and on Linux its working directory and umask too: stages that run at once do not see each other's `cd`. Elsewhere than on Linux (or where a sandbox refuses `unshare`) such a thread shares the process's directory, and `cd`, `pushd` and `popd` in it are an error (status 1). `exit` inside ends the stage. `exit`, `source` and the other `source-…` builtins, as a stage or before `&`, are run so too (`exit 3 | cat` does not leave the shell). Its status is that of its last list, at its place in `pipestatus`. Its lists but the last are checked as a subshell's (as the statement that holds the pipeline is: not in `![…]`, `&&` operands, …; in a job always), and a failing one ends it; the last one only sets the status.

```xoxo
(echo a; echo b) | tr a-z A-Z        # A, B
make 2>&1 | { head -3; tail -3; }    # the first and last lines
{ echo header; ls; } | less          # both are paged
```

A foreground pipeline ends when all its stages have, as in bash: `sleep 5 | true` takes 5 s, and `yes | head -1` ends because `yes` gets `SIGPIPE`. ^C ends the stages of the foreground pipeline, a function alias's too: their commands get `SIGINT`, and their Python code a `KeyboardInterrupt` (the status is 130, nothing is printed). The exception takes effect at the next Python instruction, not inside a blocking read or `time.sleep`, which end first. A job (`&`, `!(…)`) is not interrupted, unless `fg` brings it to the foreground.

A **group** `{ L }` outside a pipeline runs `L` in the **current context**, as bash's `{ L; }`: a `cd` or an assignment inside stays, and `exit` leaves the shell. It takes redirections like `( L )`: `{ make; make test; } > log`. `{` opens it only as a whole word at command position, followed by whitespace; it ends at the `}` that matches it, so the `;` before it is optional and the `}` may touch the last word (`{ a; b }`, `{ a; b; }`, `{ a; b}`). A `{` or `}` of a word inside is matched like any other (`{ echo {x} }`); escape or quote one that is alone (`{ echo \} }`). As with `( L )`, a statement that starts with `{` where the default mode is P (a block) is Python, a dict or set display: write `$ { … }` there.

`${ L }` captures like `$(L)` but in the current context, as ksh93's and bash 5.3's `${ cmd; }`. It is told apart from `${NAME}` by the whitespace after `{`. It ends at the `}` that matches it, and the word around it goes on: `"${ pwd; }/x"`, `${ pwd}/x`, `${ ls }.splitlines()`. It takes no capture flags.

A deferred command is a function: `def deploy(): $ make && git push`.

#### A subshell's variables

A subshell (`( … )`, `$(…)`, `<(…)`, a stage of a pipeline or a [job](#background) that runs Python code) starts with the environment, the exports, the shell and process variables and the aliases of the code around it. What it writes stays in it:

- `$x = v`, `export` and what a builtin or `source-bash` sets give the subshell its own `x`, read before the session's global and before a local of a function around: `( $x = 2; echo $x )` prints 2 whatever `x` is outside.
- A change in place of an exported variable stays too, whatever names it: `( $PATH.append("/x") )` leaves `$PATH` alone, and after `export XPATH`, `( XPATH.append("/x") )` leaves `XPATH` alone. Of any other object, it is seen outside.
- `alias` and `unalias` act on the subshell's own table.
- A file that it runs with `source` acts as if written in the body: the rest of the body sees what the file binds, defines, exports or aliases, and nothing of it is left at the end. As for any `source`, a local of a function around is not the file's to read or assign.
- A process variable (`LANG`, `LC_…`, `TZ`) reaches the subshell's commands only, not the process: the locale and time zone of xoxo do not change.
- A name that the body binds (`x = …`, `x=word`, `+=`, `for`, `del`, etc.) starts with the value that `$x` has around the subshell, if it has one: a local around, a caller's export, a global or the environment, not a builtin. So `( PATH=$PATH:/x; … )` and `( n = n + 1 )` work, and nothing done to the name reaches outside. The value is the object itself, as in Python (`xs.append(…)` is seen outside), except for an exported variable, which is a copy.
- With no value around, the name has none until the body assigns it: reading it raises `UnboundLocalError`, and `${x:-default}` gives the default.
- A name that the body binds and that is a variable when the subshell starts (in the environment, or exported) is that variable: in `( EDITOR = "vim"; git commit )`, git gets `vim`. Before the assignment, commands get the value that it starts with, that of a local around included.
- `del $x` is bash's `unset`, for the rest of the subshell: a variable is unset there and unchanged outside. Of a caller's export, what is under it shows, as anywhere.

#### What Python binds in a body

A body that has a Python statement, or a `:=`, is one piece of Python code. What it binds depends on the form:

- **In a subshell**: `( … )`, `$(…)`, `<(…)`, and any group that is a stage of a pipeline or a job. The body is a nested function, so what it assigns is its own. It reads outer names as a function does; `nonlocal` and `global` reach outside. A name that it binds starts with its outside value ([below](#a-subshells-variables)).
- **In the current scope**: `{ … }`, `${ … }`, `![…]`, `$[…]`. The names they assign belong to the scope around. A `{ … }` that is a whole statement (no `!`, `|`, `&&`, `||` or `|>` around it) is part of the code around it, so `return`, `yield` and `break` work in it. Elsewhere the body is a nested function that declares what it assigns `nonlocal` or `global`: it cannot assign a name bound by a comprehension or lambda around the form, nor, for now, assign in a class body.

```xoxo
( x = 2; echo @(x) )          # prints 2; `x` outside is unchanged
{ n = 3; echo @(n) }          # `n` stays
![ found = True; test -e @(path) ]
```

A body that ends in a list has that list's value, as a body of commands does. One that ends in a Python statement has the value `<returncode=0>`, which is also `$?`; a capture still holds what its commands wrote: `$(for i in "ab": $ echo @(i))` is `"a\nb"`.

The lists at the body's own level are checked as said above. A command inside a compound statement of the body is always checked, as in a function: `(for i in "a": $ false) || echo x` raises, where bash prints `x`.

`return` cannot leave a nested body (`exit N` ends a subshell with a status), and `await` and `yield` are not supported there. An alias cannot hold Python code.

### Conditional expressions

`[[ … ]]` is bash's conditional expression, and bash runs it: xoxo reads the expression, expands each operand by its own rules, and runs `bash --norc --noprofile -c '[[ … ]]'` on the values (about a process each time). The operators, the patterns, the regular expressions and the status are bash's.

```xoxo
[[ -f $path && $name == *.py ]] && echo python
if $ [[ $answer =~ ^(y|yes)$ ]]: $ echo ok
```

- `[[` is a whole word at command position followed by whitespace, and `]]` a whole word that closes it (a blank, the end of the line, an operator or the header's colon follows). Inside, `&&`, `||`, `(`, `)`, `<` and `>` are the expression's operators, glued to a word or not (`[[ a<b ]]`), and so is a `!` where an operand may start. A newline continues the line. `;`, `&` and `|` are errors; quote one to use it as text.
- An operand is a word: `$NAME`, `${NAME:-x}`, `$?`, `$(…)`, `@(…)`, quotes, escapes, and a `~` at its start. It is one string: a list value is an error, nothing is split or brace-expanded, and a glob character is for bash's pattern, never for the files.
- A word that is all quoted is literal: `[[ $f == "*.c" ]]` compares with the text `*.c`. One that is not is a pattern after `==`, `!=` and `=` (the value of an unquoted `$p` too: `[[ $f == $p ]]`) and a regular expression after `=~`. In a word that has both, the quoted parts are literal: `[[ $f == "$dir"/*.c ]]`.
- The right side of `=~` is read as bash reads it: its parentheses nest and may hold blanks (`^(a|b c)$`), `|` is text, a `$` that starts no name is a literal `$` (`^[0-9]+$`). `<`, `>`, `&` and `;` outside its parentheses are errors: quote them. `BASH_REMATCH` is not kept.
- The operands of `-eq`, `-ne`, `-lt`, `-le`, `-gt` and `-ge` must be integers, else the error is xoxo's, before bash runs: bash would evaluate the text as arithmetic, and `a[$(cmd)]` runs a command. `-o` (bash's shell options) is an error; `shopt -q NAME` tests an xoxo option.
- The status and the messages of stderr are bash's: 0, 1, and 2 for a syntax error of bash (`[[ -n ]]`).
- It is a command like any other: it can follow `!`, `&&`, `||`, a pipe or `|$`, take redirections after `]]`, and be the condition of `if $ [[ … ]]:`. `NAME=value [[ … ]]` and `[[ … ]] &` are not implemented yet. `[[` anywhere but at command position is an ordinary word (`[[:alpha:]]` is a glob class).

### Redirections

- `< word`: stdin from a file
- `<<< word`: stdin from the string, followed by a newline
- `> word`, `>> word`: stdout to a file (truncate, append)
- `2> word`, `2>> word`: stderr to a file
- `&> word`, `&>> word`: stdout and stderr to a file
- `2>&1`, `1>&2`, `>&2`: merge one stream into the other; written without spaces

Every redirection operator has a target, which must expand to exactly one string. There are no heredocs: use a triple-quoted string with `<<<`, or `<|`.

Xonsh's named redirections are errors, to be written in the bash spelling: a word that is exactly `o`, `e`, `a`, `out`, `err` or `all` directly followed by `>` or `>>` (`cmd e> f` becomes `cmd 2> f`), and the words made of two of these names around `>` or `>&` (`e>o`, `err>out`, `o>&e` become `2>&1`, `1>&2`). Bash reads `e> f` as the argument `e` with stdout into `f`; nobody writes that on purpose, and `echo e >f` or `echo 'e'>f` still say it.

```xoxo
make > log 2>&1           # both streams to a file
sort < in.txt >> out.txt
echo a 1>&2               # to stderr
cmd e> f                  # error: write `2>`
cat <<< "one line"
```

## Aliases

`aliases` is Xonsh's mapping from a command name to an alias. A command whose first word, after [expansion](words.md#expansion), names an alias runs the alias: what a command runs depends on this mapping, never on how the text is scanned. `command NAME` bypasses aliases.

### String aliases

A string alias (`aliases["ll"] = "ls -la"`, or `alias ll='ls -la'`) is xoxo U text, whoever sets it (a Xonsh file too): what `![…]` may hold, lists separated by `;` or newlines, each ending in U. A Python statement, `&`, `@@`/`$$`, an empty text or a list ending in P is an error. The text is compiled when it is set: a syntax error is raised by the assignment, its location named `<alias NAME>`. Python inside it (`@(x)`) is evaluated when the alias runs, in the session's namespace (where top-level code runs), not at the call site. By its shape, an alias is:

- a **command** (one simple command)
  - the command that names it is replaced by the alias's command, followed by its own words; the alias's redirections and `NAME=value` come before the command's
  - it may stand wherever a command may: `ll src | less`, `ll &`, `$(ll)`
- a **pipeline** (two or more commands joined by `|`, `|&`)
  - its commands replace the one command in its pipeline: `psg ssh | wc -l` with `alias psg='ps aux | grep'` is `ps aux | grep ssh | wc -l`
  - the command's words and redirections go to the alias's last command, its `NAME=value` to every command of the alias
- a **list** (anything else: `&&`, `||`, `;`, a newline, a subshell, a group, `!`, a value pipe)
  - it runs as a group `{ L }` in the current context, with the command's words after its last command, the command's redirections and stdin on the group, and its `NAME=value` set for the duration of the group
  - as the whole pipeline it runs as a group; as a stage of a pipeline it runs in a subshell (Subshells); in `!(…)` or with `&` it is an error (bash reads its text into the pipeline)
  - a list whose last command is a subshell or a group takes no words

A text may also end in an operator that needs a command (`|`, `|&`, `&&`, `||`, `;`): the command's words are then that command, looked up as an alias again (`alias x='cd .. &&'`: `x ls` is `cd .. && ls`; `x` alone is an error). A text that ends in a blank (`alias sudo='sudo '`) makes the next word an alias too, and so on while the replacement ends in a blank (`sudo sudo ll`), as in bash, when that alias is words only (no redirection, no `NAME=value`).

Otherwise the words of a command are appended (bash's rule); there is no `$args`. After a replacement, the first word of each new command is looked up again, except the names already expanded on the way (`alias ls='ls --color'` runs the program `ls`); while an alias's body runs, its own name is no alias for the commands inside it.

A **list alias** (`aliases["ll"] = ["ls", "-la"]`) is a command alias whose words are literal: they are not expanded again (Xonsh expands `$NAME` and `~` in them). The aliases that `source-bash` (any `source-foreign`) reads are string aliases with bash's text, or `$ ` and the text (`pass show`: a program, not Python), when it compiles. Else they are as Xonsh makes them: words (with a line that says why), or a text run by bash for one with `;`, `` ` `` or `$(`.

`alias NAME=TEXT…` defines string aliases. `alias` and `alias -p` print every alias that is not a builtin as `alias NAME='TEXT'` lines, `alias NAME…` prints those, `unalias NAME…` removes them. A bad text prints its error and gives status 1; the other arguments are still done.

```xoxo
alias ll='ls -la'
alias psg='ps aux | grep'
alias up='cd .. && ls'
ll src | less             # ls -la src | less
psg ssh | wc -l           # ps aux | grep ssh | wc -l
up                        # a group: the `cd` stays
aliases["ll"] = ["ls", "-la"]     # a list alias: the words are literal
```

### Function aliases

A function alias (`aliases["f"] = f`, `@aliases.register("f")`) follows Xonsh's protocol: `f` takes any of `args`, `stdin`, `stdout`, `stderr`, `spec`, `stack`, … and returns `None`, a status, a string for stdout, or `(out, err[, status])`.

When the command is the whole pipeline (`f a`, `f > log`, `$(f)`, `![f |-o]`, `x |$ f`), `f` is called in the current context like a group. Its `print`, its commands and the programs they start have the destination and the terminal. `stdout` and `stderr` are `sys.stdout` and `sys.stderr`, `stdin` is `sys.stdin` when the command's stdin is redirected (else `None`), `spec` and `stack` are `None`, and an exception propagates as from a call.

As a stage of a pipeline, in `!(…)` or with `&`, it runs in Xonsh's thread, in its own [subshell](#a-subshells-variables) (its `cd` and `$x = v` do not reach the shell; [the directory](#subshells) as for any stage), with the stage's streams as `stdin`/`stdout`/`stderr`. The commands it runs read and write the stage's streams. Its Python code reads the stage's input too (`sys.stdin`, `input()`), when the stage has one (the first of a pipeline reads the process's). Captures, redirected subshells and redirected groups inside it apply to it only. An exception is reported and gives status 1.

```xoxo
def hello(args, stdin=None):
    print("hello", *args)
aliases["hello"] = hello
hello a b                 # prints hello a b
hello a b | tr a-z A-Z    # a stage of a pipeline: Xonsh's thread
```

## The Python side

P is Python (the version of the running interpreter) plus the operators above and the forms below. It does not depend on the Coconut compiler.

### Unix forms

- `$ L`
  - where allowed (see Where things end): the value of `L`
- `$(L)`, `${ L }`, `![L]`, `$[L]`, `!(p)`
  - see Running and capturing
- `$NAME`
  - the variable `NAME`, looked up as [Variables](#variables) says, as the typed Python value that the runtime holds (`$PATH` is a list). It can be assigned and deleted. In a path variable, an entry that is only a reference to the variable (`$PATH = "/opt/bin:$PATH"`, `$PATH = ["/opt/bin", "$PATH"]`) stands for the entries it held before. See [Variables](#variables).
- `$?`
  - the `Result` of the last command

`$?` is a `Result` rather than an `int`, so that `if $?:` means success as `if $ cmd:` does. Comparing a `Result` with an `int` raises `TypeError`, so `$? == 0` fails loudly: write `$?.returncode == 0`. The environment variable `$LAST_RETURN_CODE` (an `int`, as in Xonsh) is always `$?.returncode`.

A top-level statement whose root is P (an assignment, `if`, `def`, `print($?)`, an expression) that ends without an exception sets `$?` to `<returncode=0>` once it has ended, so `false` then `print($?)` prints the failure and only then resets it. A statement of commands (a list, `$ L`, `![L]`) leaves `$?` as it set it, and an exception keeps the failure. A script whose last statement is P exits 0. This also holds when the statement ran commands that did not raise: `r = ![false]`, `if $ false: pass` and a `try` that caught a failed `$(…)` give 0, where bash's rule would give 1 for the first. `x = $(false)` raises (see Evaluation details), so it keeps the failure.

In P, `@` and `@=` after an operand are Python's matrix multiplication.

```xoxo
if $?: print("ok")        # success
ok = $?.returncode == 0   # not `$? == 0`, a TypeError
$PATH.append("/opt/bin")  # $PATH is a list
$EDITOR = "vim"; del $EDITOR
```

### Path strings

A string with a `p` prefix is a path: `p"~/notes"` is a `pathlib.Path`. The prefix is one lowercase `p`, with Python's `r`, `f` or `rf`/`fr` (any letter case, any order): `p`, `pr`, `rp`, `pf`, `fp`, `prf`, `pfr`, … `P`, `pb`, `pu`, `pt` and `pp` are not prefixes. A p-string is Python text only: in a word it is an error (see Strings). The rest of the literal is Python's own: quotes, triple quotes, escapes, and for `pf` replacement fields, which may hold xoxo forms (`pf"{$HOME}/x"`).

The value is `pathlib.Path(s)`, where `s` is the literal's value (after its fields, for `pf`) expanded as Xonsh's p-strings are:

- `$NAME`
  - replaced by the environment variable when it is set; an unset name stays as typed (`p"$NOPE/a"` is `Path("$NOPE/a")`, where the word `$NOPE/a` is an error). `${NAME}` is not replaced. Only while `$EXPAND_ENV_VARS` is true (the default).
- `~` and `~user`
  - at the start, and after the first `=` and after each `:` that follows it (`p"a=~/x:~/y"`), while `$XONSH_SUBPROC_ARG_EXPANDUSER` is true (the default).
- `pr"\d"`
  - keeps its backslash, and is expanded all the same.

Examples:

```xoxo
for f in p"~/notes".glob("*.md"): print(f.stem)
cfg = p"$HOME/.config" / "xoxo"
text = pf"{base}/{name}.txt".read_text()
print(pr"~/a\b".name)
```

The last one gives `a\b`: the backslash is kept, and on POSIX it is part of the name.

The expansion is Xonsh's, so it reads the process environment where a word reads xoxo's: `~` in a p-string is `os.path.expanduser` of the process's `HOME`, while a word's `~` is `$HOME`. After `$HOME = "/foo"`, `echo ~/a` prints `/foo/a` and `p"~/a"` is still under the old home (Xonsh gives the old home for both). This is the interim of the choice in decision 152.

A p-string is an expression, never a pattern: `case p"x":` is a call pattern and raises `TypeError` when it runs (compare with a guard: `case v if v == p"x":`). It is not an attribute name either: `os.p"x"` is an error, "a xoxo form cannot be used here".

Two p-strings, or a p-string and another string, next to each other on a line (`p"a" "b"`, `"a" p"b"`, `p"a" p"b"`) are an error, "a p-string cannot be joined to another string": write one p-string, or join paths with `/`. The value is a plain `pathlib.Path`: it has no `.cd()`, and `mkdir`, `chmod` and `touch` return what `pathlib` gives them (decision 152). See [Differences From Xonsh](differences_from_xonsh.g.md).

### Glob strings

A string with a `g` prefix is a glob: `g"*.py"` is the list of the paths that match, as `*.py` is in a word. The prefixes are `g`, `gp` and `pg`, lowercase: `g"…"` and `g'…'` give a `list[str]`, `gp"…"` a `list[pathlib.Path]`. A g-string is Python text only: in a word it is an error (see Strings). The same letters with one `f` or `F` (`fg`, `gf`, `gpf`, `fpg`, …) are an error, "a g-string has no replacement fields": use `@(…)` (`g"@(d)/*.py"`). `G`, `gr`, `gb` and `gg` are no prefixes: a name, then a string, as before. `g"""` and `g'''` are an error: one quote only, and the g-string ends on its line ("unterminated g-string" otherwise).

The content is not a Python literal: it is one word, scanned and expanded as an argument of a command is (see [Parts](words.md#parts) and [Expansion](words.md#expansion)). Quotes, `\` escapes, `$NAME`, `${NAME}`, `${NAME:-d}`, `$(…)`, `${ … }`, `@(…)`, braces and `~` all work, and `*`, `?`, `[…]` and `**` are glob characters. There is no `r` (a backslash is an escape, as in a word) and no replacement field. The differences from a word:

- every alternative is a pattern
  - even one with no glob character: `g"a"` is `["a"]` when `a` exists, `[]` when it does not
- no match gives nothing
  - a pattern that matches nothing adds nothing, whatever `config.failglob` says, so a g-string with no match is `[]`; the other options (`dotglob`, `nocaseglob`) and `**`, `***` apply as in a word
- no URL exception
  - `g"http://x/?"` is matched like any pattern
- values are literal
  - the value of `$NAME`, `$(…)` and `@(…)` is never a pattern (a `$D` that holds `[1]` matches the name `[1]`)
- an unset `$NAME` is an error
  - as in a word; `${NAME:-d}` for an optional one

The matches of each alternative are sorted, the alternatives keep their order and duplicates are kept, as in a word. `~` is `$HOME` as xoxo has it.

A blank, `;`, `|`, `&`, `<` or `>` unquoted in a g-string, the characters that end a word, is an error: quote or escape it (`g"'a b'*"`, `g"a\ b*"`). `(` and `)` are errors as in a word (decision 157).

Examples:

```xoxo
for f in gp"src/**/*.py": print(f.stem)
if not g"*.lock": print("no lock file")
$D = "d"; print(g"$D/*.{py,md}")
d = "src"; print(g"@(d)/*.py")
echo @(g"*.py")
```

A g-string is an expression, never a pattern: `case g"x":` is an error, "a xoxo form cannot be used here", as is `os.g"x"` (an attribute name). Two strings next to each other on a line (`g"a" "b"`, `"a" g"b"`, `g"a" g"b"`) are an error, "a g-string cannot be joined to another string": join lists with `+` (`g"*.py" + g"*.md"`). The value is a plain `list`, with none of Xonsh's `.sorted()` or `.files()`. See [Differences From Xonsh](differences_from_xonsh.g.md).

### The function side of `|>` and `<|`

`x |> f` and `f <| x` apply the function side `f` to the value `x`. It is one of:

- an expression that starts with `.`
  - an attribute or a method of the value: `.name`, `.splitlines()`
- any other expression
  - it must evaluate to a callable, which is called with the value; an [arrow lambda](#arrow-lambdas) names it

```xoxo
ls -la |> .splitlines() |> len
curl -s $API/items |> json.loads |> d => d["items"][:3]
jq '.[] | .name' <| json.dumps(rows)
@ rows |> json.dumps |$ jq '.[] | .name' |> .splitlines()
![make -j8 |-e] |> .err.splitlines() |> len
```

A P stage stops before a comparison, `not`, `and`, `or`, `if … else` and lambda: `ls |> len > 3` is `(ls |> len) > 3`. A stage that needs one of these is parenthesized: `x |> (f if c else g)`. An [arrow lambda](#arrow-lambdas) is a stage without parentheses, and holds them: `ls |> x => len(x) > 3` compares in the lambda.

All value pipes are at one level and left associative: `jq . <| data |> json.loads` is `(jq . <| data) |> json.loads`. A second `<|` in a chain is an error: write `x |> g |> f`.

A failed command left of `|>` or `|$` raises `CommandError`, like `$(…)`.

**`map` and `filter`.** In xoxo code, `map(f)` is `xs => map(f, xs)` and `filter(f)` (`filter(None)` too) is `xs => filter(f, xs)`: `@ xs |> map(str.strip) |> filter(None) |> list`.

- The keywords of `map` go through (`map(f, strict=True)`, Python 3.14).
- Any other call is Python's. Both are still types (`isinstance(x, map)`, `class M(map)`), though `type(x) is map` is false.
- Imported Python modules have Python's.

### Arrow lambdas

`x => expr` is Python's `lambda x: expr`, with its precedence, scopes and errors: `x => y => x + y` nests to the right, and `1 + x => x` is refused.

```xoxo
f = x => x + 1
add = (x, y=1, *rest) => x + y
config.prompt = () => f"{Path.cwd().name} $ "
@ sorted(files, key=p => p.stat().st_size)
@ map(=> _ + 1, xs) |> list
ls |> x => x.upper() |$ wc -l
ls |> => _.upper() |> print
curl -s $API |> json.loads |> d => d["items"][:3]
if $ whoami |> u => u == "root": print("careful")
```

**Parameters.** One name, or a parenthesized list of all that `lambda` accepts, `()` included. No annotations.

**Implicit.** With no parameters before it, `=> expr` is `lambda _=None: expr`: it takes one argument or none. `_` in it is that argument, not the last value of the prompt; `() => _` reads the outer `_`. After a keyword argument's `=` it needs a blank, `key= => -_`: `==>` starts with `==`.

**As a stage.** After `|>` or `<|`, a lambda needs no parentheses and ends at the next value pipe of its level: `@ 5 |> x => x > 3 |> print` prints `True`. So its parameters are not seen by the later stages. Coconut differs: its lambda takes the rest of the chain.

- Only a lambda that is itself a stage ends there: in `f = x => x |> g` and `a |> (x => x |> g)` the pipe is in the lambda.
- A lambda nested in a stage lambda, outside brackets, ends where it does: `a |> x => y => x |> g` pipes into `g` after both.

**Python only.** In a command, `=>` is text: `x => 1` typed as a statement runs `x` with the argument `=` and its output redirected to a file `1`; `@ x => 1` is the lambda. As in a `lambda`, `$ ` cannot open a command in the body (use `$(…)`), and `{…=}` in an f-string cannot show an arrow lambda yet.

```xoxo
f(x) => 1                 # error: `=>` needs a name or a parenthesized list of parameters before it
(x: int) => x             # error: a lambda's parameters have no annotations
```

### Not included

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]` (they collide with `$(` and `$[`), starred and none-aware pipes, composition `..`, none-aware operators, `->`, statement lambdas `def (x) => …`, implicit application `f x`, operator functions, pattern matching, `data`, `where`, tail call optimization.

From Xonsh: `@$(…)` is an error (write `@($(…).split())`); `${expr}`, macros, `?`/`??` help suffixes, backquote globs (write `g"…"`, see Glob strings), `and`/`or` between commands, decorator aliases, the `e>o` family of redirections, and extended globs (`*.@(py|md)`: `@(` is always Python; use braces or one glob per pattern). `! (…)` with a space is a negated subshell. See [Differences From Xonsh](differences_from_xonsh.g.md).

```xoxo
@$(ls)                    # error: write `@($(ls).split())`
ls *.@(py|md)             # error: write `*.{py,md}`
```

### Variables

`x` and `$x` are looked up the same way:

1. locals, then enclosing functions;
2. what the functions that are calling export ([Exported locals](#exported-locals)), innermost first, and what `@.env.swap` sets;
3. the module's globals;
4. builtins, for a bare name only: an unset `$dir` is not the function;
5. the environment: `print(HOME)` reads the variable.

- In a function, a local read before it is assigned raises `UnboundLocalError`, for `$x` too. A [subshell's names](#a-subshells-variables) start with their outside value.
- The environment is not in `globals()`: `dir()` and completion stay Python's.
- So, as in bash, a name that you forgot to define may be read from the environment.
- A builtin added after start-up is seen; one replaced (`builtins.open = …`) is not.

At the top level (the prompt, a script, a sourced file):

- `x = v`, or `x=v`, is a Python global, not exported by itself.
- `$x = v`, or any other write to the environment (`@.env["x"] = v`, what a builtin sets), assigns the global `x` when there is one, and exports it. Without one, it sets the environment variable.
- A global whose name is set in the environment is that variable (bind on write): after `EDITOR = "vim"` where `EDITOR` was inherited, commands receive `vim`.
  - This holds however the global is bound (`for`, `import`, `def`, `with`, `:=`, etc.).
  - A default that Xonsh registers (`$TITLE`) is not set. `_` and dunder names are never bound, and a module's globals stay its own.
- `del x` of such a global, and `del $x`, remove both the global and the variable. `del $x` also removes a global that is not exported.

A global that is a path variable takes Xonsh's type once the environment is read: after `XDG_DATA_DIRS = "/a"`, `XDG_DATA_DIRS` is soon a list, and `$XDG_DATA_DIRS.append(…)` changes it. So does an exported local.

A command receives each variable as text:

- a name that Xonsh knows (`$PATH`, any `*PATH` or `*DIRS`, etc.): as Xonsh converts it
- else a string, number, truth value or path: as `str()` gives it
- `None`: not at all
- anything else (a function, a list) is an error:
  - when it is assigned to the environment (`$x = v`, `export x`, `@.env.swap(…)`, a shell or process name such as `TZ = …`, etc.), which leaves the variable as it was: `$x: a list has no text form; an environment variable needs one`
  - in a word that reads it, `$x: a list has no text form here`; `@(x)` gives the value as it is
  - when a command starts, whether or not the command uses it, for a global that is a variable by its name (`EDITOR = [1]` where `EDITOR` was inherited): `$x: a list has no text form; a command cannot receive it`

#### Exported locals

In a function, `$x = v` (or `+=`, `for $x in …`, etc.), where `x` is a local of this function or of one around it, assigns it and **exports** it, as do [`export` and `local -x`](#export-and-local--x): until this call ends, the functions it calls see it, as `x` and as `$x`, and so do their commands. It stays the one variable: a later `x = w` changes what they see, and a `$x = w` of a callee changes the function's `x`.

```xoxo
def sorted_c():
    local -x LC_ALL = "C"  # `sort`, `h` and h's commands get C until `sorted_c` returns
    $ sort file
    h()
def h():
    $ echo $LC_ALL         # C when `sorted_c` calls it
```

- Otherwise `$x = v` assigns the export of a calling function, if there is one, else it is as at the top level (above): it outlives the call.
- `del x` or `del $x` of the function's own export unsets the name for its callees and their commands until it is assigned again. `del $x` of a caller's export removes it: what is under it shows.
- A generator or an `async` function cannot export a local, as the value would leak at each `yield` or `await`: a compile error. Use `with @.env.swap(x=…):`.
- A subshell, a pipeline stage and a job have [their own copy](#a-subshells-variables).

#### Shell and process variables

Some names have no Python global. Assigning one acts at once:

- **Shell variables**, `PATH`, `PWD`, `OLDPWD`, `CDPATH` and `HOME`, decide what the shell does.
- **Process variables**, `LANG`, `TZ` and every `LC_…`, decide what the process does: setting one also sets `os.environ` (which [no other write changes](../config.md#what-python-code-sees-of-the-environment)) and the locale or time zone of the C library. A locale that cannot be set is a warning, and the value stays. `NAME=v cmd` and `@.env.swap` are for commands only: the process does not change.

At the top level, in a subshell's body and after `global`, `PATH = "/bin"` is `$PATH = "/bin"`, typed as Xonsh types it (`$PATH.append(…)` works), and `del PATH` unsets the variable. They are only assigned: binding one with `for`, `import`, `def`, `with`, etc. is a compile error. In a function such a name is a plain local, which commands do not see: assigning it there raises a `SyntaxWarning`, unless the function exports it (`local -x PATH = …`, `$PATH = …`).

#### `export` and `local -x`

bash's two statements, for those who prefer them to `$x = v`:

```xoxo
export EDITOR = "vim"           # `$EDITOR = "vim"`: Python after the `=`
export PATH="$PATH:/opt/bin"    # no blank before the `=`: a word, as in bash
export A B=1                    # several names and `NAME=word`
def f():
    local -x PATH="$PATH:/opt/x/bin"    # the value reads the `PATH` outside
    local -x n = 3              # a local that commands see: an int for Python
    local -x LANG               # declared now, exported whatever it is given later
```

- `export X = v` is `$X = v`, and `local -x X = v` assigns the local `X` and exports it ([Exported locals](#exported-locals)).
- `export X=word` and `local -x X=word`: `word` is read and expanded as in [`NAME=word` alone](#nameword-alone); the value is a `str`.
- In the value of `local -x X = v` and `local -x X=word`, `X` is the function's own if it has a value, else what `$X` is outside the function: a caller's export, a global, the environment (a variable of which is a copy). A read of `X` before the statement still raises `UnboundLocalError`, and so does the value when `X` is a local of a function around.
- `export X` exports what `X` names: a local (of this function or of one around it); a global, which commands receive from then on; or a name that only the environment has, which needs nothing. No such name is a `NameError`, a local that has no value yet included.
- `local -x X` makes `X` a local of the function (or of the subshell's body) and exports it, assigned or not: commands see each value that it is given later; until then they have no `X`. In a subshell's body, `X` starts with its [outside value](#a-subshells-variables), if it has one, which is exported at once.
- `local -x` at the top level, in a class body or for a name declared `global` or `nonlocal` is a compile error.
- Each can be a whole statement. `export` in its `X` and `X=word` forms can also be an operand of `&&` and `||`, as in `[[ -n $x ]] || export X=1`: it does what the statement does, and is true. `export X = v` and `local -x` cannot.
- With `export` or `local -x`, `|`, `&`, `!` and redirections are not implemented. After `|`, and as `$ export`, `export` is a command name. In an alias they are refused.
- Not in the language: `export -n X` (write `del $X`), the other options, `export` alone, and `local` without `-x`: an assignment already makes a local.

#### `NAME=word` alone

A command made only of `NAME=word` items assigns each, from left to right, as `NAME = v` would there: a global at the top level, a local in a function (`$ n=3`), the subshell's own in a subshell. `v` is the word expanded as in `NAME=word cmd` (no globbing), always a `str`: `n=3` gives `"3"`, `n = 3` gives `3`.

```xoxo
dir=~/src n=$(ls | wc -l)      # two strings
[[ -n $u ]] || u=default       # an operand of `&&` and `||`
@ count=3                      # in Python: an int
```

- It is a whole statement or an operand of `&&` and `||`, where it is true. As a statement it leaves `$?` as it was.
- With a pipe, `!`, `&`, a redirection or in `!(…)` it would have no effect: an error. So is `x==3`, a comparison typed without blanks, and the assignment of a Python keyword.
- In an alias it is an error: an alias is commands, not Python.
- A `(` in the first word means Python (`x=int(3)`), and `x+=3` is a command name.

### The session object `@.`

`@.` followed by a name, where a Python operand starts (after `=`, `(`, `,`, an operator, `return`, `|>`, inside `@(…)`, in an f-string field, after `@ `), is xoxo's session object ([its members](../python_api.g.md#the-session-object-)), in the spelling that Xonsh uses. It has three attributes:

- `env`
  - the environment as a mapping: `[]`, `get`, `in`, `del`, iteration. `swap(**values)` is a context manager that exports the values for its block, as a function does its [exported locals](#exported-locals): to the code it runs, the functions called and the commands, in the running thread. On exit (also after an exception) each name has what it had before, or is unset if it was. `help(name)` prints what the runtime documents about the variable.
- `imp`
  - inline import: `@.imp.json.dumps(x)`, `@.imp.os.path.join(a, b)`. The attribute is the module that `importlib.import_module` gives; a missing attribute of a module is its submodule, imported on the spot (`@.imp.xml.etree.ElementTree`). `@.imp.m` stands for the module: attributes read and set go to it, and `importlib.reload` takes `sys.modules['m']`.
- `lastcmd`
  - the `Result` of the last command, the object that `$?` is

Any other attribute is an `AttributeError` that names the three; for Xonsh's own (`ctx`, `shell`, `execer`, `history`, `aliases`, `builtins`, `commands_cache`, …) it also says that xoxo does not expose Xonsh's session.

After an operand `@` is the matrix product (`a @.5` is `a @ 0.5`, as in Python). A statement that starts with `@.` is P. In a word `@` is a plain character, except in `@(`: `echo @.env` prints `@.env`; in `"…"` nothing changes.

```xoxo
@.env["X"] = "1"
with @.env.swap(LC_ALL="C"): $ sort f
print(@.imp.os.path.join("a", "b"))   # prints a/b
print(@.lastcmd)                      # the object that `$?` is
```

## Where things end

All rules apply to unquoted text outside brackets opened in the region.

**A command** ends before the first of:

- `|`, `|&` (the pipeline continues with another command)
- `|>`, `|$ `, `<|`
- `&&`, `||`
- `;`, a standalone `&`, end of line
- the `)` closing the enclosing `$(`, `!(`, `@(` or subshell, the `]` closing the enclosing `![`, or the word `}` closing the enclosing `{ … }` or `${ … }`
- in the header of a compound statement: a `:` followed by whitespace or end of line

Nothing else ends it. `,`, `==`, `and`, `in`, `is`, `>`, `]`, `}` are command text:

```xoxo
if $ whoami == "root":      # WRONG: runs `whoami == root`
if $(whoami) == "root":
if $ whoami |> u => u == "root":
```

So that a Python word is never an argument by mistake, a word that Python could read as the rest of the line (`and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`) cannot start an unquoted word of a `$ ` command that follows Python code on its line: after a header colon, in a header, as an operand. `if $ echo and True:` and `if a: $ rm x else: y()` are errors; quote the word (`"and"`) or write the command as `![…]`. The word's unquoted start is what counts: `and$(f)` is refused, `android` and `-and` pass. Other keywords stay words (`if a: $ echo for while`), and after `;` the rule does not apply.

Inside `![…]`, `[` and `]` match, so a `]` ends the form only when every `[` opened inside it is closed: `![[ -f x ]]`, `![ls *.[ch]]`.

**P text** follows Python's grammar. Scanning left to right, it continues until `|$ `, `&&` or `||`, after which the text is U, or until `;`, a `&` not followed by an operand, end of line, or a closing bracket of the enclosing code. Inside it `|`, `&`, `<`, `>` are Python operators.

**Open forms.** `$ L` contains a whole list and `@ X` the rest of the P text: they extend to `;`, a standalone `&`, end of line, the `)` of the enclosing delimited form, or the `:` of a compound statement header. They are allowed only:

- at the start of a statement;
- at the start of an operand of `&&` or `||` (`@ ` only, and only as the last operand of the list: `$ a && @ x || b` is an error);
- in P: after `return`; in a compound statement header (`if`, `elif`, `while`, `for … in`, `with`); as the operand of `not`, `and`, `or` or a comparison.

They are not allowed in the value of an assignment (`=`, augmented, annotated, `:=`), inside brackets opened in P (call arguments, displays, subscripts, parentheses), or as a word of a command. Use `![…]`, `$(…)`, `@(…)` there: with parentheses, the sigil is written outside, so `($ L)` and `(@ X)` are errors.

```xoxo
if $ test -d .git && git diff --quiet: print("clean")
while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)
return $ make
x = ![make]                 # not: x = $ make, nor x = ($ make)
print($(ls))                # not: print($ ls)
```

## Conversions

### Value to arguments

This is the conversion of `$(…)` and `@(…)` in a word, and of the value of an `@(…)` that is a whole word.

- `str`
  - one argument, unchanged
- `os.PathLike`
  - one argument, `os.fspath(v)`
- `bytes`
  - one argument, `os.fsdecode(v)`
- `int`, `float`
  - one argument, `str(v)`
- any other iterable (a `list`, a `tuple`, a generator, a `dict`: its keys)
  - one argument per element, each converted by the rows above; an empty one gives no argument
- `None`, a `bool`, a `Result`, a `Job`, anything else
  - an error. A `bool` is not an `int` here: `@(a == b)` is almost always a mistake.

Inside `"…"` a value is one piece of text and a list is an error.

```xoxo
echo @("a b") @(["c", "d e"]) @(3) @(Path("/tmp"))    # five arguments: a b, c, d e, 3, /tmp
echo @(None)              # error: cannot use a None as an argument
echo @(a == b)            # error: a bool
echo "n = @(n)"           # one piece of text
```

### Captured output to a Python value

Decoded as UTF-8, with undecodable bytes kept as surrogate escapes; all trailing newlines are removed. The `.out` and `.err` of a `Result` are decoded the same way but not stripped; `.raw_out` and `.raw_err` are the bytes.

```xoxo
x = $(echo a; echo b)     # 'a\nb'
r = ![echo a |-o]
r.out                     # 'a\n'
```

`r.parse()` is the output as a structured value, by [jc](https://kellyjonbrazil.github.io/jc/): the parser jc's magic syntax picks for the last command (aliases resolved), or the one named. No parser for the command is a `LookupError` (name one); jc is optional ([config.md](../config.md), Libraries at the prompt).

```xoxo
![ls -l |-o].parse()                  # a list of dicts
![cat /etc/hosts |-o].parse("hosts")
```

### Converters

A [`Result`](../python_api.g.md#result) that captured stdout (`![… |-o]`, `j.wait()`) has methods that read it as a value:

- `.json()`, `.yaml()`, `.toml()`: the parsed document. `.yaml()` needs PyYAML in xoxo's environment.
- `.xml()`: the root `Element`, by `xml.etree.ElementTree`
- `.jsonl()`: a list, one value per line; blank lines are skipped
- `.lines()`: the lines, without their newline
- `.path()`, `.paths()`: the first line, or each line, as a `Path`, not stripped

When the command failed they raise `CommandError`, as `$(…)` does; when stdout was not captured the error is that of `.out`.

A [`Job`](../python_api.g.md#job) has them too: its `.lines()`, `.jsonl()` and `.paths()` are iterators over the output [as it comes](#background), and the others wait for the job.

Add your own with `@converter` on a function from the text to a value: `r.name()` and `j.name()` then exist (the latter waits). Defining a name again replaces it; a name that `Result` or `Job` already has, or one that starts with `_`, is a `ValueError`.

```xoxo
items = ![curl -s $API |-o].json()["items"]
for f in ![git ls-files |-o].paths(): print(f.suffix)
for entry in !(journalctl -f -o json).jsonl(): print(entry["MESSAGE"])

from xoxo import converter

@converter
def lxml(text: str):          # in rc.xo, to have it in every session
    import lxml.etree
    return lxml.etree.fromstring(text.encode())

![curl -s $URL |-o].lxml()
```

### Python value to stdin [provisional]

This is the conversion of the left side of `|$` and the right side of `<|`.

- `str`
  - encoded, followed by a newline unless empty or already ending with one
- `bytes`
  - unchanged
- a `dict` (any mapping)
  - one line of JSON (`json.dumps(value, ensure_ascii=False, default=str)`): `{"a": 1}`
- any other iterable
  - each element followed by a newline; an element that is a `dict`, `list` or `tuple` is one line of JSON, any other that is neither `str` nor `bytes` is its `str()`: `rows |$ jq .name` for `rows = [{"name": "a"}]`
- anything else (`3`, `None`, a path)
  - its `str()`, as a `str`

When the left side of `|$` is a pipeline, the value is its captured stdout. The newline rule makes `ls |> x => x.upper() |$ wc -l` count every line, as `<<<` does in bash.

```xoxo
@ "hi" |$ cat             # prints hi
@ ["a", "b"] |$ cat       # prints a, b
@ 3 |$ cat                # prints 3
```

## Evaluation details

### Truth

- A `Result` is true when the exit status is 0 (the status of the last command of the pipeline; with `shopt -s pipefail` (`set -o pipefail`, `config.pipefail`) it is that of the last command that failed, 0 when none did; `pipestatus` is unchanged).
- `&&` and `||` are Python's `and` and `or`: a P operand counts by its Python truth value, so `None` is false. Their value is the value of the last operand evaluated.
- A Python exception is not a failure: it propagates and aborts the statement.

    if $ test -d build: print("yes")
    make && @ notify("built")             # a P operand after `&&`
    print(None or 3)                      # prints 3

### Failure of a command

A failed `Result` raises `CommandError`, which carries it, where the code drops it: where it is the value of an expression statement, or of the last operand of a dropped `&&`, `||`, `and` or `or`. That covers a statement of commands (`make`, `$ L`), `![…]`, `$[…]`, `j.wait()` and a call that returns a `Result`. It is the rule of bash's `set -e`, read from the text (`true && false` raises, `false && true` does not, `false || false` does) and applied when the statement runs, to what the value is (a dropped `subprocess.run(…)` never raises).

- Not dropped, so nothing raises: a `Result` that is tested (`if`, `while`, `not`, an operand of `&&` or `||` but the last, `! p`) or used (assigned, passed, returned, stored, in a tuple: `![a], ![b]`). A failed `Result` is false, and `$?` holds it.
- `$(L)`, `${ L }` and `@$(L)` always raise when their value is a failed `Result`; so does a failed pipeline left of `|>` or `|$`.
- `$(…)`, `${ … }`, `![…]` and `$[…]` check every list but the last as a statement, whatever the form is used for: `$(echo a; false; echo b)` raises at `false`. The last list is dropped, tested or used as the form is. The lists of a subshell or a group are checked as the statement that holds it is: `(false; true)` raises, `(false; echo in) || echo x` prints `in`, as in bash. In a body with Python statements these are the rules of the lists at its own level ([Subshells](#what-python-binds-in-a-body)).
- The prompt raises as a script does, then catches the error at the top level: it prints nothing (`$?` holds the `Result`) and skips the rest of the input, so `false; echo hi` does not reach `echo`. A failure raised inside a function keeps its message.
- A command that does not exist is a `Result` with status 127. An error in expanding a word is an exception.
- [`r.check_returncode(ok=(0, 1))`](../python_api.g.md) raises when the status of `r` is not in `ok`: for `grep` or `diff`, where 1 is an answer.

```xoxo
false && true; echo $?    # prints 1, and nothing is raised
true && false             # raises CommandError
![false]                  # raises: the Result is dropped
r = ![false]              # a Result, nothing raised
r.check_returncode(ok=(0, 1))    # raises on a status other than 0 and 1
if ![false]: pass         # tested: nothing raised
j = !(false); j.wait()    # raises
x = $(false)              # raises CommandError
nosuch                    # xoxo: nosuch: command not found, status 127
```

### Display

In the interactive shell, an expression statement displays its value, in the blocks of the input too (`if`, `for`, `while`, `with`, `try`, `match`) but not in a `def` or `class` body, when the root of the expression is a P node, or a value pipe that ends in P, and the value is not `None`, as the Python REPL does. A U statement (a list, whatever it contains) displays nothing.

```xoxo
ls |> .splitlines() |> len        # a value pipe ending in P: prints 30
@ True and $ true                 # the root is `and`: prints <returncode=0>
true && @ True                    # the root is a list: prints nothing
for i in range(2): i              # prints 0 and 1
```

The value is laid out to the terminal's width, and a list of rows is a table (`config.pretty`; [interactive.md](../interactive.md#values)). A `Result` displays compactly: `<returncode=0>`, `<returncode=1 err='…'>`. Displaying is not a use: a failed `Result` is displayed, then raises (`![false]` shows `<returncode=1>`, and the rest of the input is skipped). A tuple is a use: `![false], ![true]` is shown and not raised.

## Lines, comments, continuation

- Source text is UTF-8. A file or standard input that is not gets one error line naming the line and the byte, and status 2.
- `#` starts a comment in both modes (in U, at the start of a word: `echo a#b` prints `a#b`).
- U text continues on the next line after a trailing `|`, `|&`, `|>`, `|$`, `<|`, `&&`, `||` or backslash, and inside an unclosed quote, `$(`, `${ `, `![`, `!(`, `@(`, subshell (`(`), group (`{ `) or bracket of a word (`[`, `{`). A comment may end a line that goes on (`ls | # c`).
- P follows Python's rules, plus continuation after the same trailing operators (except `|`).
- Blocks use Python's indentation rules; continuation lines are exempt. After a line of nested headers, an indented block belongs to the innermost one and is indented past its column (see One-line blocks).

    echo a#b                  # prints a#b
    echo a # a comment
    ls |                      # continues on the next line
        wc -l
    echo "two
    lines"

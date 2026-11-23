# The language: reference

The exact rules of the language, for when [the tour](language.md) is not enough: how a statement is read, what each operator means, what a command's words become. The words used here are defined in the [glossary](glossary.md). The behaviour of each rule is pinned by the case files of `tests/cases/` and by the tests; the reasons of the choices are in `project/architecture/decisions.md`.

## Model

A xoxo program is a Python program with two additions:

- **Unix stages (U).** A command written in shell syntax (`cmd arg <input`) is an operand of an expression. Evaluating it runs the command; its value is a `Result`.
- **Operators that chain stages.** Some come from the shell (`|`, `|&`, `&&`, `||`), some are functional (`|>`, `<|`, `|$`). The Python side (P) also gets the placeholder `it`, arrow lambdas and one-line nested blocks.

Evaluation is eager and goes left to right, as in Python: a command runs when evaluation reaches it. The language waits for it immediately, unless the list ends with `&`.

Text is U:

- at the start of a top-level statement;
- after `$ `, and inside `$(…)`, `![…]`, `!(…)`, `${ … }`, `( … )` and `{ … }` groups;
- after `|`, `|&`, `|$ `, `&&`, `||`.

Text is P everywhere else, in particular after `@ `, inside `@(…)`, and after `|>`, `<|`.

### Design rules

- **Lexical modes.** Whether a character belongs to U or P is found by scanning the text left to right, tracking quotes and brackets. It never depends on runtime state (defined names, existing commands, aliases).
- **Sigils.** `$` introduces Unix and `@` introduces Python. `!` (in `![` and `!(`) asks for a process object: a `Result` or a `Job`. In P, `@` after an operand stays Python's matrix multiplication.
- **Open and delimited forms.** An open form (`$ `, `@ `, with a space) switches the mode and extends to the right as far as it can, so a line is typed left to right without closing anything. It is allowed only where an expression starts and nothing can follow it. A delimited form (`$(…)`, `![…]`, `!(…)`, `@(…)`) is used inside something else; its sigil is always written outside the brackets. Open forms never capture; `$(…)` captures stdout, and flags right after the opening bracket of `$(`, `![`, `!(` change what is captured.
- **No re-interpretation of values.** A value inserted into a command is never split on whitespace nor globbed. One value is one argument; a list is several.
- **Unix parts read like a Unix shell, Python parts read like Python.** `|`, `&`, `<`, `>` keep their shell meaning in U and their Python meaning in P. Where bash and xonsh differ, neither has priority: the better design is chosen case by case.
- **Visible wiring.** Where the stdin, stdout and stderr of a pipeline go, relative to the current destination, is decided by the operators around it and known from the text. The current destination itself is dynamically scoped, as in bash and with `contextlib.redirect_stdout`.
- **Python semantics.** Every construct is defined by the Python that runs it: `src/xoxo/runtime/semantics.py`.

## Statements and the default mode

A program is a sequence of statements separated by newlines or `;`.

### How a statement starts

The rows are tried in this order:

- `$ `: a U statement.
- `@ `: a P statement.
- `@name` (a decorator line, nothing after it) and `@.name` (the session object): P.
- `WORD = …`, `WORD += …` and the other assignments: a P assignment. `match = …` and `type = …` are assignments.
- A Python keyword (list below): P.
- A first word containing an unquoted `(` other than in `$(` or `@(`, or starting with `![`: P.
- Anything else: the **default mode** of the context.

**Calls at statement start.** The first word is lexed with U rules; when it contains a `(` that does not open `$(` or `@(`, the statement is P: `print(x)`, `os.chdir(d)`, `$PATH.append(p)`, `json.loads(s)["k"]`, `!(make)`. The same holds for a first word starting with `![` (`![-e make].err`). Elsewhere in a U word these are errors, so the rule gives a meaning to text that had none. A statement starting with `(` is a group, and one starting with `@(` is a command.

**Assignments.** A statement whose first whitespace-delimited word is followed by a standalone assignment operator (`=`, `+=`, `-=`, …) is a P assignment: `x = 5`, `$EDITOR = "vim"`, `d["k"] += 1`. Targets containing spaces (`a, b = …`, `x: int = …`) need `@ `.

**Keywords.** The list is fixed by xoxo, not taken from the running interpreter, so that the meaning of a script does not change with the Python version: `False` `None` `True` `and` `as` `assert` `async` `await` `break` `case` `class` `continue` `def` `del` `elif` `else` `except` `finally` `for` `from` `global` `if` `import` `in` `is` `lambda` `match` `nonlocal` `not` `or` `pass` `raise` `return` `try` `type` `while` `with` `yield`. A command with one of these names is run with `$ `. Outside the start of a statement, Python keywords mean nothing in U.

### The default mode

The default mode is **U at top level** and **P inside a block** (including function bodies). `$ ` and `@ ` are valid everywhere, so marked code can be moved in and out of blocks unchanged.

After `;`, the default mode of the next statement is the mode the previous statement started in, whatever made it so (sigil, keyword, assignment, call, default). The other rows still apply. So `@ x = 3; print(x)` and `import os; os.getcwd()` are P throughout, `ls; cd src` is U throughout, and in a block `$ make; echo done` runs two commands. At the start of a line, the default mode is the context's again.

    ls -la                     # top level: U by default
    @ x = compute()            # P, marked
    import json                # P, keyword
    for h in hosts:            # P, block keyword
        n = len(h)             #   P by default
        $ ssh @(h) uptime      #   U, marked

A U statement is a list (see Expressions). `$ L` as a statement is the same as `L` in U mode.

**Switching the top-level default.** A line containing only `@@` makes P the default for the following top-level statements; a line containing only `$$` restores U. The directive is allowed at top level only; blocks are always P by default. A Python-heavy script starts with `@@`. The interactive shell exposes the current default so the prompt can show it, and records it with each history entry.

### Decorators

A decorator line starts with `@` immediately followed by a name, and ends after the decorator expression, as in Python. The expression may itself start with `@.`: `@@.imp.functools.cache` is the decorator `@.imp.functools.cache` (`@@` alone on the first line of a file is still the default switch). `@name` followed by more text on the same line is an error: it is how xonsh writes its decorator aliases (`@thread cmd`, `@json curl …`), which xoxo does not have; the hint gives the xoxo form (a value pipe such as `curl … |> json.loads`, or nothing for `@thread` and `@unthread`, since capture behaviour is fixed). In U mode, a statement starting with `@(` is a command; decorators of the form `@(expr)` are only available where the default mode is P.

### Statements without effect

In P, an expression statement must have an effect: a call, `await`, `yield`, a U form, a value pipe, a string (docstring) or `...`. Anything else is a compile error with a hint. This catches shell text that is also valid Python, such as `make`, `ls -la` (`ls - la`) or `wc -l @(f)` (`wc - (l @ f)`) in a block. At the top level of the interactive shell, expression statements are displayed and the rule does not apply.

### One-line blocks

The colon of a compound statement header may be followed on the same line by simple statements separated by `;` (Python), or by another compound statement (as in Coconut), whose colon may again be followed the same way:

    with open(p) as fh: for line in fh: print(line.rstrip())
    def tidy(d): for f in Path(d).iterdir(): if f.name.endswith("~"): f.unlink()
    for f in files: if f.suffix == ".py": $ wc -l @(f)

Any compound header may stand there (`if`, `while`, `for`, `with`, `try`, `def`, `class`, `match` and the `async` forms), and a clause line may hold one after its own colon (`else: for f in fs: g(f)`). The statements after the last colon, separated by `;`, are all in the innermost block: `if a: if b: x(); y()` runs `y()` only when `b` holds.

A compound statement cannot follow `;` (`x(); if a: y()`), as in Python. Right after a colon or a `;`, a clause (`elif`, `else`, `except`, `finally`), `case` and a decorator are errors (`if a: else: y()`). Nothing follows the colon of `match` on its line: its `case` lines come in its indented block.

A line of nested headers means what it means with each header that follows a colon moved to a line of its own, at the column where it starts. Python's indentation rules then apply to the lines that follow: a clause lines up with its header, a statement at a header's column is in the block that holds that header, and the block of a line that ends with a colon is indented past the column of its innermost header, by any width, as in Python:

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

A column is counted from the start of the line, a tab to the next multiple of 8, as Python counts indentation. A clause at the column of no header is an error, and so is a clause at the column of a header that cannot take it (`with`, `def`, `class`, `match`, or a statement that has its `else` already).

The column of a header written after `@ ` is that of its keyword, and so is the column of a clause:

    @ if a: x()
      else: y()                # lines up with `if`

    @ if a: x()
    else: y()                  # error: `if` starts at column 2

**A clause on the same line** follows a simple statement of a line that has a header colon before it, and belongs to the innermost header of that line that can take it; headers that cannot are skipped, as in Coconut:

    if a: if b: x() else: y()             # else of `if b`
    if a: for f in fs: g(f) else: y()     # else of the loop
    if a: with lock: n += 1 else: n -= 1  # else of `if a`
    try: x() except OSError: y()

There `else` is a clause only when a colon follows it, so a conditional expression keeps its meaning (`if a: v = 1 if c else 2 else: v = 0`). A command takes the rest of its line, so no clause follows a U statement: write the command in `![…]` (`if a: ![make] else: print("no")`) or the clause on the next line. A word `else`, `elif`, `except` or `finally` (with or without a colon) in such a command is an error, so that a clause is never an argument by mistake.

## Expressions

### Grammar

    list      := expr ( ('&&' | '||') expr )*      # each expr starts with a U stage
    expr      := a Python expression, with one more level: chain
    chain     := stage ( vpipe stage )*            # left associative
    vpipe     := '|>' | '<|'                       # the next stage is P
               | '|$ '                             # the next stage is U
    stage     := pipeline                          # U
               | p_stage                           # P
               | '@ ' p_stage                      # P, as an operand of && / ||
    pipeline  := [ '!' ] element ( ('|' | '|&') element )*
    element   := command | group
    group     := '(' list ( ';' list )* ')' redirect*
               | '{' list ( ';' list )* '}' redirect*
    command   := env_assign* word ( word | redirect )*
    env_assign:= NAME '=' word
    p_stage   := a Python expression made of `|` (bitwise or) and tighter operators

A `list` starts in U. It appears as a U statement, after `$ `, and inside `$(…)`, `![…]`, `!(…)`, `${ … }` and groups. `&&` and `||` exist only in a list: in P text they are a syntax error, with a hint to use `and`/`or`. So `if found && size > limit:` is rejected instead of running the command `size` with its output redirected to a file named `limit`.

The mode of the first stage of a chain comes from the context. The mode of every other stage comes from the operator before it.

Precedence, tightest first:

1. inside a command: words and redirections;
2. inside a P stage: Python's arithmetic and bitwise operators;
3. `|` `|&` `|>` `|$` `<|`: one level, left associative;
4. Python's comparisons, `not`, `and`, `or`, conditional expression, lambda;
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
  - the `Result` of `p` with its status inverted, as in bash
- `NAME=v cmd`
  - `cmd` with `NAME` added to its environment
- `( L )` (U)
  - run `L` as a subshell
- `{ L }` (U)
  - run `L` in the current context

A P operand of `&&` or `||` is written `@ expr`: `make && @ notify("built")`. A `Result` is true when its exit status is 0.

Lexical details:

- `|$` is the operator only when followed by whitespace. `ls |$PAGER` is a pipe into the command named by `$PAGER`.
- `<|` is not valid in bash nor in Python, so it needs no rule.

Restrictions:

- A statement made only of `NAME=value` is an error (use `$NAME = …`), so that a Python assignment typed without spaces does not silently become an environment variable.
- A command whose first word starts with `$NAME=` is an error with the hint `NAME=value cmd`: it is xonsh's spelling of the environment prefix, and would otherwise run a command named after the value of `$NAME`.
- A pipeline that receives stdin twice (`x |$ a <| y`, `x |$ a < file`) is an error.
- A group is a whole pipeline: `( a; b ) | c` is an error.
- `<(`, `>(` and backquotes are reserved in U.

### Evaluation and wiring

Operands are evaluated left to right. `&&` and `||` short-circuit. The words of a command are expanded when evaluation reaches that command, so in `cd src && ls *.py` the glob is expanded after `cd` has run.

A pipeline is one job: its commands run concurrently, connected by pipes. Its words are expanded command by command, left to right. Whether a command is started before the words of the following commands are expanded is unspecified.

The **current destination** is where the stdout of commands goes by default. It is the terminal, except during the evaluation of a form that captures stdout (a capture buffer) and of a redirected group (`( L ) > file`). It is dynamically scoped: it also applies to commands run by functions called during that evaluation, and Python's `sys.stdout` follows it. It is fixed when a job is started, so a background job keeps the destination it started with.

For each pipeline the wiring is read from the text:

- stdin of the first command
  - the value on the left of `|$` or on the right of `<|`; otherwise inherited
- stdout of the last command
  - followed by `|>`: captured as text; otherwise the current destination
- stderr
  - inherited, unless `|&` or a capture flag

Redirections written in a command override this wiring for that command.

### Lists in command position

When the first word of a command is `@(expr)`, the value is converted like any other word: a string is the command name, a list of strings is the command and its first arguments (as in xonsh).

    build = ["make", "-j8"]
    @(build) clean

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
- `!(p)`
  - the current destination, unless flags; a `Job`: `p` is started and not waited for
- `$(L)`
  - captured; runs as a subshell; the captured text, a `str`, trailing newlines stripped
- `${ L }`
  - captured, in the current context; the same as `$(L)`

Each delimited form has one type: `$(…)` is a `str`, `![…]` a `Result`, `!(…)` a `Job`. So `L` must end in a U stage there; a list ending in P is an error whose hint moves the P part out (`$(ls) |> .splitlines()`). In `!(p)`, `p` is one pipeline of commands (no `&&`, `||`, group or value pipe), like a background statement.

`![L]` is the delimited form of `$ L`. Like `$(…)` it may hold several lists separated by `;` or newlines (`![-o make; make test]`): they run in turn, a capture covers all of them, and the value is the `Result` of the last. Where an open form is not allowed (an assignment value, inside brackets), `![L]` is used:

    if $ git diff --quiet: print("clean")
    ok = ![git diff --quiet]

`$(…)`, `![…]` and `$ ` cover the whole list, across `&&` and `||`:

    root = $(cd @(d) && git rev-parse --show-toplevel)    # cwd is unchanged afterwards
    ref  = $(git symbolic-ref -q --short HEAD || git rev-parse --short HEAD)

In `$(L)`, the captured text is everything written to the capture buffer while `L` is evaluated, by every command of the list. A value pipe applies to it from outside:

    files = $(ls) |> .splitlines()
    n = $(git rev-list --count HEAD) |> int

In a U word, `$(L)` gives the same value, converted to arguments, and `@(X)` is the value of `X`, converted the same way. `![…]` and `!(…)` are not words: a `Result` or a `Job` is not an argument.

### Background

`&` ends a statement like `;` does. The statement is then evaluated as a whole in the background and must end in a U stage. To keep the job as a value, use `!(p)`: `j = !(make)`, then `j.wait()` gives its `Result`. `&` inside `$(…)`, `![…]` or `!(…)` is an error.

A `Job` is not a `Result`: its truth value and the `Result` attributes (`.returncode`, `.out`, …) are errors whose hint is `.wait()` or `![…]`, so that no wait is hidden in an attribute access.

### Capture flags

A word made of `-` and letters, written right after the opening bracket of `$(`, `![` or `!(`, says which streams are captured. `o` is stdout and `e` stderr. A lowercase letter adds the stream to the form's default, an uppercase one removes it.

- `$(…)`: stdout by default
  - `$(-e L)`: stdout and stderr in one text, in the order written
  - `$(-eO L)`: stderr only
- `![…]` and `!(…)`: nothing by default
  - `-o`: stdout into `.out`; `-e`: stderr into `.err`; `-oe`: both, separately

A flag that changes nothing (`$(-o …)`, `![-O …]`), one that leaves `$(…)` with nothing to capture (`$(-O …)`) and any other letter are errors; the other letters are kept for later variants. A command name never starts with `-`, so the flag word takes nothing that works.

The behaviour of a form does not depend on the command: `![vim f]` and `!(fzf)` capture nothing, so interactive programs keep the terminal. A stream not captured goes to the current destination (stdout) or is inherited (stderr).

A capture covers what every command of the list writes to that stream: in `![-e a | b]` the stderr of `a` and `b` is captured, whereas `a | b 2> f` redirects only that of `b`.

Reading `.out` or `.err` of a `Result` that did not capture that stream is an error whose hint gives the flag (`![-o …]`); it is not `None`. A xonsh user who writes `![cmd].out` is told, rather than handed `None`.

    r = ![-oe make -j8]
    if not r: print(r.err)
    log = $(-e make -j8)
    n = ![-e make -j8].err.splitlines() |> len
    j = !(-o pytest -x)

### Subshells

A group `( L )` and `$(L)` run as a **subshell**, without a fork: the working directory, the environment variables and the directory stack are saved before and restored after. `exit` inside a subshell leaves the subshell with that status. Python state is not isolated: a P operand that mutates an object has a visible effect.

    (cd src && make)
    (cd build && cmake .. && make) > build.log

A group `{ L }` runs `L` in the **current context**, as bash's `{ L; }`: a `cd` or an assignment inside stays, and `exit` leaves the shell. It takes redirections like `( L )`: `{ make; make test; } > log`. `{` opens it only as a whole word at command position, followed by whitespace; it ends at the `}` that matches it, so the `;` before it is optional and the `}` may touch the last word (`{ a; b }`, `{ a; b; }`, `{ a; b}`). A `{` or `}` of a word inside is matched like any other (`{ echo {x} }`); escape or quote one that is alone (`{ echo \} }`). Lists inside are separated by `;` or newlines. As with `( L )`, a statement that starts with `{` where the default mode is P (a block) is Python, a dict or set display: write `$ { … }` there.

`${ L }` captures like `$(L)` but in the current context, as ksh93's and bash 5.3's `${ cmd; }`. It is told apart from `${NAME}` by the whitespace after `{`. It ends at the `}` that matches it, and the word around it goes on: `"${ pwd; }/x"`, `${ pwd}/x`, `${ ls }.splitlines()`. It takes no capture flags.

A deferred command is a function: `def deploy(): $ make && git push`.

## Words

### Parts

A word is a run of adjacent parts with no whitespace between them.

- bare text: literal
- `\c`: the character `c`, literal (`foo\ bar`, `\*`, `\$`, `\@`, `\;`). Backslash-newline joins lines.
- `$NAME`, `${NAME}`: the value of the environment variable as a string, one argument. An error if unset.
- `${NAME:-default}`: the value, or `default` when unset or empty
- `$?`: the exit status of the last command, as a string
- `$(L)`, `${ L }`: the value of the list `L`, converted to arguments. Captured text is one argument.
- `@(X)`: the value of the Python expression `X`, converted to arguments
- `*` `?` `[…]` `**`: glob
- `~`, `~user`: the home directory, at the start of a word and after an unquoted `=` (`NAME=~/x`, `--prefix=~/x`, as in xonsh). A `~name` that starts a word and names no user is an error (quote or escape the `~` to keep it); after an `=` it stays text, and so do bash's `~-`, `~+` and `~N`
- `{a,b}`, `{1..5}`, `{a..e}`: brace expansion; `{}` and `{x}` are literal
- strings: see Strings

`$` followed by anything else (whitespace, end of word) is an error: write `\$` or quote it. `$((` is an error too, in a word and in `"…"`: arithmetic is Python's (`@(n + 1)`), and `$(L)` is already a subshell, so a group right inside it is written with a blank, `$( (…) )`.

`@` is special only in `@(`. Elsewhere it is literal: `user@host`, `@scope/pkg`, `HEAD@{1}`, `curl -d @file` need no quoting.

`(` inside a word is an error, except in `$(`, `@(`, in a glob class (below), and in the first word of a statement, which it makes P.

**Brackets match.** In U text, every `(`, `)`, `[`, `]`, `{`, `}` that is not quoted, escaped, in a comment, in the default of `${NAME:-default}` or inside a glob class must be matched by one of its kind, properly nested (`[{]}` is an error), within its command: one still open at a `;`, `|`, `&&`, `||` or at the closer of the form around it is an error, and so is a closer that matches nothing (`echo }`, `echo a]`, `tr { [`: write `\}`, `'['`). A newline inside an open bracket continues the line, as a blank (`[ -f x` then `]` on the next line). Each form has its own brackets: `$(…)`, `@(…)` and `"…"` hide theirs from the word around them. Once matched, a bracket plays the role its context gives it: `(` opens a group or a form; `[` is a glob class, the command `[` and its last argument `]`, or opens `![`; `{` is a brace expansion, a literal pair (`{}`, `{x}`, `HEAD@{1}`, `{{ .Title }}`), a group `{ L }` or `${ L }`. A command name follows the same rule and needs nothing else: `{}` is a command name like any word.

A **glob class** is a `[` and the `]` that ends it in the same piece of bare text, as bash and the wcmatch library read it:

- `!` or `^` right after `[` negates it (`[^a]` is `[!a]`)
- a `]` right after `[`, `[!` or `[^` is a member (`[]a]`, `[!]a]`)
- `[:alpha:]` and the other POSIX classes (`alnum`, `alpha`, `ascii`, `blank`, `cntrl`, `digit`, `graph`, `lower`, `print`, `punct`, `space`, `upper`, `word`, `xdigit`) are members (`[[:alpha:]]`, `[[:alpha:][:digit:]_]`)
- a `/` is not a member, so `[a/b]` is no class
- its content is no bracket, so it may hold `(`, `)`, `{`, `}`, `[` (`*.[(]`, `*[[]*`); it holds no blank, quote, escape, `$`, `@(` or operator
- a class whose first member is `]` is an error where a `]` could also end something (directly in `![…]`, and in `$[…]` when it comes, or inside an open `[`): write the command in a group, `![{ ls []a] }]`

A word starting with `$[` (xonsh's uncaptured run) or `@$(` (xonsh's splitting capture) is an error whose hint gives the xoxo form (`cmd` or `$ cmd`; `@($(…).split())`). `@$(` inside a word (`user@$(hostname)`) stays a literal `@` followed by a substitution. A word starting with `![` or `!(` is an error except as the first word of a statement, which is then P: their values are not arguments.

A glob in command position is an error. `#` at the start of a word begins a comment.

`$NAME` is never split. A variable holding a command with arguments (`EDITOR="code -w"`) is used as `@(shlex.split($EDITOR)) file`.

### Strings

- `'…'`: literal: no escapes, no substitution
- `"…"`: `$NAME`, `${NAME}`, `$?`, `$(…)`, `${ … }`, `@(…)` are substituted. `\\`, `\"`, `\$`, `\@` and backslash-newline are escapes; any other backslash is kept literally, as in bash. Backquotes are literal.
- `'''…'''`, `"""…"""`: as the one-quote form; may contain newlines and the quote character

One-quote strings may also span lines. Single quotes stay literal as in bash because programs passed as arguments (`jq`, `awk`, `sed`, regexes) rely on it. Double quotes follow bash for the same reason: `"\bfoo"`, `"\d+"`, `"a\|b"` reach the program unchanged.

Inside `$(…)` and `@(…)` within double quotes, scanning starts afresh, so quotes nest: `"$(git log -1 --format="%h")"`.

For C escapes or Python string semantics (f-strings), use `@("…\n")` or `@(f"…")`.

### Expansion

For each word, when its command is reached, in this order:

1. brace expansion (on the source text);
2. tilde expansion;
3. `$NAME`, `$?`, `$(…)`, `@(…)` substitution. A list value produces one word per element, combined with the rest of the word like a brace expansion (`@(names).txt`);
4. globbing. Only glob characters written unquoted in the source are active; substituted values are matched literally. `*`, `?` and classes as in bash; `**` matches any number of directories, and descends into symbolic links to directories unless `config.globfollow = False` (bash does not since 4.3). Names starting with `.` are matched only by patterns starting with `.`, unless `config.dotglob` (bash's `dotglob`; `.` and `..` never). Matching is case-sensitive unless `config.nocaseglob` (bash's). A pattern with no match is an error, as with bash's `failglob`, except in a word with braces (below); `config.failglob = False` passes it unchanged, as bash does by default.

Results are never split or expanded again.

Brace expansion follows bash, as the `bracex` library implements it. An unquoted `{` and its matching unquoted `}` with at least one unquoted comma between them, at their own nesting level, give one word per alternative, left to right; alternatives may be empty and may nest: `f{,.bak}` gives `f f.bak`, `{a,b}{1,2}` gives `a1 a2 b1 b2`, `{a,b{c,d}}` gives `a bc bd`. Quotes, escapes, `$(…)`, `@(…)` and `${…}` hide the `{`, `,` and `}` inside them, and an alternative may hold them: `{a,"b c",$X}`. `{X..Y}` and `{X..Y..S}` are sequences of integers (`{5..1}`, `{1..10..2}`; a leading zero pads every number to the widest, `{01..10}`) or of single letters of the same case (`{a..e}`). An unmatched brace is an error: `\{a,b` gives `{a,b`. Any other pair of braces is literal (`{}`, `{x}`, `HEAD@{1}`) and the braces inside it still expand: `{x{a,b}}` gives `{xa} {xb}`. Where `bracex` differs from bash, xoxo follows `bracex` (a step of 0 counts as 1). A word whose braces would give more than 1000 words is an error.

Each word that brace expansion gives then goes through steps 2–4 on its own: `~` starts a word again (`{~,/tmp}/x`), and only the words that hold a glob are globbed. In a word without braces each glob needs a match, an `@(list)` alternative included. In a word with a brace expansion a glob with no match is dropped (`*.{py,md}` with `a.py` and no `.md` file gives `a.py`), and the word is an error only when none of its globs matches (`*.{zz,yy}`: "no match for '*.zz', '*.yy'"; a quoted or glob-free alternative does not count). With `config.failglob = False`, a glob with no match is passed as typed, as in bash and xonsh (`*.{py,md}` gives `a.py *.md`, in the order of the alternatives). A brace expansion is an error in command position (as a glob) and as a redirection target (a target is one word); in the value of `NAME=value` before a command it is literal, as in bash.

### Redirections

- `< word`: stdin from a file
- `<<< word`: stdin from the string, followed by a newline
- `> word`, `>> word`: stdout to a file (truncate, append)
- `2> word`, `2>> word`: stderr to a file
- `&> word`, `&>> word`: stdout and stderr to a file
- `2>&1`, `1>&2`, `>&2`: merge one stream into the other; written without spaces

Every redirection operator has a target, which must expand to exactly one string. There are no heredocs: use a triple-quoted string with `<<<`, or `<|`.

xonsh's named redirections are errors whose hint gives the bash spelling: a word that is exactly `o`, `e`, `a`, `out`, `err` or `all` directly followed by `>` or `>>` (`cmd e> f` becomes `cmd 2> f`), and the words made of two of these names around `>` or `>&` (`e>o`, `err>out`, `o>&e` become `2>&1`, `1>&2`). Bash reads `e> f` as the argument `e` with stdout into `f`; nobody writes that on purpose, and `echo e >f` or `echo 'e'>f` still say it.

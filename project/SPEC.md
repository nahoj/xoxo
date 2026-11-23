# xoxo language specification (being emptied, T24.7)

§1–§5 are now `docs/language_reference.md`; the references to them below point to its sections. §6 onwards are still here until T24.7b and T24.7c move them.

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

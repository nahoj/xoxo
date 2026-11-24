# xoxo language specification (being emptied, T24.7)

§1–§10 are now `docs/language_reference.md`; the references to them below point to its sections. §11 onwards are still here until T24.7c moves them.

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

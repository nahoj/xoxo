# Built-in Unix commands

Commands that are defined by xoxo in Unix code. This includes commands inherited from Xonsh's backend.

The code is `src/xoxo/interpreter/builtins/` (xoxo's) and `src/xoxo/runtime/xonsh_builtins.py` (Xonsh's, kept or wrapped).

A builtin in xoxo is an entry of Xonsh's alias table, so it is a command like any other (`$ cd d`, `cd d`, and `command NAME` runs it as itself).

A known bash option that asks for what xoxo already does is accepted and does nothing (`set -e`).

## The list

### `alias`

Like [the bash builtin](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html#index-alias), with xoxo's reading of the text ([language reference](language/reference.md#aliases)): `alias NAME=TEXT…` is `aliases[NAME] = TEXT`, a string alias that is xoxo U text compiled at once. A bad text prints its error (named `<alias NAME>`), the other arguments are still defined, and the status is 1. `alias` and `alias -p` print every alias that is not a builtin, sorted, as `alias NAME='TEXT'` lines that `source-xoxo` reads back (a function alias is a comment line); `alias NAME…` prints those, and `alias: NAME: not found` (status 1) for the others. A name is any file name: not empty, no `/`. Other options are status 2. A trailing blank in the text makes the next word an alias too, as in bash.

```xoxo
alias ll='ls -la'         # defines it
alias ll                  # prints alias ll='ls -la'
alias nope                # alias: nope: not found, status 1
```

### `bg`

xoxo's, replacing Xonsh's (https://xon.sh/aliases.html#bg): bash's line `[1]+ cmd &`; `%N`, `%+`, `%%`, `%-` are accepted. On a job that runs already, as one that is threads always does: `bg: job 1 already in background`, status 0.

```xoxo
bg %1                     # resumes the stopped job 1 in the background
```

### `cd`

Wrapper around [the Xonsh builtin](https://xon.sh/aliases.html#cd).

`cd -` prints the directory, as bash; before any `cd` it says `cd: OLDPWD not set` with status 1 (Xonsh stays in place).

`$PWD` follows the real directory: after a bare `os.chdir` (a Python statement, a function alias), xoxo sets it from the real one when it reads `$PWD` (a word, or Python code reading `$NAME`), before it starts a command, at the next prompt, and in `cd`, `pushd`, `popd` and `dirs`, unless it already names the same directory (it keeps its symlinks). `on_chdir` is not fired for that. So an assignment of another directory does not last: `$PWD = "/x"` then `echo $PWD` prints the real directory (bash prints `/x` until the next `cd`).

*(to be split out of xoxo's core)* `cd \NAME…` goes up to the ancestor of `$PWD` that the names lead to, from the parent up (`cd \src\me` or `cd \\src\\me\\` from `/home/me/src/app` is `cd ../..`), the root named `/` (`\\src\\me\\home\\/`); other names are an error (status 1), and a directory with the literal name wins.

```xoxo
cd /tmp; cd /; cd -       # the last one prints /tmp
cd /nosuch                # an error, status 1
cd \src\me                # from /home/me/src/app: /home/me
```

`$AUTO_PUSHD`: when True, each `cd` pushes the old directory on [the stack](https://xon.sh/aliases.html#directory-stack).

`$CDPATH`: a list of roots for a relative name (`cd proj` is `~/src/proj` with `$CDPATH = [p"~/src"]`).
- The current directory comes first, then each root in order (zsh's order, not bash's: bash tries `$CDPATH` first, so `./x` forces the local one)
- `~`, `$VAR` and globs are expanded in each root. Not used for `/…`, `./…`, `../…`, nor for `cd -`.

### `command`

Like [the bash builtin](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html#index-command). `command NAME ARGS…` runs NAME with no alias in the way: a builtin as itself, else the file found in `$PATH`; with no builtin and no file it is "command not found", naming NAME.

`command -v NAME…` prints how each name runs (the builtin's name, the file's path, `alias NAME='…'`) and `command -V NAME…` says it in words, as bash does; the status is 0 when a name was found.

`-p` and the other options are errors (status 2).

```xoxo
command -v cd ls          # cd, then ls's path (or `alias ls='…'`)
command -V cd             # cd is a shell builtin
command ls                # runs ls itself, whatever alias `ls` is
```

### `dirs`

[Xonsh builtin](https://xon.sh/aliases.html#dirs).

```xoxo
pushd /tmp; dirs          # prints /tmp and the previous directory
```

### `disown`

xoxo's, replacing Xonsh's (https://xon.sh/aliases.html#disown): `disown [JOB…]`, each job named as for `fg`, none for the current one. `jobs` no longer lists the job, its end is not reported and a hang-up of the shell does not signal it. No option is supported (status 2).

It prints a warning for a stopped job, with the `kill` that continues it, and for a [job that is threads](language/reference.md#background): leaving xoxo still waits for that one.

```xoxo
sleep 30 &
disown %1                 # the shell forgets job 1
disown %9                 # disown: %9: no such job, status 1
```

### `EOF`

[Xonsh builtin](https://xon.sh/aliases.html#exit-quit-eof), same as exit.

### `exec`, `xexec`

[Xonsh builtin](https://xon.sh/aliases.html#exec-and-xexec). `exec echo hi` replaces the shell; `exec(…)` with a parenthesis is a Python call.

### `exit`

[Xonsh builtin](https://xon.sh/aliases.html#exit-quit-eof). `exit 3` ends with status 3. `exit(3)` and `quit(3)`, with parentheses, are Python's (`exit()` gives 0); `exit("message")` prints it on stderr and gives 1. As a stage of a pipeline or before `&`, `exit` ends only that.

```xoxo
exit 3                    # the shell ends with status 3
exit                      # with the status of the last command
```

### `fg`

xoxo's, replacing Xonsh's (https://xon.sh/aliases.html#fg): it prints the command, gives the job's status (130 after ^C, 148 if stopped again); `fg: %9: no such job`. A [job that is threads](language/reference.md#background) has no process to continue: `fg` waits for it, and ^Z or a second ^C leave it running.

```xoxo
fg %1                     # prints the job's command and waits for it
fg %9                     # fg: %9: no such job
```

### `grep`, `egrep`, `fgrep`

*(provisional)* [Aliased by Xonsh](https://xon.sh/aliases.html#grep) to `grep/egrep/fgrep --color=auto`.

### `help`

xoxo's. `help NAME` prints what NAME runs, one line per definition in the words of bash's `type -a` (an alias, a builtin, a function alias, a file of the `$PATH`), then the documentation of the first: an alias's target, a function's docstring, a builtin's section of this page (then its parser's usage, else its docstring), a program's `man` page, else its `--help` (stdin from `/dev/null`) through `$PAGER` (`less` by default). A name that runs nothing, or an alias's target that does, is an error (status 1). `help(obj)` with a parenthesis is Python's help on an object. `help NAME | cmd`, `help NAME > f` and `$(help NAME)` work.

```xoxo
help ll                   # ll is aliased to `ls -la', then ls's lines and `man ls`
help cd                   # cd is a shell builtin, then its section of this page
help(len)                 # Python's
help ls | grep sort       # the lines about sorting
```

### `jobs`

xoxo's, replacing Xonsh's (https://xon.sh/aliases.html#id3): one bash line per job, `[1]+  Stopped                 sleep 30`, oldest first, with the command's redirections.

```xoxo
sleep 30 &
jobs                      # [1]+  Running                 sleep 30 &
```

### `ls`

*(provisional)* [Aliased by Xonsh](https://xon.sh/aliases.html#ls) on some systems.

### `popd`, `pushd`

[Xonsh builtins](https://xon.sh/aliases.html#popd).

### `quit`

[Xonsh builtin](https://xon.sh/aliases.html#exit-quit-eof), same as `exit`.

### `set`

`set -o NAME` is `shopt -s NAME` and `set +o NAME` is `shopt -u NAME` (same errors, `set:` for `shopt:`). `set -o` alone lists as `shopt` does; `set +o` alone prints `set -o NAME` or `set +o NAME` lines. `set -x` and `set +x` are `trace on` and `trace off` without a file ([`trace`](#trace)). Letters combine (`set -xo dotglob`). `-e`, `-u`, `-o errexit` and `-o nounset` do nothing, so `set -euo pipefail` runs; `+e`, `+u` and the `+o` forms are errors (status 2) that say why. Any other option is status 2; `set` alone prints the usage. bash's `set NAME…` (the positional parameters) is not implemented.

```xoxo
set -o dotglob       # shopt -s dotglob
set +o dotglob
set -x               # trace the next lines
set +x
```

### `shopt`

*(provisional)* Read and write boolean xoxo `config` fields, with bash's flags: `shopt` lists them (`name<TAB>on`), `-s NAME…` and `-u NAME…` set and unset, `-q NAME…` gives a status (0 when all are on), `-p` prints `shopt -s NAME` lines. An unknown name has status 1, an unknown flag status 2.

```xoxo
shopt -u failglob        # config.failglob = False
shopt -s jedi carapace
shopt                    # every one, `on` or `off`
shopt -q highlight       # no output; status 0 when on
shopt -p                 # `shopt -s …` lines, for an rc file
```

All of them take effect at once.

### `showcmd`

[Xonsh builtin](https://xon.sh/aliases.html#showcmd). It prints the words the command receives, so it is a way to see what a glob or `$VAR` became.

```xoxo
showcmd echo *.py "a b" $HOME     # ['echo', 'a.py', 'b.py', 'a b', '/home/me']
```

### `source`

Execute the contents of shell files in a supported language in the current context.

`source FILES` detects the language of the given files and executes them using a specialized `source-*` command. xoxo, Xonsh, or Python code is executed natively, whereas other shell languages go through `source-foreign`.

Each file's language is detected using its extension, or, if ambiguous, its `#!` line. Files whose `#!` line names `osh` are treated as bash. Files whose type is not detected are executed as xoxo.

All files in a `source FILES` command must be in the same language, or nothing runs.

As a stage of a pipeline or before `&`, `source` and every `source-*` command run in a [subshell](language/reference.md#subshells): the output is piped, and nothing the files set is left.

The output of the executed code is shown.

Contrary to bash and Xonsh, `source` does not accept arguments for the scripts being executed, nor bare code to execute, as arguments.

```xoxo
source ~/.config/xoxo/aliases.xo      # xoxo
source env.sh                         # bash: its variables and aliases come back
source .venv/bin/activate.xsh         # Xonsh
```

### `source-foreign`, `source-bash`, `source-sh`, `source-zsh`

[Xonsh builtins](https://xon.sh/aliases.html#source-foreign) that execute shell files or bare code with another interpreter, then extract its environment and aliases back into the current environment.

Note: These commands don't show the output of executed code by default. It can be enabled with `--show-output`.

```xoxo
source-bash ~/.profile.d/paths.sh
source-bash --show-output setup.sh    # also prints what it printed
```

### `source-xonsh`

Alias for [Xonsh's `source` builtin](https://xon.sh/aliases.html#source). It executes Xonsh (or Python) code in the current context.

Note: This command interprets arguments either as files to execute, or as arguments for the executed files, depending on whether the arguments match existing files.

### `source-xoxo`

Execute the contents of xoxo files in the current context. `source-xoxo FILES` executes the given files in order; the first that fails stops the others. `__file__` is the file while it runs, so a function that needs it later reads it into a name first (`HERE = __file__ |> os.path.dirname`).

```xoxo
source-xoxo a.xo b.xo     # b.xo does not run if a.xo fails
```

### `trace`

[Xonsh builtin](https://xon.sh/aliases.html#trace). `trace on` and `trace off` without a file, and `set -x` and `set +x` (bash's `set -o xtrace`), print each line, as `NAME:LINE:text` on standard error, from the next one on:

- in a script file or a sourced file: the lines of that file;
- at the prompt, in `xoxo -c` and in a script on standard input: the lines of everything typed or given there, functions defined before included, until `set +x` (also when `set -x` ran in a subshell). Files and aliases are not traced.

```xoxo
set -x
echo hi              # <xoxo-2>:1:echo hi
set +x
```

### `unalias`

`unalias NAME…` removes each alias. An unknown name is `unalias: NAME: not found`, a builtin (`cd`, `source`, …) is `unalias: NAME: a builtin` (`del aliases["cd"]` still works in Python), both status 1 with the other names still removed. `-a` and other options are status 2: `-a` would remove the builtins, which are entries of the same table.

```xoxo
unalias ll                # removes it
unalias cd                # unalias: cd: a builtin, status 1
```

### `which`

Xonsh builtin (no doc). It knows aliases, but for a builtin it prints the Python object (`xonsh.aliases.FuncAlias({'name': 'cd', …})`); `command -v NAME` is the readable answer.

```xoxo
which ls                  # ls --color=auto -v, when ls is an alias
```

### `xcontext`

*(provisional)* [Xonsh builtin](https://xon.sh/aliases.html#xcontext). Prints how the Xonsh runtime was launched (which is not how xoxo was).

### `xontrib`

*(untested, may be removed)* [Xonsh builtin](https://xon.sh/xontrib.html). Loads Xonsh extensions, written for Xonsh's shell (prompt, key bindings, events).

### `xpython`, `xpip`

[Xonsh builtins](https://xon.sh/aliases.html#xpip). The Python interpreter xoxo runs on, and its `pip`.


## Non-builtins

Commands that are built into bash that xoxo runs from the `$PATH` (unless they are redefined). See `man <command>` for each.

- [\[](https://man.archlinux.org/man/test.1)
- [echo](https://man.archlinux.org/man/echo.1)
- [false](https://man.archlinux.org/man/false.1)
- [kill](https://man.archlinux.org/man/kill.1) - takes process ids only: `kill %1` fails. `os.kill(pid, signal.SIGTERM)` sends a signal; a job's pid is `j.pid` (`kill @(j.pid)`).
- [printf](https://man.archlinux.org/man/printf.1)
- [pwd](https://man.archlinux.org/man/pwd.1) - prints the physical directory by default, where bash's prints the logical one: in a symlinked directory `pwd` gives the target, `pwd -L` and `$PWD` the link.
- [test](https://man.archlinux.org/man/test.1)
- [time](https://man.archlinux.org/man/time.1)
- [true](https://man.archlinux.org/man/true.1)


## Bash/Zsh builtins absent from xoxo

See [Differences from Bash and Zsh](language/differences_from_bash_and_zsh.md) for details.

- `.` - use `source FILE`.
- `:` - use `true` (`/usr/bin/true`)
- `bind` - The keys are prompt_toolkit's: see [keys.md](keys.md).
- `break`, `continue`, `return` - not commands, Python statements: they work inside a `for`, `while` or `def`.
- `builtin` - `command NAME` runs NAME with no alias in the way, a builtin as itself.
- `caller`, `enable`, `suspend`
- `compgen`, `complete`, `compopt` - For completion in xoxo, see [interactive.md](interactive.md).
- `declare`, `typeset` - Write a variable as `a = 1`; `$NAME = …` for the environment.
- `eval`
- `export`, `local` - Not commands: `export X` and `local -x X` are statements ([reference](language/reference.md#export-and-local--x)), and `export X=word` an operand of `&&` and `||`; in a pipeline they are not found.
- `fc` - The history is prompt_toolkit's, or atuin's: see [interactive.md](interactive.md).
- `function` - `def name(): $ cmd`.
- `getopts` - In a script, `sys.argv` and `argparse`.
- `hash`
- `history` - The history is prompt_toolkit's, Up and ^R.
- `let` - Write `n = n + 1`.
- `logout` - Use `exit`.
- `mapfile`, `readarray` - `lines = $(cmd).splitlines()`.
- `read` - `x = input("? ")`, or `x = $(cmd)` for a command's output.
- `readonly`
- `shift` - `sys.argv` is a list: `del sys.argv[1]`.
- `times` - `os.times()` gives the times.
- `trap` - `signal.signal(…)` sets a handler.
- `type` - `which NAME` says what a name runs; `command -v NAME` says it in bash's words. `type ls` alone would start a Python type alias.
- `ulimit` - `resource.setrlimit(…)` sets a limit.
- `umask` - `os.umask(0o22)` sets it and gives back the old value.
- `unset` - `del $NAME`.
- `until` - `while not $ cmd: …`.
- `wait` - `job = !(cmd)` starts a command, `job.wait()` waits for it.


## Xonsh builtins absent from xoxo

See [Differences from Xonsh](language/differences_from_xonsh.g.md) for details.

- `@...` command decorators, for now
- `completer`
- `history`
- `source-cmd`
- `timeit`
- `xonfig`
- `xreset`
- `xxonsh`

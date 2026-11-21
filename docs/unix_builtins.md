# Unix builtins in xoxo

Every bash builtin (and the few keywords that look like one), A to Z, and what xoxo does
with it. Checked on 2026-11-21 with `xoxo -c`, `command -V` and short scripts, on xoxo
0.1.0 over xonsh 0.25.0. The rules behind it are in [SPEC.md](../SPEC.md) section 13;
the code is `src/xoxo/runtime/xonsh_builtins.py`.

A builtin in xoxo is an entry of xonsh's alias table, so it is a command like any other
(`$ cd d`, `cd d`, and `command NAME` runs it as itself). Four cases:


### **xonsh's**: xoxo keeps xonsh's alias. The text is the link to xonsh's page.

### **xoxo's**: xoxo wrote it, or replaced or wrapped xonsh's. The text says how it differs.

### **a file**: no builtin; the program found in `$PATH` runs. Its behaviour is the
  system's, not bash's.

### **not available**: `xoxo: NAME: command not found`, status 127, with a `hint:` line
  when there is one. Most of them have a Python form, given here.

## The list

### `.`

not available. Use `source FILE`.

### `:`

not available. `true` is a file (`/usr/bin/true`); in Python, `pass`.

### `[`, `test`

a file (`/usr/bin/[`, `/usr/bin/test`): the system's `test`, not bash's.

### `[[`

not available. Hint: `test -f x` or `[ -f x ]`; comparisons are Python's.

### `alias`

not available. Hint: `aliases["name"] = "cmd args"`.

### `bg`

xoxo's, replacing xonsh's (https://xon.sh/aliases.html#bg): bash's line
    `[1]+ cmd &`; `%N`, `%+`, `%%`, `%-` are accepted.

### `bind`

not available. The keys are prompt_toolkit's: see [keys.md](keys.md).

### `break`, `continue`, `return`

not commands, Python statements: they work inside a `for`, `while` or `def`.

### `builtin`

not available. `command NAME` runs NAME with no alias in the way, a builtin as itself.

### `caller`, `enable`, `help`, `suspend`

not available.

### `cd`

xonsh's, wrapped (https://xon.sh/aliases.html#cd). `cd -` prints the directory, as bash;
    before any `cd` it says `cd: OLDPWD not set` with status 1 (xonsh stays in place).
    `$CDPATH`, `$AUTO_PUSHD` and the other settings are xonsh's.

### `command`

xoxo's, new (xonsh has none). `command NAME ARGS…`, `command -v NAME…`, `-V`;
    `-p` is an error. SPEC section 13.

### `compgen`, `complete`, `compopt`

not available. Completion is xoxo's own: see [interactive.md](interactive.md).

### `declare`, `local`, `typeset`

not available. Hint: a variable is Python's, `a = 1`; `$NAME = …` for the environment.

### `dirs`

xonsh's. See https://xon.sh/aliases.html#dirs.

### `disown`

xonsh's. See https://xon.sh/aliases.html#disown. It takes a plain number: `disown 1`
    works, `disown %1` is an error (`fg` and `bg` accept `%1`).

### `echo`, `printf`, `false`, `true`

a file (`/usr/bin/echo`, …), not bash's builtin.

### `eval`

not available.

### `exec`

xonsh's. See https://xon.sh/aliases.html#exec-and-xexec. `exec echo hi` replaces the
    shell; `exec(…)` with a parenthesis is Python's.

### `exit`

xonsh's. See https://xon.sh/aliases.html#exit-quit-eof. `exit 3` ends with status 3.

### `export`

not available. Hint: `$NAME = "value"`, or `NAME=value cmd` for one command.

### `fc`

not available. The history is prompt_toolkit's, or atuin's: see
    [interactive.md](interactive.md).

### `fg`

xoxo's, replacing xonsh's (https://xon.sh/aliases.html#fg): prints the command, gives
    the job's status (130 after ^C, 148 if stopped again); `fg: %9: no such job`.

### `function`

not available. Hint: `def name(): $ cmd`.

### `getopts`

not available. In a script, `sys.argv` and `argparse`.

### `hash`

not available.

### `history`

removed from xonsh's table. Hint: the history is prompt_toolkit's, Up and ^R.

### `jobs`

xoxo's, replacing xonsh's (https://xon.sh/aliases.html#id3): one bash line per job,
    `[1]+  Stopped                 sleep 30`, oldest first.

### `kill`

a file (`/usr/bin/kill`). It takes process ids only: `kill %1` fails.
    `os.kill(pid, signal.SIGTERM)` is Python's.

### `let`

not available. Arithmetic is Python's: `n = n + 1`.

### `logout`

not available. Use `exit`.

### `mapfile`, `readarray`

not available. `lines = $(cmd).splitlines()`.

### `popd`, `pushd`

xonsh's. See https://xon.sh/aliases.html#popd and https://xon.sh/aliases.html#pushd.

### `pwd`

a file (`/usr/bin/pwd`). It prints the physical directory by default, where bash's
    prints the logical one: in a symlinked directory `pwd` gives the target, `pwd -L` and
    `$PWD` the link.

### `read`

not available. `x = input("? ")`, or `x = $(cmd)` for a command's output.

### `readonly`

not available.

### `set`

not available. Hint: a script already stops at a failed command (SPEC section 9.2).
    bash's `set -o` options will be `shopt` names.

### `shift`

not available. `sys.argv` is a list: `del sys.argv[1]`.

### `shopt`

Read and write boolean xoxo config fields.

    shopt -u failglob        # config.failglob = False
    shopt -s jedi carapace
    shopt                    # every one, `on` or `off`
    shopt -q highlight       # no output; status 0 when on
    shopt -p                 # `shopt -s …` lines, for an rc file

All of them take effect at once, except `atuin`: the prompt reads it once when it
starts, so `shopt` sets it in `rc.xo` only and refuses it later (status 1).

### `source`

xoxo's, replacing xonsh's (https://xon.sh/aliases.html#source): runs FILE in the
    language of its extension, else of its `#!` line. `source-xoxo` runs a xoxo file;
    `source-xonsh` keeps xonsh's meaning; `source-bash`, `source-zsh` and `source-sh` are
    xonsh's (https://xon.sh/aliases.html#source-foreign).

### `time`

a file (`/usr/bin/time`), not bash's keyword. `timeit` is xonsh's (see below).

### `times`

not available. `os.times()` is Python's.

### `trap`

not available. `signal.signal(…)` is Python's.

### `type`

not available. Hint: `which NAME` says what a name runs; `command -v NAME` says it in
    bash's words. `type ls` alone would start a Python type alias.

### `ulimit`

not available. `resource.setrlimit(…)` is Python's.

### `umask`

not available. `os.umask(0o22)` is Python's, and gives back the old value.

### `unalias`

not available. `del aliases["name"]`.

### `unset`

not available. Hint: `del $NAME`.

### `until`

not available. Hint: `while not $ cmd: …`.

### `wait`

not available. `job = !(cmd)` starts a command, `job.wait()` waits for it.

## xonsh names that bash has not

These are in xoxo's alias table because they are in xonsh's. A *Python name* is one that
xonsh links into `builtins`: usable anywhere, not offered by completion.

### `completer`

xonsh's, no page. See [below](#reachable-and-useless-open).

### `egrep`, `fgrep`, `grep`, `ls`

xonsh's default string aliases: `grep --color=auto`, `ls --color=auto -v`.
    See https://xon.sh/aliases.html#grep and https://xon.sh/aliases.html#ls.

### `EOF`, `quit`

xonsh's, the same as `exit`. See https://xon.sh/aliases.html#exit-quit-eof.

### `showcmd`

xonsh's. See https://xon.sh/aliases.html#showcmd. Gives the words the command
    receives, so it is a way to see what a glob or `$VAR` became. Its help text says "that
    xonsh would run".

### `source-cmd`

xonsh's, no page. For `cmd.exe` batch files.

### `timeit`

xonsh's. See https://xon.sh/aliases.html#timeit. The string it times is xonsh syntax,
    not xoxo's: `timeit "echo hi"` runs it as xonsh does.

### `trace`

xonsh's. See https://xon.sh/aliases.html#trace.

### `which`

xonsh's, no page. It knows aliases, but for a builtin it prints the Python object
    (`xonsh.aliases.FuncAlias({'name': 'cd', …})`); `command -v NAME` is the readable
    answer.

### `xcontext`, `xonfig`, `xontrib`, `xpip`, `xpython`, `xreset`, `xxonsh`

xonsh's. See https://xon.sh/aliases.html#xcontext, #xonfig, #xontrib, #xpip,
    #xpython, #xreset and #xxonsh (same page). Which of them should stay is the next
    section.

## What should not be reachable

Everything above is reachable today. The decision is to remove from the alias table (as
`history` and the `@` decorators were) or to keep. It is not made: none of this has a
decision number in `ARCHITECTURE.md` section 17 yet. What is checked is said; what is not
is said too.

### Breaks the session [open]:

### `xreset`

xonsh's `xreset` empties the session's namespace (`XSH.ctx.clear()`), and in xoxo
    that namespace holds xoxo's own handle, `__xoxo__`. Checked: after `xreset`, the next
    command line fails with `NameError: name '__xoxo__' is not defined`, and so does
    every line after it. Proposal: remove it.

`__xonsh__.ctx.clear()` does the same, and `__xonsh__` is documented as usable
    (`__xonsh__.env.swap(…)`, [differences_from_xonsh.md](differences_from_xonsh.md)). It
    cannot be told apart from a legitimate use: say it is unsupported, do not remove it.

### Reachable and useless [open]:

None of these breaks anything. They describe or configure xonsh, which xoxo does not run.
Proposal: remove them all, except what the second bullet says.

### `completer`

adds, removes and lists xonsh completers; xoxo's completion uses none of them
    (nothing in `src/xoxo/completion` reads xonsh's), so `completer add` changes nothing.

### `source-cmd`

`cmd.exe` batch files, the Windows part of xonsh. Not tested; harmless.

### `trace`

traces xonsh code as it runs. Not tested on a `.xo` file. A candidate to remove, with
    less certainty than the others.

### `xcontext`

prints how xonsh was launched; its `xxonsh` line is wrong in xoxo (below).

### `xonfig`

`wizard`, `web`, `styles` and `colors` configure xonsh, and write xonsh's rc, which
    xoxo does not read ([interactive.md](interactive.md)). `xonfig info` describes xonsh
    (`shell type: best`, `history backend: json`), which is misleading here.

### `xontrib`

loads xonsh extensions, written for xonsh's shell (prompt, key bindings, events).
    Only `coreutils` is listed. Checked: `xontrib load coreutils` works, and replaces
    `cat`, `echo`, `pwd`, `tee`, `tty`, `ulimit`, `umask`, `uname`, `uptime`, `yes` with
    Python aliases, silently: `command -V echo` then says "a shell builtin". Others not
    tried. Proposal: remove, or keep only for `coreutils` if the PO wants Python `umask` and
    `ulimit`.

### `xxonsh`

xonsh builds it from `sys.argv[0]`, so in xoxo it starts xoxo: `xxonsh --version`
    prints `xoxo 0.1.0`. A name that lies. Proposal: remove, or point it at `xonsh`.

### Python names [open]:

### `events`

xonsh's event registry. Only what xonsh's runtime fires reaches a handler:
    `on_chdir`, `on_envvar_*`, imports. Checked in a script: `on_precommand`,
    `on_postcommand`, `on_command_not_found` and `on_exit` never ran. A handler on one
    of the shell events (`on_pre_prompt`, …) is silently dead: `src/xoxo` fires none.
    Proposal: keep the name, document the short list that works.

### `execx`, `evalx`, `compilex`

run a string as xonsh syntax, not xoxo's (`execx("echo hi")` works as xonsh reads
    it). Nothing in `src/xoxo` uses them. Not checked: whether xonsh's own modules
    (xontribs) need them in `builtins`. Proposal: remove if not, else leave.

### `XonshError`, `XonshCalledProcessError`

xonsh's exceptions. xoxo raises `CommandError`. Harmless; left.

### `__xonsh__`, `aliases`, `default_aliases`, `print_color`, `printx`

kept. `aliases` is the way to define an alias; `__xonsh__` is the escape hatch above;
    `print_color` and `printx` are plain output.

### Kept, with a rough edge [open]:

### `disown`

`disown %1` fails where `fg %1` and `bg %1` work: xonsh's takes numbers only. Not a
    removal; a small replacement like `fg`'s would make the three agree.

### `which`

prints a Python object for a builtin (above). Not a removal; `command -v` is the
    readable form.

### `EOF`, `quit`

`EOF` is a command that ends the shell, xonsh's way to answer ^D. Harmless, odd.

### `showcmd`, `timeit`

useful as they are; `showcmd`'s help text and `timeit`'s xonsh-syntax string are the
    only mismatch.

### `xpip`, `xpython`

the interpreter xoxo runs on, and its `pip`. Meaningful.

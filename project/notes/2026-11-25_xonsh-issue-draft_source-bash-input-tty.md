**Title:** Aliases from `source-bash` with `;` or `$(`, and bash functions, get no stdin and print stderr after `/dev/tty` output

## xonsh version

xonsh 0.25.0, Python 3.14, Linux. Same code on `main` (`xonsh/foreign_shells.py`).

## Current behavior

`source-bash` stores an alias containing `;`, `` ` `` or `$(` as a `ForeignShellExecAlias`, and a bash function as a `ForeignShellFunctionAlias`. Both are callable aliases, so they run in a thread, with `subprocess.check_call(cmd, stdout=stdout, stderr=stderr)`. As a result:

1. **No stdin.** `stdin` is not passed to the foreign shell, so piped input does not reach it.
2. **stderr arrives late.** In an interactive session, stdout and stderr go through xonsh's pipes and threads, while a program that writes to `/dev/tty` reaches the terminal at once. Its stderr then appears after later terminal output.

This bit me with `sudo`, which writes its password prompt to `/dev/tty` and its errors to stderr. With `alias vup='vpn-script down; vpn-script up'` in a bash rc loaded via `source-bash`, a wrong password looks like this:

```
[sudo] password for me:
[sudo] password for me: Sorry, try again.
```

The error belongs to the first prompt but is printed after the second one.

## Expected behavior

The same as bash, and the same as a non-callable alias in xonsh: the command gets the pipeline's stdin, and its stdout and stderr go to the terminal directly, in order.

## Steps to reproduce

`a.sh`:

```bash
alias k='echo a; cat'
f() { read x; echo "f: $@ [$x]"; }
alias t='echo err >&2; echo TTY >/dev/tty; echo err2 >&2; echo TTY2 >/dev/tty'
```

stdin (also with `xonsh -c`):

```xsh
source-bash --suppress-skip-message a.sh
echo b | k      # prints "a", not "a" then "b"
echo in | f z   # prints "f: z []", not "f: z [in]"
```

Order (interactive `xonsh --no-rc -i`, after the same `source-bash`):

```
@ t
TTY
TTY2
err
err2
```

In bash, the order is `err`, `TTY`, `err2`, `TTY2`.

`xonsh -c` also shows `bash: cannot set terminal process group … Inappropriate ioctl for device` / `no job control in this shell` for each call: that comes from the `-i` passed to the foreign shell while xonsh is not interactive.

## Possible fixes

- (a) Pass `stdin` through in `ForeignShellBaseAlias.__call__` (fixes 1 only).
- (b) Do not run these aliases as callables: turn them into a command alias (a list of words), so that they start like any subprocess, with the spec's stdin, stdout and stderr and the terminal handed to them. For example:

  ```python
  [shell, *extra_args, "-ic", "source FILE…\nSRC \"$@\"", NAME]
  ```

  The user's arguments are then appended as `$1…`, which also replaces the `shlex.quote` join. This fixes 1 and 2. It is what I did in a downstream project built on xonsh, and it works there with pipes and redirections.

I can send a PR for (b) if that direction is acceptable.

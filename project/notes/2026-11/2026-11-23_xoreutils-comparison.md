# xonsh's `xoreutils` `echo`, `pwd`, `tee` against bash and the system (2026-11-23)

Question: could xoxo take some commands of the `coreutils` xontrib, one by one? The xontrib only assigns ten functions of `xonsh.xoreutils` to `aliases` (`../xonsh/xontrib/coreutils.py`); they follow xonsh's function-alias protocol `(args, stdin, stdout, stderr)`, so each can be taken alone (`aliases["umask"] = umask`).

Only `umask` and `ulimit` must be builtins (they change the shell process; no executable can). Agent's proposal: take those two, leave the others to `$PATH`, remove the `xontrib` command (the `[open]` item of `../../../docs/builtin_unix_commands.md`). Two traps for them: as a pipeline stage or with `&`, a function alias runs in a thread of the shell process (decision 137), so `umask 077 | cat` changes the shell's umask (bash: a subshell); `( … )` and `$(…)` restore the umask but not rlimits.

The comparison below checks the other candidates. Setup: the system commands are uutils coreutils 0.10 (Rust), not GNU; bash 5.3.9 has `echo` and `pwd` as builtins, not `tee`. The xonsh functions were called directly from Python, and `tee` was also run in xoxo after `xontrib load coreutils`.

Verdict: none of the three behaves like bash or the system; `echo` and `tee` are wrong in common cases. If xoxo ever wants its own fork-free `echo` or `pwd`, they should be written, not taken from `xoreutils`.

## `echo`

Options are looked for anywhere in the words (`"-n" in args`), each removed once; grouped options are not read.

- `echo a -n b`
  - bash, system: `a -n b⏎`
  - xonsh: `a b` without a newline
- `echo -n -n x`
  - bash, system: `x`
  - xonsh: `-n x`
- `echo -ne 'a\tb'`
  - bash, system: a tab, no newline
  - xonsh: `-ne a\tb⏎`
- `echo -E -e 'a\tb'`
  - bash, system: the last one wins (a tab)
  - xonsh: `-E` always wins
- `echo -h`, `echo --help`
  - bash: prints the word
  - system: prints `-h`; `--help` prints the help
  - xonsh: the help for both

`-e` goes through Python's `str.encode().decode("unicode_escape")`:

- `echo -e 'é\t'` gives `Ã©`: any non-ASCII text is broken as soon as `-e` is given.
- `\c` (stop output) and `\e` (ESC, common for colours) are not handled: printed as is, with a `DeprecationWarning`.
- `\0101`: bash and system give `A`; xonsh gives `\x08` then `1`.
- `\101`: system and xonsh give `A`; bash prints it as is.

## `pwd`

Plain cases match bash: the path through the symlink, `-P` the real one (the system's `pwd` defaults to `-P`).

- `pwd -LP`: xonsh does not read grouped options and prints the logical path; bash and system print the real one.
- `pwd -P -L`: xonsh always applies `-P`; bash and system apply the last one (`-L`).
- `pwd -x`: ignored by xonsh; bash and system report the error (status 2 and 1).
- `$PWD` out of date: xonsh prints `$PWD` without checking that it names the current directory; bash checks and falls back to `getcwd()`. This happens in xoxo: after `os.chdir("/tmp")` in a script, `$PWD` still holds the old directory (checked), so the Python `pwd` would print a wrong path while `/usr/bin/pwd` prints `/tmp`.

## `tee`

- Streaming: with `sh -c "echo a; sleep 2; echo b" | tee f | …`, the system passes `a` on at 0 s, xonsh's at 2 s. Cause: `stdin.read(1024)` on a text stream waits for 1024 characters or the end. `tail -f log | tee copy` would show nothing as it comes.
- Non-UTF-8 data: `printf '\xff\xfe\n' | tee g` raises `UnicodeEncodeError` in a thread; `g` and the output stay empty. The copy is text, not bytes.
- Options: only `-a` and `--append`, looked for anywhere. `-i`, `-p`, `-ai`, `-x` become file names: `tee -x f` creates a file `-x`, status 0.
- `tee -- -a`: the system writes the file `-a`; xonsh removes `-a` (and appends), then writes a file named `--`.
- `tee -`: the system writes a file named `-`; xonsh writes stdout twice.
- No stdin (`tee f` alone): the system reads the terminal; xonsh fails with "tee was not piped stdin".
- A file that cannot be opened: xonsh says "tee: failed to open X" without the reason.

## Where the current directory lives

The real state is the kernel's: each process has a working directory (`os.getcwd()`, `/proc/self/cwd`), changed only by `chdir`, inherited by the programs the shell starts, and used for every relative path (`open("f")`, globs, redirections). `$PWD` is only an environment variable that the shell keeps as a logical copy (it keeps symlinks: `/x/link` where the kernel says `/x/real`); nothing in the kernel updates it.

What reads which, today:

- the kernel cwd: the programs xoxo starts, Python's relative paths, globs, xoxo's completion (`interpreter/sources.py`: `os.getcwd()`, `$PWD` only if the directory was removed), the system's `pwd`.
- `$PWD`: xonsh's `cd` (`dirstack._change_working_directory` joins a relative target to `$PWD`, not to `getcwd()`), `pushd`/`dirs`, the prompt's `{cwd}`, `on_chdir`, the `xoreutils` `pwd`.

Python's `os.chdir` changes the first without the second. So after `os.chdir("/tmp/x")`, `cd sub` looks for `OLD/sub` (checked: "cd: [Errno 2] No such file or directory: 'OLD/sub'", while `/tmp/x/sub` exists), and the prompt shows the old directory. bash avoids this by checking `$PWD` against the real directory before using it. Note also that xoxo's `XonshBackend.chdir` (used by the subshell restore) sets `$PWD` to `os.getcwd()`, the physical path, so a subshell inside a symlinked directory loses the symlink in `$PWD` (not checked).

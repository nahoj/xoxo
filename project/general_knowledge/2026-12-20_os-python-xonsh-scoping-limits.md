This assumes a few Xonsh bugs fixed.


## OS and Python: one value per process

These can't be scoped. At most, a scoped value can be handed to child processes when they start.

- $PWD, $OLDPWD: the working directory belongs to the process. A child inherits it from the process, not from $PWD.
  - A scoped directory could reach children through Popen(cwd=…).
  - Python code in the scope (open, os.*, any library) would still see the real cwd.
  - Exception, Linux only: `os.unshare(os.CLONE_FS)` (Python 3.12+, unprivileged) gives the calling thread its own cwd (and umask, root). Checked on 3.14: after it, a `chdir` in the thread is seen by `os.getcwd()` and by its children, and not by the main thread. This fits a scope that owns its thread from start to end (a subshell stage), not a scope inside a shared thread. `$PWD` in XSH.env still needs an overlay on that thread. No public equivalent on macOS.

- File descriptors: the fd table belongs to the process (redirections swap it for everyone).
  - Exception, Linux only: `os.unshare(os.CLONE_FILES)` gives the thread a copy of the table; a `dup2` there is not seen by other threads, and children inherit it (checked on 3.14).
  - The copy holds every fd open at that moment: a pipe's write end copied this way delays the reader's EOF until the thread closes it or exits (checked). Fds opened later by other threads are not in the copy, and a Python file object closed from another thread closes the fd in that thread's table only.

- LC_*: the locale belongs to the process. Python has no per-thread locale.
  - A global write still calls setlocale.
  - A scoped value only reaches child processes.

- TZ: the same; time.tzset() applies to the whole process.

- Anything read through os.environ or getenv: a scoped value never reaches code running inside the process. Examples:
  - HOME (expanduser), TMPDIR (tempfile), USER (getpass);
  - http_proxy (urllib), SSL_CERT_FILE, TERM (curses);
  - variables read by C libraries; PYTHON* is only read at startup anyway.

- Global writes to os.environ while other threads run: setenv isn't safe against a getenv in another thread's C code. Even global writes are only safe on one thread at a quiet moment.

- The terminal, process groups and signals: they belong to the process, and Python signal handlers run only on the main thread. $XONSH_INTERACTIVE decides whether Xonsh takes the terminal (job control, fg), so it is a property of the process.


## Xonsh

Xonsh reads the environment at call time, through the single XSH.env. This is the general constraint. Its builtins (cd, source, jobs …), its pipeline code, alias calls, event handlers, atexit hooks, signal handlers and user threads all see the environment as it is in the running thread when they run. They never see the scope where they were defined. So a lexical value must be put in place as a swap on the calling thread before calling into Xonsh.

Threads Xonsh starts (stream readers, ProcProxyThread, PopenThread):
- They copy the starting thread's swap values when they start, and that copy is then fixed.
- What those threads read follows that copy: XONSH_PROC_FREQUENCY, XONSH_ENCODING, XONSH_ENCODING_ERRORS, THREAD_SUBPROCS, XONSH_CAPTURE_ALWAYS.

Background jobs outlive the scope that started them:
- The process keeps the environment it got at exec, and a thread keeps its copy.
- Later decisions about the job are read from whatever thread runs them at that moment, usually the main thread with its global values: reaping, fg/bg, $AUTO_CONTINUE, $XONSH_INTERACTIVE.

Per-thread internals (__ALIAS_NAME, __ALIAS_STACK, __THREAD_LOCAL__): they describe the dynamic call stack of aliases, so they must stay dynamic and per thread. They can never be lexical.

((on_envvar_new / on_envvar_change: the handler registry is global, and handlers run in the writing thread, seeing that thread's values. Whether a scoped write or entering a scope fires them is a semantic choice. There is no runtime constraint, because Xonsh registers no handler of its own, but rc files and xontribs may expect one behaviour.))

((Detyping: One thing to know: EnvPath items are expanded from the XSH.env of the thread that does the detyping ($EXPAND_ENV_VARS, ~), so a child's $PATH is expanded using the starting thread's values, which is the expected behaviour.))

Read once per process or session: SHLVL is raised at startup and passed on to children. XONSH_DATA_DIR and XONSH_CACHE_DIR are read when the files they point to are first opened. Scoping them is harmless, but a scoped value is ignored once that has happened.

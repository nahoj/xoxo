# Variables, exports and subshells: design (2026-12-21)

The PO's design, written up with Opus after discussions from 2026-12-16 to 2026-12-21. It replaces [2026-12-19c](2026-12-19c_variables-and-env-design.md) and settles the name and isolation questions of [2026-12-16](2026-12-16_subshells-and-threads.md) and [2026-12-17](2026-12-17_subshell-fork-experiments.md). The constraints of the OS, Python and Xonsh are in [general_knowledge/2026-12-20](../../../general_knowledge/2026-12-20_os-python-xonsh-scoping-limits.md). Decision 206 (shared descriptors) comes from the same discussion.

§1–§6 are agreed, and the PO accepted the defaults of §8 on 2026-12-22, with the changes marked there. §7 is the plan, split into tasks in `../../../TASKS.md`. Revised on 2026-12-22 from the PO's answers: the words "subshell" and "group", the mode rules of a body (§6), `NAME=word` (§3), inherited names in a subshell (§4), `del` (§3). Later that day, from the PO's three additions (T67–T69): a subshell's own exported lists, aliases and `source` (§6, §8.8).

Words, as in bash: `( … )` is a **subshell**, `{ … }` a **group**. The **body** is the statements inside either, or inside `$(…)`, `${ … }`, `<(…)`, `![…]`, `$[…]`.

"Shell" means the main shell or a subshell. "Session" means the prompt's namespace, or the namespace of the script run as main.

## 1. Examples

```xoxo
echo $HOME                 # the environment's HOME
@ print(HOME)              # the same: bare names reach the environment, after builtins
x = 1
echo $x                    # 1: `x` and `$x` are looked up the same way
n=1                        # Unix style, without blanks: the string "1"
export x                   # children now get x=1
EDITOR = "vim"             # EDITOR was inherited: this is that variable, so children get vim
PATH = "/bin:/usr/bin"     # a shell variable: command lookup uses it at once
$PATH.append("/opt/bin")   # typed as Xonsh types it (EnvPath)
$NEW = "v"                 # no binding anywhere: a new variable of the shell's environment

y = "global"
def f():
    y = "f"                # a plain local: not exported, not seen by g
    g()
def g():
    $ echo $y              # global

def sorted_c():
    local -x LC_ALL = "C"  # an exported local: sort, h and h's children see C until sorted_c returns
    $ sort file
    h()
def h():
    $ echo $LC_ALL         # C when called from sorted_c

def fast():
    $MODE = "fast"         # no caller exports MODE: the shell's variable, for the rest of the session

( cd /tmp; x = 2; LANG = "C"; locale )   # the subshell's own cwd, x and LANG: none outlives it
( EDITOR = "vim"; git commit )           # EDITOR was inherited: git gets vim, the shell keeps its own
```

## 2. Reading a name

`x` and `$x` are looked up the same way, in this order:

1. locals, then enclosing functions (closures);
2. **function exports**: the exported locals of the calls running on this thread, innermost first (§3);
3. the module's globals;
4. builtins (skipped by `$x`, so an unset `$dir` is not the builtin function);
5. **the shell's environment**: inherited variables, `$X = …` writes that found no binding, and the shell and process variables (§5).

- A local read before it is assigned raises `UnboundLocalError`, for `$y` too. Bash would read the global instead.
- The environment is not copied into the globals dict. `dir()` and completion stay Python's, and names that are not identifiers (`BASH_FUNC_f%%`) are reached by `${…}` or `@.env[…]` only.
- In a word, `$x` gives the text a child would get (§4). A value with no text form is an error whose hint is `@(x)`.
- As in bash, a name the script forgot to define, or defined on one branch only, can silently come from the environment. Tools mark such names instead (§7, step 6).

## 3. Writing a name

In a function:

- **`x = v`**: Python's rule. `x` is a local for the whole function, not exported. It hides the outer bindings for this function only. `nonlocal` and `global` work as in Python.
- **`local -x X = v`** (and `local -x X` before an assignment): an exported local. The functions it calls and their children see it until the function returns.
- **`$X = v`**:
  - if `X` is a local of this function, it becomes an exported local;
  - else, if a caller exports `X`, that caller's variable is assigned: the caller sees the new value;
  - else, it is the current shell's variable, and it outlives the call. In the main shell, that is the session global `X` if there is one, which becomes exported, else the main shell's environment. In a subshell, it is always the subshell's environment.
- **`del $X`**, as bash's `unset`:
  - of a caller's export: what is under it shows again, the next caller's or the session's variable, in a subshell too;
  - of this function's own export: `X` is unset for its callees and their children until the function returns or assigns it again. In a subshell written in the function, only for the rest of that subshell;
  - in a subshell, of any other variable: unset there, unchanged outside.
- **`export X`**: exports what `X` names: a local becomes an exported local, a session global is flagged. On another module's global it is an error with the hint `$X = X`: only the session's globals are exported. **`export X = v`** is `$X = v`.
- A generator or an `async` function cannot export a local (compile error): the value would leak at each `yield` or `await`.

At the top level:

- **`x = v`**: a global, not exported, except as said in §4.
- **`$X = v`**: assigns `X` and exports it.
- **`export X`** flags an existing global. At the session's top level, it also works on a name that is only in the environment. **`export X = v`** is `$X = v`.
- Inherited variables are exported.

**`NAME=word`** (no blanks) as a U statement is `NAME = v`, where `v` is the word's text, always a `str`: `n=3` gives `"3"`, `n = 3` gives `3`. It binds as `NAME = v` does in the same place: a global at the top level, a local in a function (`$ n=3`), the body's own name in a subshell. It is not exported, except as said in §4.

- `A=1 B=$A` assigns from left to right. `[[ -n $x ]] || x=default` works: it may be an operand of `&&` and `||`, where it is true.
- It is not a stage of a pipeline and takes no redirection or `&`: errors, since it would have no effect. So is `x==3`, a comparison typed without blanks.
- In P, `x=3` is Python's: an `int`.
- `export NAME=word` and `local -x NAME=word` take the same word.

`@.env[X] = v` is `$X = v`, except that it cannot see the current function's locals. `with @.env.swap(X=v):` exports `X` for the block, as a `local -x` would.

## 4. What children and Xonsh see

The environment of a command is, innermost winning:

1. the function exports of the thread;
2. the session's exported globals: the flagged ones, and every session global whose name is set in the shell's environment (**bind-on-write**: `EDITOR = "vim"` is that variable for everyone);
3. the shell's environment.

Each value is converted to text as Xonsh converts an `@.env` value of that name. A value with no text form, such as a function or a list under an unregistered name, is an error when a command starts, naming the variable.

Details of bind-on-write:

- It applies to the session's globals only. A library's `HOME = Path.home()` stays private to it.
- Every kind of binding counts: `for`, `import`, `def`, `with … as`, `:=`, etc.
- "Set" means set in the environment table, not a default that Xonsh registers (`TITLE`, `PROMPT`, …).
- `_` is never bound: bash and zsh put `_` in every command's environment, so `for _ in …` would export it.
- `del X` on a bound global unsets the variable, environment included.
- **In a subshell**, the names that the body assigns play the part of the session's globals: one that the subshell inherits as a variable (set in the environment, or exported outside) is that variable, for what the body runs and calls. So git gets `vim` in `( EDITOR = "vim"; git commit )`. Before the assignment, children still get the inherited value.

Xonsh's own code reads `XSH.env` on the calling thread, so the thread's function exports and its shell variables are put there as a swap on that thread (`Env.swap(overlay=…)`), as [general_knowledge/2026-12-20](../../../general_knowledge/2026-12-20_os-python-xonsh-scoping-limits.md) says.

Plain Python code, such as `subprocess` without `env=`, `os.getenv` or `expanduser`, sees `os.environ`. Xonsh copies it at start-up and doesn't update it afterwards. Only the process variables are written back (§5). This must be documented.

## 5. Shell and process variables

A fixed list of names, in one module, where each name is either a shell variable or a process variable. They never have a module-level value. An assignment at the top level of any `.xo` module, at the top level of a subshell's body, or through `global` sets the current shell's value, and a read there reads it. In a subshell, a process variable's value isn't applied to the process: only the subshell's children get it. A function local of that name is a plain local.

- **Shell variables** decide what the shell does, and each shell has its own: `PATH`, `PWD`, `OLDPWD`, `CDPATH`, `HOME`. They are typed as Xonsh types them, so `$PATH.append(…)` works.
- **Process variables** decide what the process does, and there is one value per process: `LANG`, `LC_*`, `TZ`. Setting one at the top level of the main shell writes `os.environ` and calls `setlocale` or `tzset`, under a lock. The write is needed: `tzset` reads `TZ` only from the C environment, and `setlocale(…, "")` works out the locale from `LANG` and `LC_*` there. A lock doesn't make C code reading the locale in another thread safe: best effort.

The compiler knows these names, so it lowers their reads and writes to getters and setters, and no runtime hook is needed. Binding one any other way (`for`, `import`, `def`, `with`, `except`) is a compile error. A plain local named like a shell or process variable gets a warning with the hint `local -x NAME = …`, because it has no effect on commands.

## 6. Subshells and threads

A subshell is shell-like isolation in the same process, best effort: Python objects are shared.

How the statements of a body are read:

- Each line of a body is U by default, whatever is around the form. A statement start turns to Python as at the top level: an assignment, a keyword, a call, etc.
- After `;`, only `$ ` and `@ ` carry over: `( @ x = f(); a, b = x )` is Python up to the `)`, or up to the next `$ `. Python that was recognized without `@ ` ends at its `;`: in `( x = 2; locale )`, `locale` is a command. At the top level it carries over too (`x = 2; locale` is a Python error): a body is stricter.
- The closest enclosure decides. The block of a `for`, `def`, etc. is P by default, on the header's line too, even when the `for` is in a body: `( for f in g"*.py": $ wc -l @(f) )`. A body inside that block is U again.

What a body does:

- **`( … )`, `$(…)` and `<(…)`** start a shell with a copy of the caller's function exports and shell variables. The body is compiled as one nested function, so its assignments are its own locals (shell and process variables aside, §5). `nonlocal` and `global` still reach outside, on purpose. Exports, shell variables and process variables set inside stay inside, and a `$X = v` that finds no binding creates `X` in the subshell's environment.
  - An exported variable is a copy, however it is named: `( XPATH.append(…) )` leaves the caller's list alone. A change in place of any other object, such as `xs.append(…)`, reaches the caller.
  - The alias table is a copy: `alias` and `unalias` inside stay inside.
  - A file that the body sources runs as if its top level were the body's: what it binds, exports or defines is the subshell's.
- **Standalone `( … )` and `$(…)`** run on the calling thread, which keeps job control, signal handlers and objects bound to a thread (`sqlite3`, asyncio). The cwd and the umask are restored when the subshell ends, as today. The environment snapshot of `runtime/subshell.py` goes away, because writes now go to the subshell's own layer.
- **`{ … }`** runs in the current scope. When it is a statement, its statements are lowered inline. When it is an expression, it becomes a nested function whose assigned names are declared `nonlocal` or `global`.
- **A pipeline stage or a `&` that runs Python code** (a subshell, a group or a function alias) runs in its own thread:
  - the thread starts with a copy of the caller's exported variables, shell variables, aliases and `contextvars` context (`copy_context().run`);
  - on Linux, it calls `os.unshare(os.CLONE_FS)` first, so its `cd` and umask are its own and its children's. Decision 203's race between stages goes away;
  - on other systems, `cd` in such a thread is an error. The backlog item "`cd` in a subshell thread outside Linux" in `../../../backlog/agent-proposed.md` becomes a comment next to that error;
  - descriptors are shared (decision 206).
- **^C**: `KeyboardInterrupt` is also raised in the threads of the foreground job (`PyThreadState_SetAsyncExc`). It takes effect at the next bytecode, not inside a blocking read. Xonsh only signals the processes and leaves the thread running.

## 7. Plan

The steps in order. Each can be one or more tasks.

1. **Lookup** (compiler). A scope pass on the lowered tree (`symtable` or xoxo's own) finds each name's scope. Reads of locals and closures stay Python's. A global read goes through a guard: one counter, shared by the process, of active function exports. While it is 0 the read is a plain `LOAD_GLOBAL`. Otherwise the thread's merged exports are checked first. Builtins, then the environment, come after the globals. `$x` is the same lookup, skipping builtins.
   - Measured on Python 3.14 with a loop that does nothing but read globals (`../../../../../ws-xoxo/scratch/dyn_guard_bench.py`):
     - **1.2–1.5×** slower while no export is active;
     - **7×** while one is active somewhere in the process.
   - A globals mapping that checks exports first costs **11×** on the same loop (`../../../../../ws-xoxo/scratch/dyn_before_globals_bench.py`), because CPython specializes global reads only for a plain dict.
   - Locals and attributes don't change. A budget for this belongs in `-m perf`.
2. **Shell and process variables** (§5): the list, getters and setters, the value of each shell (a swap on its thread), the effects on the process, and the compile errors and warning.
3. **Exports** (§3, §4):
   - the `export` and `local -x` statements: scanner, highlighting, completion and jedi's shadow source;
   - the rules for `$X = …`;
   - the thread's stack of export layers;
   - bind-on-write and `del`.
   - Detyping must stay cheap with an export active. Xonsh rebuilds the whole detyped environment whenever its overlay stack isn't empty (14 ms, `runtime/xonsh_backend.py`, `_detyped`). Detype the cached base plus the overrides instead.
4. **Python statements in bodies**, the lowering of §6, which `( x = 2; … )` needs. The backlog item "Python statements inside groups and U forms" becomes this task.
5. **Subshells and threads** (§6): standalone forms without the environment snapshot; stage threads with copied layers, `contextvars`, `CLONE_FS`, the error outside Linux, and `KeyboardInterrupt`.
6. **Tools**: highlighting and the language server show a bare name with no Python binding in its scope differently ("from the environment, or undefined"). An undefined lowercase name gets a warning; an uppercase one doesn't, since it probably comes from the environment. The warnings may be wrong sometimes.
7. **Docs**:
   - `../../../../docs/language/reference.md` (keywords; `NAME=word`);
   - `differences_from_bash_and_zsh.md`: `x=3`, `export`, `local`, unbound locals;
   - `differences_from_xonsh.toml` (environment variables; `$x` reads Python names; bare names reach the environment) and its generator;
   - `tour.md`;
   - `../../../../docs/technical/architecture.md`: "The subshell is fork-less" is rewritten;
   - `config.md`: what `os.environ` sees.

What tests must show: every example of §1, at the prompt and in a script, plus:
- `f` calls `g`: `g` doesn't see `f`'s plain local, and sees `f`'s `local -x`, and so do its children, until `f` returns;
- `$X =` from a callee updates the caller's exported local;
- bind-on-write: `del`, `_`, and a library's private `HOME`;
- `PATH = …` changes command lookup at once;
- two stages that `cd` concurrently don't see each other's cwd;
- a stage started inside `sorted_c` sees `LC_ALL=C`;
- ^C stops a stage's Python loop;
- an unset `$dir` is not the builtin function;
- a `local -x` in a generator is a compile error;
- `( EDITOR = "vim"; … )` reaches the subshell's children only.

## 8. Defaults (accepted by the PO, 2026-12-22)

Opus chose these where the discussion stopped. The PO accepted them, and changed 4.

1. The lists in §5, and that only process variables are written back to `os.environ`.
2. Builtins come before the environment, so an inherited `print=…` cannot replace `print`. `$x` skips builtins.
3. `$y` before `y = …` in the same function raises `UnboundLocalError`, as bare `y` does (§2), unlike bash.
4. `export NAME=word` and `local -x NAME=word` are accepted (§3). Changed by the PO: `NAME=word` alone works in U and assigns a `str`; it was to stay an error.
5. `local` without `-x` isn't part of the design: an assignment already makes a local.
6. Standalone `( … )` and `$(…)` run on the calling thread, and only stages and `&` get a thread (§6).
7. Inside a subshell, `export X` of an outer global puts its current value in the subshell's environment, and doesn't flag the outer global.
8. `source` is unchanged outside a subshell. 19c's "runs in the caller's scope" is dropped for now. In a subshell, its effects stay inside (§6). Changed by the PO, 2026-12-22.

The PO also answered two questions met while building T50–T55:

- An inherited name assigned in a subshell is exported there (§4).
- The error for a variable without a text form keeps its one hint, `@(X)`; it does not suggest `del $X`.

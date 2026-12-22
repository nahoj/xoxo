# Variables and the environment: design (2026-12-19)

Superseded by [2026-12-21_variables-exports-subshells-design.md](2026-12-21_IMPLEMENTED_variables-exports-subshells-design.md).

The PO and Opus wrote this in a design discussion on 2026-12-19. No code was changed. It is based on [2026-12-16_subshells-and-threads.md](2026-12-16_subshells-and-threads.md) (open question: "outer = `nonlocal` or caller?"), on [2026-12-19_name-lookup-python-vs-shell.md](../../../general_knowledge/2026-12-19_name-lookup-python-vs-shell.md) (examples of Python versus shell lookup), and on xonsh 0.25.0 (`7fbf0358`) and xoxo `276a935`.

The PO has agreed to the model in §2. §4 lists what is still open, each with an interim that is safe to build.

## 1. Summary and examples

There is one kind of variable: a Python binding with any value. `$x` looks up a name the Python way, then in the environment. A session global that has an environment variable's name *is* that variable. Exported means "visible to child processes". Python scoping stays lexical. Only *exported* locals reach the functions a function calls, as in bash.

```
$HOME                       # no Python binding: the environment's HOME
HOME                        # NameError: env vars are not Python globals until assigned
HOME = $HOME                # copy-on-write: a session global, exported, live (see §2.4)
LANG = "fr"                 # same: children now get LANG=fr, and $LANG reads "fr"
PATH = "a:b"                # a str in Python; children and xonsh's internals get the path a:b
x = 1                       # an ordinary session global, not exported
$x                          # 1: Python lookup first
export x                    # flags it: children get x=1; bare `x` still works
$NEW = "v"                  # no binding anywhere: written to the environment table, as in xonsh

y = "global"
def f():
    echo $y                 # global: the local y is not bound yet, so $y falls back
    y = "f"                 # from here, the local shadows it
    echo $y                 # f
    g()

def g():
    echo $y                 # global: g does not see f's (unexported) local

def sorted_c():
    local $LC_ALL = "C"     # an exported local: visible to children of sorted_c and of what it calls
    sort file
    h()                     # h's `$LC_ALL` reads "C" too; after sorted_c returns, it's gone

$dir                        # not the builtin `dir`: builtins are skipped by `$`
```

## 2. The model

### 2.1 Reading

- **Bare `x` and `@(x)`:** ordinary Python lookup, unchanged: locals, enclosing scopes, module globals, builtins.
- **`$x` anywhere:** P or U, including `${x}` and `${x:-…}` in words.
  - The lookup order is locals, enclosing scopes, module globals, then the `@.env` view (§2.3).
  - Builtins are skipped: an unset `$dir`, `$type`, `$id` or `$input` must not return a builtin function.
- **A local that isn't bound yet is skipped.** `$y` takes the first binding that is set.
  - So `$y` before `y = 1` reads the global or env value, and after it reads the local. After `del y`, it falls back again.
  - Bare `y` keeps Python's `UnboundLocalError`.
  - This matches bash for a local declared late and for a local declared in one branch only.
- **A function doesn't see its caller's locals.** Scoping is lexical, so a callback reads its definer's names, not its caller's. The exception is exported locals, which callees see through `@.env` (§2.3).

### 2.2 Writing

- **Bare `x = …`** follows Python's rule. An assignment anywhere in a function makes `x` local for the whole function, unless `global` or `nonlocal` says otherwise.
  - `NAME=value` alone in U, which is an error today (`docs/language/reference.md:258`), becomes the same assignment, with the word's value as a `str`.
- **`$x = …`** looks up `x` the same way as a `$x` read (§2.1) and assigns the binding it finds. If none exists, it writes the environment table, as xonsh does today.
  - In both cases it also **exports** that binding (§2.3). A function that sets `$X` without a local binding therefore changes the session's environment for good, as in xonsh and as with bash's `export` in a function.
- **`local`** is a keyword in P and U. It declares a name local before any assignment.
  - Its main use is `local $X = …`, an exported local: a temporary export for the duration of the call.
  - `local x` on its own is allowed. `local x = v` is the same as `x = v`.
- **`export`** is a keyword in P and U:
  - `export x = v` is the same as `$x = v`;
  - `export x` on a global that isn't in env sets the flag;
  - `export x` on a local exports it until the function returns;
  - at the top level, `export HOME` with `HOME` only in env promotes it to a session global, the same as `HOME = $HOME`;
  - in a function, `export NAME` when `NAME` is neither local nor in env is an error.

### 2.3 What is exported: the `@.env` view

`@.env` becomes a view over three layers, searched in this order:

1. **Overlays:** the exported locals of the calls that are running, innermost first. They are thread-local, as xonsh's `Env` overlays (`push_overlay`) are already.
2. **The session's exported globals:** globals that carry the export flag, plus every session global whose name is in the environment table (§2.4).
3. **The environment table:** inherited at start-up, plus `$X = …` writes that found no Python binding.

Child processes get the union of the three layers, the first layer winning, converted to text.

- **Writes go through the view.** `@.env["X"] = v` behaves like `$X = v` at the top level. Xonsh's internals, such as `cd` writing `PWD`, use the view, so a global copy never goes stale.
- **"Session"** means the namespace of the prompt, or of the script run as main. Only that namespace has the export flag and copy-on-write.
- **Imported modules:**
  - **plain Python libraries** see nothing special (§2.6);
  - **xoxo modules (`.xo`)** read `$x` from their own globals, then the view, so a module and the session share the view;
  - a `$x = …` that finds one of the imported module's own globals is an error, with a hint to rename it or `del` it, because module globals can't be exported;
  - a `$x = …` that finds no binding writes the environment table, which every module sees.
- **Exporting a local or a global** sets a flag. The binding isn't moved anywhere, so bare `x` keeps working after `export x`.

### 2.4 Copy-on-write for env names

A session global whose name is in the **current** environment table is that variable for everyone: `$x`, child processes and xonsh's internals. It doesn't need a flag.

- **How it starts:** `LANG = "fr"` at the top level creates the global. The env value stays underneath.
- **Implicit rule:** bash behaves the same: assigning a variable that came from the environment keeps it exported.
- **No assignment hook:** the view checks the globals when it is read. A hook wouldn't work anyway: `STORE_GLOBAL`, the write after `global x` in a function, uses `PyDict_SetItem` and skips a dict subclass's `__setitem__`.
- **Session only:** in a library, a constant `HOME = Path.home()` stays private. A local `PATH = …` in a function is a plain local. Use `local $PATH = …` to export a local.
- **Kinds of binding:** every kind counts: `def`, `import`, `for` targets, `with … as`, `except … as`, `:=`. A value the view can't turn into text, such as a function, is refused when a child process is started.
- **Bare `HOME` is opt-in:** write `HOME = $HOME` or `export HOME`. No `import HOME` syntax: `$HOME` already works in P expressions, and `import` would suggest a copy taken once.

What you keep compared with putting every env var in the globals (the rejected option A):
- `dir()`, completion and jedi aren't flooded with env names.
- Names that aren't identifiers, such as `BASH_FUNC_f%%` or `ProgramFiles(x86)`, stay in the environment table, where `$` or `@.env[…]` reach them.
- The Python namespace is ordinary Python until the user assigns something.

### 2.5 Values and types

- **Any Python value:** every variable can hold one. It is turned into text when a child process gets it.
- **`PATH = "a:b"` stores a `str`:** Python assignment doesn't convert anything. The view converts names that have a registered type when it is read: xonsh's internals get an `EnvPath`, and children get `a:b`.
- **`$PATH` finds the `str` global:** after `PATH = "a:b"`, `$PATH.append(…)` fails, because a Python lookup comes first. See §4.4.

### 2.6 Python libraries and `os.environ`

The PO accepts that plain Python code doesn't see `@.env` by default, as in xonsh. This also applies to the user's own Python code at the prompt:
- `subprocess.run(…)` without `env=`, `os.system` and `os.getenv` see `os.environ`;
- xonsh copies it at start-up and only mirrors it when `$UPDATE_OS_ENVIRON` is set, which is off by default and not set by xoxo.

This must be documented.

### 2.7 `source` runs in its caller's scope

`source FILE`, run from a function, runs the file in that function's scope:

- **Reading a name:** the file reads the caller's locals.
- **Assigning a name the caller already has bound:** the file updates it, and the caller sees the change.
- **Assigning a new name:** it becomes a session global, as in bash, where a variable set by a file sourced inside a function is global unless declared `local`.
- **Functions defined in the file** use the session's globals, so lexical scoping holds.

At the top level, `source` simply runs in the session's globals.

This works on Python 3.13+ (PEP 667), and xoxo needs `>=3.13`. `exec(code, session_globals, mapping)` takes a `MutableMapping` built from `sys._getframe(1).f_locals`:
- it reads from the proxy;
- it writes a name to the proxy if the name is already there, otherwise to the session globals.

This was tested on 3.14.

Known limit: a name that the caller assigns later in its body counts as new when the file runs, because it isn't bound yet. It goes to the session's globals.

## 3. Changes for users

- **`$X` no longer means "environment" only.** A Python binding named `X` comes first, so `x = 1; echo $x` prints `1`.
- **Top-level assignments to env names now reach children.** `PATH = …`, `HOME = …` and `LANG = …` at the top level used to be private Python variables. Python scripts with uppercase constants that clash with inherited names will export them.
- **The export now depends on the caller's environment.** `DEBUG = True` reaches children only if the script was started with `DEBUG` set. Bash behaves the same.
- **`NAME=value` alone is no longer an error** (§2.2).
- **New statement keywords: `local` and `export`.** They aren't Python keywords, so the statement-start rules must decide when `local …` or `export …` is this declaration and when it's a command. Today, `export` gives a "command not found" hint.

## 4. Open questions, each with an interim

1. **Names excluded from copy-on-write.** `_` must be excluded. Bash and zsh put `_=/path/of/command` in the environment of every command they run, so `for _ in range(3):` at the top level would export `_=2`. Should `PWD`, `OLDPWD` and `SHLVL`, which xoxo maintains, be excluded too? *Interim:* exclude only `_`.
2. **`del` on a copy-on-write global** brings the env value back, unlike bash's `unset`. The alternative: `del` on a copy also deletes the env entry. *Interim:* `del NAME` brings the env value back, and `del $NAME` unsets the name in every layer.
3. **Exported locals in generators and `async` functions.** The overlay would have to be popped at each `yield` or `await` and pushed back at resume. Otherwise the value leaks to the consumer. *Interim:* a compile error for `local $X` or `export` of a local in a generator or `async` function.
4. **Types, still to decide:**
   - Should `$x = …` convert a registered name, as `$PATH = "a:b"` gives an `EnvPath` today, when the binding found is a global?
   - Should `$x` on an exported binding return the view's typed value?
   - What should `$xs` in a word give for a Python list? Xonsh gives `str(list)` (`$L = [1, 2]` makes children see `[1, 2]`).
   - *Interim:* the env table keeps xonsh's conversion, globals are stored as assigned, and a list in a word is an error with the hint `@(xs)`.
5. **Un-exporting:** bash has `export -n`, and xoxo has nothing yet. *Interim:* none. `del` removes the binding and the flag.
6. **Path literals:** `p"$HOME/x"` (xonsh's `expand_path`) and `~`: do they use the `$x` lookup or the environment only? *Interim:* the view, without Python bindings. That's today's behaviour, so it changes nothing.

## 5. Implementation notes

- **Compiling `$x` reads.** In each scope, the compiler knows whether `x` is local, free or global.
  - **Local:** read `x`, and on `UnboundLocalError` fall back to the global lookup.
  - **Free:** read the enclosing scope's cell, with the same fallback.
  - **Global:** look in the module's globals dict, then the view, skipping builtins.
- **Compiling `$x = …`** resolves `x` the same way. A function that assigns or exports a local needs a `try`/`finally` that pops its overlay.
- **The view** replaces xonsh's `Env` for xoxo's purposes. Everything that writes `@.env` or `XSH.env` must go through it, including `cd`, `swap` and the backend's `detype` before `Popen`, so no layer goes stale. Iterating over the view gives: the env table's keys, the flagged and copy-on-write globals, and the overlays' keys.
- **Overlays** are xonsh's thread-local `Env` overlays (`push_overlay`/`pop_overlay`). Stages that run in alias threads (decision 203) get their own.
- **`with @.env.swap(…)`** (decision 119) keeps its meaning: it acts on the view, so on the binding each name resolves to.
- **Jedi and the language server** must treat `$x` as a possible Python name, for completion and for go-to-definition.

## 6. What tests must show

- Every example in §1, at the prompt and in a script.
- **`f` calls `g`:** `g`'s `$y` reads the global, not `f`'s local. With `local $Y` in `f`, `g`'s `$Y` and `g`'s child processes see `f`'s value, and neither sees it after `f` returns.
- **Copy-on-write:** `LANG = "C"; locale` shows `C`. `del LANG` brings the env value back. A library module's `HOME = …` doesn't reach children.
- **After `PATH = "/bin"`,** command lookup uses `/bin`, so xonsh's internals read the view's `EnvPath`.
- **`_` isn't exported** by `for _ in …`.
- **`source` from a function:** it reads and updates the caller's locals, and a new name becomes a session global.
- **Threads:** an exported local in a pipeline stage's thread isn't visible to a concurrent stage.
- **`$dir`, unset,** isn't the builtin function.

## 7. Docs to update

- `../../../../docs/language/differences_from_bash_and_zsh.md`: the rows for `x=3` and `export`/`unset`/`local`/`declare`.
- `../../../../docs/language/differences_from_xonsh.g.md` §6 (environment variables), and its TOML source.
- `docs/language/reference.md:258` (`x=3` is an error) and the keyword list.
- `../../../../docs/language/tour.md`, "Variables for one command".
- `../../../../docs/config.md`: `source` runs in its caller's scope. Add a sentence on what `os.environ` sees.

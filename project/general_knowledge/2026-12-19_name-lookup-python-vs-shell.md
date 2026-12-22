# Name lookup: Python vs shell, reads only — 2026-12-19

This is a discussion note, not a decision. It follows [2026-12-16_subshells-and-threads.md](../notes/2026-12/var_env_subshell_design/2026-12-16_subshells-and-threads.md) and only covers reads. It assumes there are no nested functions in a session or module.

The two models:

- **P:** module globals with the session env added to them, then `def f(x): y = ...`. Parameters and assigned names are locals.
- **U:** env plus unexported shell variables, then `f() { local y=...; }`.

The U results were checked with bash 5 and zsh 5 (`bash -c` / `zsh -c`). They are the same in both shells unless noted.

## 1. A called function sees the caller's locals (U only)

This is the main difference.

```python
# P
y = "global"
def g(): print(y)
def f():
    y = "f"
    g()
f()            # global
```
```sh
# U
y=global
g() { echo $y; }
f() { local y=f; g; }
f              # f
```

The same lookup shows up in several ways:

- **Shell idiom:** a helper like `log() { echo "[$ctx] $*"; }` reads a `local ctx=...` that each caller sets. Under P, `ctx` has to be passed as an argument.
- **Accidental capture:** a library `die()` that is meant to read the global `$verbose` reads the caller's `local verbose` instead, if the caller happens to declare one. This can't happen under P.
- **Callbacks:** with `each() { for i in "$@"; do $cb "$i"; done; }`, the callback reads the locals of its callers, `each` included. Compare `sorted(xs, key=k)` under P.
- **Recursion:** `r() { echo $y; local y=$1; r $(($1+1)); }` prints `global`, then `0`, then `1`, and so on. Each call reads the previous call's local.
- **Sourcing from a function:** with `f() { local y=sf; . ./snippet.sh; }`, the snippet reads `sf`.

Positional parameters are not dynamically scoped, even in U. If `f` is called with `$1` set and calls `g`, `g` doesn't see that `$1`. It does see `local x=$1`. A P parameter `x` is an ordinary local, so `g` doesn't see it either.

## 2. P decides what is local when the function is defined, U when the code runs

A variable can be read before it is made local:

```python
y = "global"
def f():
    print(y)       # UnboundLocalError
    y = "f"
```
```sh
f() { echo $y; local y=f; echo $y; }   # global, then f
```

A local can also be declared in one branch only:

```python
def f(debug):
    if debug: y = "dbg"
    print(y)       # UnboundLocalError when debug is false
```
```sh
f() { if [ "$1" ]; then local y=dbg; fi; echo $y; }   # global when $1 is empty
```

In P, a single assignment anywhere in the body hides the global for the whole function, even if that assignment never runs.

## 3. Child processes read a local that shadows an exported variable

```sh
export LC_ALL=en_US.UTF-8
f() { local LC_ALL=C; sort file; }
```

- **bash:** `sort` sees `LC_ALL=C`, because the local stays exported. This is a common idiom.
- **zsh:** `sort` doesn't see the local. It needs `local -x`. This was checked with a plain `FOO` as well as with `LANG`.
- **P:** a local `LC_ALL = "C"` in `f` never reaches the child. The child gets the session/env value. So P behaves like zsh without `-x`.

So even the shells don't agree on a single U rule here.

## 4. Imported modules read their own globals

```python
# lib.py
def build(): print(profile, CC)
# session
profile = "dev"; from lib import build; build()   # NameError on profile
```
```sh
# lib.sh
build() { echo $profile $CC; }
# session
profile=dev; . ./lib.sh; build                     # dev gcc
```

In U, a sourced file isn't a namespace: there is only one global table. In P, "env added to globals" still leaves a choice:

- **Session module only:** `lib` doesn't see `CC` either.
- **As a fallback after builtins, for every module:** `lib` sees `CC` but still not `profile`.

## Minor: reading an unset name

P raises `NameError`. U returns an empty string unless `set -u` is on. The `[ -n "$DEBUG" ]` idiom has no P equivalent if env can only be reached as globals: P needs `.get()` on some mapping.

## Where P and U agree

- Reads at the top level.
- A function's own parameters and locals.
- When globals are read: both read them when the code runs, not when the function is defined. Change `y`, call `g` again, and both print the new value.

So if a function never calls other user code and never declares a local late or in a branch, the two models give the same results.

Example 1 is the "outer = `nonlocal` or caller?" question that the 2026-12-16 note left open. Example 3 is the same question again, this time for child processes.

## Side note: `os.environ` today

`os.environ` is a single object in the `os` module, so every module sees writes to it. Writes also call `putenv`, so children started with `subprocess` without `env=` see them too.

Xonsh 0.25.0 (checked at `7fbf0358`) doesn't use it as its env:

- `Env` copies `os.environ` at start-up and keeps its own dict.
- Commands get `env.detype()`.
- `@.env` writes are mirrored to `os.environ` only when `$UPDATE_OS_ENVIRON` is set. That variable defaults to `False`, and xoxo (`276a935`) doesn't set it.
- `os.environ` writes are never read back into `@.env`.

So the "env visible to every module" option in example 4 exists today only as `os.environ`, and that copy goes stale as soon as `@.env` changes.

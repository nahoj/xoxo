Draft to rework. Things from Xonsh in Python code, and what xoxo changes in Python's builtins.


### `map`, `filter`

With a function alone, each gives a function of the iterable, for `|>`: see [the function side](language/reference.md#the-function-side-of--and-).

```xoxo
ls |> .splitlines() |> map(str.upper) |> list
```

### `events`

Xonsh's event registry. Only what Xonsh's runtime fires reaches a handler: `on_chdir`, `on_envvar_*`, imports. Checked in a script: `on_precommand`, `on_postcommand`, `on_command_not_found` and `on_exit` never ran. A handler on one of the shell events (`on_pre_prompt`, …) is silently dead: `src/xoxo` fires none. Proposal: keep the name, document the short list that works.

```xoxo
@events.on_chdir
def show(olddir, newdir, **kw):
    print("now in", newdir)
cd /tmp                   # prints now in /tmp
```

### `XonshError`, `XonshCalledProcessError`

Xonsh's exceptions. xoxo raises `CommandError`.

### `__xonsh__`, `aliases`, `default_aliases`, `print_color`, `printx`

kept. `aliases` is the way to define an alias; `__xonsh__` is the escape hatch above; `print_color` and `printx` are plain output.

```xoxo
aliases["ll"] = "ls -la"
print_color("{RED}hi{RESET}")     # hi, in red
```


### `execx`, `evalx`, `compilex`

Removed for now, could be re-added.

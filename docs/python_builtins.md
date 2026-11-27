Draft to rework. Things from Xonsh in Python code.


### `events`

xonsh's event registry. Only what xonsh's runtime fires reaches a handler: `on_chdir`, `on_envvar_*`, imports. Checked in a script: `on_precommand`, `on_postcommand`, `on_command_not_found` and `on_exit` never ran. A handler on one of the shell events (`on_pre_prompt`, …) is silently dead: `src/xoxo` fires none. Proposal: keep the name, document the short list that works.

    @events.on_chdir
    def show(olddir, newdir, **kw):
        print("now in", newdir)
    cd /tmp                   # prints now in /tmp

### `XonshError`, `XonshCalledProcessError`

xonsh's exceptions. xoxo raises `CommandError`.

### `__xonsh__`, `aliases`, `default_aliases`, `print_color`, `printx`

kept. `aliases` is the way to define an alias; `__xonsh__` is the escape hatch above; `print_color` and `printx` are plain output.

    aliases["ll"] = "ls -la"
    print_color("{RED}hi{RESET}")     # hi, in red


### `execx`, `evalx`, `compilex`

Removed for now, could be re-added.

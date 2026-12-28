# Manual scenarios (agent-tui)

What a pipe cannot show (terminal ownership, ^Z, the y/n question, notices between prompts, bracketed paste) is checked by hand in a real terminal, with agent-tui. Run them before a release and after a change to `interpreter/`, `repl/`, `runtime/xonsh_backend.py` or the completion UI. The automated rows are in `test_repl.py` and `test_scripts.py`.

## Setup

Never use your own configuration or history. A temporary directory stands for all of it:

    T=$(mktemp -d)
    agent-tui run env HOME=$T/h XDG_CONFIG_HOME=$T/c XDG_STATE_HOME=$T/s \
        XDG_DATA_HOME=$T/d XDG_CACHE_HOME=$T/ca XONSH_CONFIG_DIR=$T/x \
        XONSH_DATA_DIR=$T/xd TMPDIR=$T $PWD/.venv/bin/python -m xoxo

(from the repo root). The variables must be inside the command, after `env`: agent-tui starts the program from its daemon, so `HOME=$T/h agent-tui run …` runs xoxo in your real home. Type `echo $HOME` first to check. Then `agent-tui type "…"`, `agent-tui press Enter`, `agent-tui screenshot`; keys are named `Tab`, `Ctrl+z`, `Ctrl+d`, `Ctrl+c`, `Ctrl+r`, `Ctrl+u`, `ArrowRight`, … With one session no `--session` is needed; end with `agent-tui kill --yes` and remove `$T`.

The harness answers no cursor-position request, so ptk prints a "CPR" warning line at the top: ignore it. For the same reason **the bottom toolbar (scenario 11) is not drawn in agent-tui**; look at it in a real terminal.

Check the temp directory (`ls $T/xoxo-*`) after each run that ends the shell: it must be empty of `xoxo-*` entries.

## Scenarios

Each gives the keys, then what to see.

1. **Prompt.** Start: the prompt is `xoxo$$ `. `echo hi` ⏎ prints `hi`; `@ $?` ⏎ shows `<returncode=0>`; `false` ⏎ then `@ $?` ⏎ shows `<returncode=1>`.

2. **Tab on a command name.** `gzi` Tab completes to `gzip ` (or lists names starting with `gzi`). `l` Tab opens a menu; Tab again moves in it; Enter takes the candidate (a second Enter runs the line).

3. **Tab on an empty command name.** On an empty prompt, Tab: the line `Display all N possibilities? (y or n)` appears (N about 5000). Press `n`: no menu, buffer unchanged. Tab, `y`: the menu opens with the names. Also after `ls | `. `ls ` Tab lists files instead (no question).

4. **Tab on paths.** In a directory with `my dir/`: `ls my` Tab gives `ls 'my dir/'` (closed, no space), `cd my` Tab ⏎ goes there, `ls 'my` Tab keeps the user's quote open (`ls 'my dir/`); in a directory with `my file.txt`, `echo my` Tab ⏎ prints `my file.txt` at once (one candidate leaves no menu: no second ⏎); `cd ~/` Tab lists your (temp) home; `echo --prefix=/us` Tab gives `--prefix=/usr/`; `echo ${X:-/us` Tab completes inside the default.

5. **Tab with carapace** (if `carapace` is installed): `git checkout ` Tab shows branches; `ls -` Tab shows options. Without it: no error, paths only.

6. **Capture flags.** `x = $(ls |-` Tab offers `e` and `O` only; `![make |-oe` Tab offers nothing.

7. **Auto-suggest and ^R.** Run `echo hello` and `echo other`. At the prompt type `ec`: a grey `ho other` follows; ArrowRight accepts it. Ctrl+u, then Ctrl+r and `hel`: `echo hello` is found; Enter runs it at once. Ctrl+u, `ec`, Alt+ArrowRight: `echo ` is taken (one word of the suggestion); Ctrl+u, `ec`, ArrowUp: the last `echo` entry, not the last entry.

8. **Background job and its notice.** `sleep 2 &` ⏎ prints `[1] PID`. `jobs` ⏎ lists it as `[1]+  Running                 sleep 2 &`. After two seconds, press Enter on an empty prompt: `[1]+  Done                    sleep 2` appears above the prompt. `@ $?` is unchanged by it.

9. **^Z, `jobs`, `fg`, ^D with stopped jobs.** `sleep 30` ⏎, Ctrl+z: `Stopped` and the prompt. `jobs` prints `[1]+  Stopped                 sleep 30`. Ctrl+d: `There are stopped jobs.` and the shell stays; `fg` ⏎ prints `sleep 30` and resumes it; Ctrl+c ends it, and `@ $?` shows `<returncode=130>`. Run `sleep 30` and Ctrl+z again, then Ctrl+d twice: the second leaves.

10. **^C during `sleep` (status 130).** `sleep 30` ⏎, Ctrl+c: `^C` and the prompt; `@ $?` shows `<returncode=130>`. ^C at an empty prompt or in a typed line clears the line. A background `sleep 30 &` survives a ^C.

11. **Markers in the toolbar** (real terminal only). `cd nosuch/` Tab: a line at the bottom says why (`paths: No such file or directory: nosuch/`); the next key removes it. `x = os.pa` Tab (no `import os`): "`os` is not defined".

12. **Full-screen program.** `less /etc/passwd` ⏎: it takes the screen; `q` returns to the prompt, intact. Same for `vim` or `htop`.

13. **A multi-line block.** Type `for i in range(2):` ⏎: the next line is indented by four spaces and has no prompt text (⏎ again on that still-empty line keeps four spaces, not eight). `$ echo item @(i)` ⏎, then an empty ⏎: the block runs (`item 0`, `item 1`). Also `echo a |` ⏎ continues the line; `echo "a` ⏎ continues inside the quote.

14. **A pasted block** (bracketed paste; type it as one `agent-tui type` with the newlines). Paste `for i in range(2):` / `    $ echo p @(i)` / (empty line): it lands as one input without running per line; ⏎ runs it.

15. **Errors.** `nosuch` ⏎: one line `xoxo: nosuch: command not found`, and `@ $?` shows `<returncode=127>`. `@ 1/0` ⏎ shows a traceback, then `@ $?` shows `<returncode=1>`. `ls {a,b}` ⏎ shows a syntax error with carets and does not change `$?`. `if True:` ⏎ `    $(false)` ⏎ ⏎ shows ``xoxo: the output of `$(…)` is not used``; `@if True: 1` ⏎ shows ``xoxo: `@ ` needs a space before `if```.

16. **rc file and the prompt callable.** Put in `$T/c/xoxo/rc.xo`:

        from xoxo.config import config
        config.prompt = lambda: "[" + $(echo p) + "]$ "

    Start: the prompt is `[p]$ `; `false` ⏎ then `@ $?` ⏎ still shows `<returncode=1>`. An rc with a mistake (`ls {a,b}`) is reported with its path and the shell starts.

17. **Starship** (if installed): `config.prompt = lambda: $(starship prompt --status=@($?.returncode))` in the rc: the starship prompt shows, and after `false` it shows the failing status. With `config.right_prompt = lambda: $(starship prompt --right --status=@($?.returncode))` too: the right prompt shows on the right of the first line and disappears when the input reaches it.

18. **Hang-up.** `x = $(echo a)` ⏎, `sleep 60` ⏎, then close the terminal (or `agent-tui kill`). In another shell: no `sleep 60` is left running and `$T` holds no `xoxo-*` entry.

19. **Highlighting** (check the ANSI codes in `agent-tui screenshot`, the exact colors are the style's). Type `ls -la | grep py` without Enter: `ls` and `grep` carry the command style (bold green), `-la` and `py` are plain, `|` has the operator style. Ctrl+u, then `x` and ` = 1`: `x` is plain (a Python name) once `=` comes, and was in the command style before it. Ctrl+u, then `echo e> f`: `e>` carries the error style. Press Enter on `echo hi`: it runs as before. Add `config.highlight = False` to `$T/c/xoxo/rc.xo` and restart: the same lines are plain.

20. **Python completion through jedi.** Type `from pathlib import Path` ⏎, then `Path("x").re` Tab: the menu (or the completed word) shows `read_bytes`, `read_text`, `readlink`, `relative_to`, `rename`, `replace`; the first Tab may take about a second in the first minute of a session. `@ "a b".upper().sp` Tab shows `split`, `splitlines`. `rows = [Path("x")]` ⏎, `@ rows[0].pa` Tab shows `parent`, `parents`, `parts`. `@ $(ls).split()[0].st` Tab shows `startswith`, `strip`. `ls |> .splitlines() |> x => x[0].st` Tab shows `startswith`, `strip`; `@ "a" |> len
    |> .bit` Tab shows `bit_length`, `bit_count`.
    `class K: pass` ⏎ (not importable), `k = K()` ⏎, `@ k.m().a` Tab shows nothing in the menu and, in a real terminal, ``python: `k` cannot be inferred`` in the toolbar. Add `config.jedi = False` to `$T/c/xoxo/rc.xo` and restart: `Path("x").re` Tab offers nothing (toolbar: `python: jedi is off`), while `import os` ⏎, `@ os.pa` Tab still offers `path`, `pardir`, … `$T/ca/xoxo/jedi` exists and nothing was written under the real home.

21. **Smart case**. In a directory with `myfile.txt` and `MYFILE.md`: `ls myfile` Tab completes to `myfile.txt` (the exact-case name first; Tab again moves to `MYFILE.md`); `ls MYFI` Tab completes to `MYFILE.md` only; with `carapace` present `cat myfil` Tab finds `MYFILE.md` too (and `@ ⇥` has no `events`, `printx`, …). `echo $path` Tab offers `PATH`. `cd /tmp` ⏎, `cd -` ⏎ prints `/tmp`'s predecessor and `pwd` agrees.

22. **Clause lines in Python's columns** (M9, M12). `if False: for f in []: pass` Shift+Enter `else: print("if")` ⏎ prints `if` (the `if`'s `else`). `if True: for f in []: pass` Shift+Enter, then nine spaces (the column of `for`) and `else: print("loop")` ⏎ prints `loop`; at another column the error is ``this `else` lines up with no header``. `if True: if False: print(1) else: print(2)` ⏎ prints `2`. `@ if False: print(1)` Shift+Enter `else: print(2)` ⏎ shows ``this `else` lines up with no header`` with the hint ``the `if` of line 1 starts at column 2``; with two spaces before `else` it prints `2`. `with open("/etc/hostname") as fh: for line in fh:` ⏎ starts the next line under `for` plus four (column 38 here, the width of the line up to `for`, plus four); `print(line.strip())` ⏎ ⏎ prints the host name. `if a: else: b()` shows `else` underlined red while typing and, on Enter, ``xoxo: `else` starts its own line``; `if a: $ make else: echo no` shows the error that `else` cannot be used unquoted in a `$ ` command that follows Python code on its line. A clause line does not end with a colon, so one ⏎ runs the input (a second one only shows a new prompt).

23. **Names bound by a header**. `from pathlib import Path` ⏎, `ps = [Path("x")]` ⏎, `for p in ps: p.na` Tab completes `name`.

24. **Enter in the middle of a line**. Type `echo abc`, ArrowLeft twice, ⏎: `abc` is printed. Type `echo a`, Shift+Enter, `echo b`, ArrowUp, ⏎: a third line starts (text is below the cursor), nothing runs; Alt+Enter instead runs both lines. `if a:` Alt+Enter shows the error for the empty block. Shift+Enter needs a terminal that sends modifyOtherKeys or the kitty form (xonsh's keyboard shortcuts page).

25. **`source`**. With a file `f.xo` holding `Y = 3`: `source f.xo` ⏎, `@ Y` ⏎ shows `3`. In a project with `.venv`: `source .venv/bin/activate` ⏎ shows an error and the line ``hint: `source-bash .venv/bin/activate` runs a bash file, `source-xonsh .venv/bin/activate` a xonsh one``; `source-bash .venv/bin/activate` ⏎, then `which python` shows the `.venv` one.

26. **atuin** (M13). Needs the real `atuin`; the rc file in the temp config holds the lines of `docs/interactive.md` ("atuin": `XSH.builtins.execx($(atuin init xonsh --disable-up-arrow))`). Type `echo $HOME` first (the temp one). `echo one` ⏎, `false` ⏎; then, with the same `env` variables, `atuin history list --cmd-only` shows both and `atuin search --format '{exit} {command}' false` shows `1 false`. Ctrl+r, `one`, ⏎: `echo one` runs. Ctrl+r, `false`, Tab: `false` is in the buffer, not run. Up still walks xoxo's history by prefix. The real atuin database's mtime proves nothing either way: an agent's own shell (zsh with atuin's hook) writes it at each of its commands. The evidence is `echo $HOME` and the rows in `$T/d/atuin`. Automated: `tests/e2e/test_pty.py::test_atuin_records_each_input_with_its_status` (real atuin, skipped without it) checks the recorded statuses.

27. **Bash habits** (M14). Type `echo $HOME` first (the temp one). Each line below is an error with one message and one `hint:` line, and the next prompt comes: `for f in *; do echo $f; done` ⏎ → "bash's `for … do … done` is not xoxo", `hint: for f in …: $ echo @(f)`; `if [ -f x ]; then echo y; fi` ⏎ → "bash's `if … then … fi` is not xoxo", `hint: if $ test -f x: …`; `cat <<EOF` ⏎ → "there are no heredocs", the `<<<` hint; `echo $((1+2))` ⏎ → `1+2: command not found`, ``hint: write arithmetic as `@(1+2)` ``; `@ d = {"a": 1}` ⏎, `d["a"]` ⏎ → `d[a]: command not found`, ``hint: `d` is a Python name: `@ ` before the line for its value``. A valid line with the same words (`echo for do done`, `echo '$((1+2))'`) runs. Automated: `tests/compiler/test_bash_forms.py`, `tests/e2e/test_pty.py` (the `if [` and `$((` rows).

28. **A line wider than the screen** (T27.2). Run with `agent-tui run --cols 30 --rows 12` and `--no-rc`; type `echo $HOME` first (the temp one). Type `echo aaaaaaaaaaaaaaaaaa bbbbbbbbbbbbbbb cccc |` ⏎ then `echo 111111111111111111111111111111 2222` without ⏎: the screen shows `xoxo$$ echo aaaaaaaaaaaaaaaaaa` on one row and ` bbbbbbbbbbbbbbb cccc |` (the blank first) on the next, then `       echo 111111111111111111` (seven blanks: the continuation line) and `111111111111 2222` at column 0. ⏎ prints `111111111111111111111111111111 2222`. ArrowLeft back over a wrap boundary and typing a letter there puts it where the cursor shows. Kill the session; no `xoxo-*` left in `$T`.

29. **Mode marks.** The two characters after `xoxo` are the statement's mode and the cursor's. Type each, look, Ctrl+u: nothing, `ls `, `impor` and `import` show `$$`; `@ `, `import `, `x = ` and `print(` show `@@`; `x = $(` shows `$$`; `echo a \` ⏎ `@(` shows `$@`. `if True:` ⏎ shows `@@`; then `$ ` shows `$$`. ArrowLeft and ArrowRight change the second mark without typing. With scenario 17's Starship line followed by `+ "{statement_mode}{cursor_mode} "`, the same, with no flicker.

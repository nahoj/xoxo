# Real code to debate the language with

Found on GitHub on 2026-12-27. "xoxo:" outcomes were reproduced on reduced forms with xoxo 0.1.0 in a temporary HOME, not on the whole scripts. "bash, zsh:" is the same line written in shell, run with bash 5.3 and zsh 5.9 without rc files. The `.py` files are not xoxo code: they show what porting or pasting them would do.

## Bare names that are also env vars

### `EDITOR = …` in an rc file

[HackTheOxidation, rc.xsh L16](https://github.com/HackTheOxidation/dotfiles/blob/d280550896327354954b11e7ec313e1d7d1c6386/.config/xonsh/rc.xsh#L12-L16)

```python
# Set bat as the default man-pager.
MANPAGER = "sh -c 'col -bx | bat -l man -p'"

# Sets the editor
EDITOR = "emacsclient -c -a emacs"
```

- xonsh: a Python variable only. Commands keep the old `$EDITOR`: the comment's intent is not met.
- xoxo: commands get it **if `EDITOR` was inherited**, else not.
- bash, zsh: as xoxo (`EDITOR=…` without `export`).

Same for `MANPAGER`: `man` sees it only if exported, so in xonsh the line does nothing, and in xoxo and bash only if `MANPAGER` was already in the environment.

To debate: xoxo follows bash, so a line of rc works or not according to the parent environment.

### `PWD = …` then `cd @(PWD)`

[rmw-lib/rust_tmpl, build.xsh L11-L13](https://github.com/rmw-lib/rust_tmpl/blob/990af21139fe402be7f4bb66e14f774bfe04cb82/build.xsh#L11-L13) (same lines in 2 other repos)

```python
PWD = dirname(abspath(__file__))

cd @(PWD)
```

- xonsh: goes to the script's directory.
- xoxo: stays where it was, silently. `$PWD` is re-synced on read (decision 143), so the value is lost before `cd` sees it.
- bash, zsh: `PWD=/usr; cd "$PWD"` goes to `/usr` (until the `cd`, `$PWD` says `/usr` and `pwd` the real directory).

To debate: an error or a warning on assigning `PWD`.

### A local `CFLAGS` in a function

[tacaswell/build_the_world, `numpy_build` L263-L272](https://github.com/tacaswell/build_the_world/blob/b0cbf445f6b8dd2a3bf6d9d41568f7de50e43c84/build_py_env.xsh#L257-L278)

```python
    CFLAGS = (" -Wall -O2 -pipe -fomit-frame-pointer  "
              ...
              )
    # CFLAGS = ""
    print($CFLAGS)
    with ${...}.swap(CFLAGS=CFLAGS):
        ret = !(python -m build --no-isolation @(MESON_LAPACK.split()) .)
```

- xonsh: prints the inherited `$CFLAGS`.
- xoxo: prints the local. Commands still get the inherited one until exported.
- bash, zsh: `local CFLAGS=-O2` prints the local. With an inherited `CFLAGS`, commands get `-O2` in bash (the local keeps the export) and nothing in zsh: three behaviours with xoxo's.

This one argues for xoxo too: the `swap` is `local -x CFLAGS = …`.

### `TZ`, `HOME`, `USER` as Python constants

[wmayner/dotfiles, tmux-search L48-L55](https://github.com/wmayner/dotfiles/blob/ad91f193401ffa2ef78fe9c2ad16787f3e669d11/bin/tmux-search#L48-L55); same `TZ` in [srgvg/dotfiles, forge-activity L17](https://github.com/srgvg/dotfiles/blob/85360d56b588af329c7eab8e6ba1892b587577f0/bin/forge-activity#L17)

```python
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # very old Python: show the transcript's UTC times
    TZ = None

HOME = os.path.expanduser("~")
USER = os.environ.get("USER", "")
```

- xoxo, `TZ = ZoneInfo(…)`: every later command fails (`$TZ: a ZoneInfo has no text form; a command cannot receive it`). `subprocess.run` is not affected.
- `TZ = None` unsets the user's `TZ` for commands (from the docs, not run).
- `USER = os.environ.get("NOPE", "")` gives children an empty `USER`: a fallback value is exported.
- bash, zsh: `TZ=Asia/Seoul` without `export` changes nothing for commands if `TZ` was not inherited; xoxo exports it anyway (`TZ`, like `LANG`, acts at once). `USER=""` with an inherited `USER` empties it for children, as in xoxo.

`TZ = ZoneInfo(…)` is very common Python.

### Other names that change the shell

- [margonomia, stats.py L10](https://github.com/brun0ne/margonomia/blob/11503e88e05ac97629fdcee5f1ee68a2d0593eca/webserver/stats.py#L10): `PATH = "/home/ec2-user/margonomia/"`; also [watchdog.py L5](https://github.com/heavilydoped1/tubitak/blob/66ea272c44f63cffab69bdde03d4518eec0a5e0b/watchdog.py#L5). xoxo: `ls: command not found`.
- [AgentVerse-OS, shots.py L9](https://github.com/agentverse-os/AgentVerse-OS/blob/9cf7afae6797ba0024f9730846f993fae5367f8b/scripts/demo/shots.py#L9): `LANG = sys.argv[3] if len(sys.argv) > 3 else "en"`. xoxo: `warning: LANG: cannot change locale (en)`, and commands get `LANG=en`.
- bash, zsh: `PATH=…` breaks `ls` the same way. `LANG=en` reaches commands only if `LANG` was inherited (xoxo: always), with no warning in the run.
- `HOME = <another directory>` moves `~`. The usual [`HOME = path.expanduser('~')`](https://github.com/santagada/xontrib-powerline/blob/7307f7c35e3e163e66f6c57adf66b99c81da3306/xontrib/powerline.xsh#L32) is harmless.
- bash, zsh: `HOME=/usr` moves `~` too.

### How common

Among about 800 `.xsh` and rc files, a search for Python bindings of some 50 usual env names hit a dozen repos at most: `BRANCH`, `CFLAGS`, `DEBUG`, `EDITOR`, `HOME`, `PROJECT`, `PROMPT`, `PWD`, `TARGET`, `USER`. The sample was picked by search queries, so this is no frequency estimate. Not searched: names read without ever being assigned (the forgotten-variable case).

## Coconut `|>` on system work

Real shell-like Coconut is scarce: I found no script chaining several processes with `|>`.

[evhub/minecraft-server-tools, install_client.coco L195](https://github.com/evhub/minecraft-server-tools/blob/17808531c96071bc3aa93b29e57624aaee999b80/minecraft_server_tools-source/install_client.coco#L195) (the closest to `$(…)`)

```coconut
paths = launch_server.get_cmd_output([where_cmd, "javaw"])
...
path = (
    paths
    |> .splitlines()
    |> .$[0]
    |> .strip()
)
```

xoxo: `path = $(which javaw) |> it.splitlines()[0].strip()`

[evhub/cards-against-humanity, game.coco L7-L9](https://github.com/evhub/cards-against-humanity/blob/7c67fa862c2a2548519f36d95ad63515f3670331/cah/game.coco#L7-L9)

```coconut
all_files = cards_dir |> os.listdir
white_files = all_files |> filter$(.endswith("a.txt")) |> tuple
black_files = all_files |> filter$(.endswith("q.txt")) |> tuple
```

[joeystevens00/rsync-cron, backup_cron.coco](https://github.com/joeystevens00/rsync-cron/blob/ac8d006ed6fd236b89afc61cea67699558b36722/backup_cron.coco#L103)

```coconut
debug_mode = os.environ.get('BACKUP_DEBUG') ?? '0' |> x -> int(x)
...
subprocess.check_output(rsync_args, stderr=subprocess.STDOUT).decode('utf-8') |> debug
```

[evhub/bbopt, util.coco L21](https://github.com/evhub/bbopt/blob/eb1fdc40acf97fecf2b1c621b102913bb0785aaa/bbopt-source/util.coco#L21)

```coconut
def norm_path(path) =
    (path
    |> os.path.expanduser
    |> os.path.abspath
    |> os.path.realpath
    |> os.path.normcase)
```

[evhub/coconut-prelude, test_layout.coco L73](https://github.com/evhub/coconut-prelude/blob/bf59964bea96db8e397f3d96b080366d15d427b3/prelude-source/tests/test_layout.coco#L73)

```coconut
subprocess.run([sys.executable, "-c", IMPORT_EACH, *names], capture_output=True, text=True, cwd=cwd) |> (
    result => result.stdout + result.stderr
)
```

### What they use that xoxo lacks

Over the 64 `.coco` files of the sample (Haskell ports and generated test generators left out), occurrences (files):

- lambdas `->` `=>`: 322 (29)
- `|>`: 257 (34), of which `|> .method`: 20 (10)
- partial `f$(…)`: 133 (26)
- `|*>`: 8 (3); `..>`: 5 (4); `.$[…]`: 5 (5); `<|`: 0

So partial application is the big gap; `it` covers most uses (`all_files |> [f for f in it if f.endswith("a.txt")]`). Decision 148 excludes `f$(` for its clash with `$(`.

## Other libraries adding `|>`

Not exhaustive.

- [smacke/pipescript](https://github.com/smacke/pipescript): IPython/Jupyter extension, `|>` with a `$` placeholder (`lst |> sorted($, reverse=True)`), plus `*|>`, `|>>` (assign mid-pipe). Active. The serious one.
- [PsychicPlatypus/pypeline](https://github.com/PsychicPlatypus/pypeline): preprocessor for `|>` and `<|`; toy, 2023.
- [mkhan45/python_pipe](https://github.com/mkhan45/python_pipe): abandoned proof of concept.
- [not-the-ccp/cpython-pipeline-impl-b](https://github.com/not-the-ccp/cpython-pipeline-impl-b): experimental CPython with `|>` and a mandatory `$`.

Pipes spelled otherwise: [Pipe](https://github.com/JulienPalard/Pipe) (`|`), [pipeop](https://github.com/robinhilliard/pipes) (`>>`).

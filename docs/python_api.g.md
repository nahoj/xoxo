# Python API

*Generated from the docstrings by `tools/gen_api.py`; do not edit. Edit them, then run `uv run python tools/gen_api.py`.*

## `Result`

What `![…]`, `$ cmd` as a value, `j.wait()` and `$?` give. `from xoxo import Result`. Which streams it holds: [capture flags](language/reference.md#capture-flags). Adding a converter (`from xoxo import converter`): [converters](language/reference.md#converters).

What a pipeline returns. True when it succeeded (`returncode` is 0); never equal to an int or str.

`out` and `err` are the captured streams, decoded and not stripped, `raw_out` and `raw_err` the bytes; reading one that was not captured is an error, not None. The names follow xonsh's `CommandPipeline` and Python's `CompletedProcess`.

Converters read stdout as a value: `.json()`, `.lines()` and the others below, and the user's own (`@converter`). They raise `CommandError` when the command failed.

```xoxo
r = ![git rev-parse --abbrev-ref HEAD |-o]
if r: print("on", r.out.strip())
for path in ![git ls-files |-o].paths(): print(path.suffix)
```

### `returncode`: `int`

The exit status of the last command; a signal `n` is 128+n.

### `pipestatus`: `tuple[int, ...]`

The exit status of every command of the pipeline.

### `cmd`: `str`

The pipeline as messages show it.

### `argv`: `tuple[str, ...]`

The last command's words, aliases resolved: what `parse` reads.

### `raw_out`: `bytes`

The captured stdout as bytes; an error when it was not captured, or was streamed.

### `raw_err`: `bytes`

The captured stderr as bytes; an error when it was not captured.

### `out`: `str`

The captured stdout, decoded; an error when it was not captured.

### `err`: `str`

The captured stderr, decoded; an error when it was not captured.

### `check_returncode(ok: Container[int] = (0,))` → `None`

Raise `CommandError` when the exit status is not in `ok`, the whole list of those accepted (by default, success only).

```xoxo
r = ![grep -c TODO notes.txt |-o]
r.check_returncode(ok=(0, 1))     # raises on 2, as `$ grep …` would
print(r.out if r else "none")
```

### `parse(parser: str | None = None)` → `object`

The output as a list or dict, by jc: the parser named, or the one jc's magic syntax picks for `argv`. An error when stdout was not captured, when no parser fits, or when jc is not installed.

### `json()` → `Any`

Stdout parsed as one JSON value.

### `jsonl()` → `list[Any]`

Each line of `lines` parsed as JSON; blank lines are skipped.

### `lines()` → `list[str]`

Stdout cut into lines, without their newline.

### `path()` → `Path | None`

The first line as a `Path`, not stripped; `None` when there is no output or that line is empty.

### `paths()` → `list[Path]`

Each line as a `Path`, not stripped; empty lines are skipped.

### `yaml()` → `Any`

Stdout parsed as one YAML document, by PyYAML's `safe_load`. PyYAML does not come with xoxo: without it, an `ImportError`.

### `toml()` → `dict[str, Any]`

Stdout parsed as a TOML document.

### `xml()` → `ElementTree.Element[str]`

Stdout parsed as XML: its root `Element`, by `xml.etree.ElementTree`.

## `Job`

What `!(…)` gives. `from xoxo import Job`. How it runs: [background](language/reference.md#background).

A background pipeline (`p &`, `!(p)`). It is not a `Result`: its truth value and the `Result` attributes are errors whose hint is `.wait()`, so that no wait is hidden in an attribute access.

```xoxo
tests = !(make test)
make lint
if not tests.wait(): print("tests failed")
```

It has the converters of a `Result`: `lines`, `jsonl` and `paths` give their values as the output arrives, the others wait for the job.

### `cmd`: `str`

The pipeline as messages show it.

### `pid`: `int | None`

The last process's pid, as bash's `$!`; None when the pipeline started none of its own (callable aliases run inside the shell). It is kept after the wait, when the system may have given it to another process.

### `done`: `bool`

Whether the job has ended; reading it does not wait.

### `wait()` → `Result`

Read the job's captured streams to their end, wait for it and return its `Result`; calling it again is harmless. Until then, or `lines` and the like, nothing reads them, and a job that fills a pipe is blocked.

### `chunks()` → `Generator[bytes]`

The job's stdout in bytes, as it arrives, none of it kept; then waits for the job and raises `CommandError` if it failed, as `$(…)` does. Closed early, it ends the job's processes and waits for them, raising nothing. One reader per job.

### `lines()` → `Iterator[str]`

`chunks` cut into lines, decoded, without their newline.

```xoxo
for line in !(tail -f log).lines():
    if "ready" in line: break  # ends tail
```

### `jsonl()` → `Iterator[Any]`

`lines` parsed as JSON, one by one; blank lines are skipped.

### `paths()` → `Iterator[Path]`

`lines` as `Path`s, not stripped; empty lines are skipped.

### `json()` → `Any`

`.wait().json()`: the whole output as one JSON value.

### `path()` → `Path | None`

`.wait().path()`: the first line as a `Path`.

### `yaml()` → `Any`

`.wait().yaml()`: the whole output as YAML.

### `toml()` → `dict[str, Any]`

`.wait().toml()`: the whole output as TOML.

### `xml()` → `ElementTree.Element[str]`

`.wait().xml()`: the whole output as XML.

## `CommandError`

`from xoxo import CommandError`. Where a failure raises: [failure of a command](language/reference.md#failure-of-a-command).

A failed command where failure is an error (`$(…)`, `|>`, scripts). A `CalledProcessError`, so that Python code that handles one handles this, with its `returncode`, `cmd`, `stdout` and `stderr`.

```xoxo
try: head = $(git rev-parse HEAD)
except CommandError as e: print("no commit:", e.returncode)
```

### `result`: `Result`

The `Result` of the failed command.

### `exit_status`: `int`

What a script or a stage that this error stops exits with: `returncode`, but 1 when that is 0 (refused by `check_returncode(ok=…)`).

## The session object `@.`

Written where a Python value can start, with no import. Its rules: [the session object](language/reference.md#the-session-object-).

xoxo's session object, in the spelling that Xonsh uses. It is read-only, and nothing of Xonsh's own session is reachable from it.

### `env`: `EnvView`

The environment: a mapping of names to values.

### `imp`: `InlineImporter`

Inline import: `@.imp.NAME` is the module `NAME`, imported on the spot, as are its submodules.

```xoxo
data = @.imp.json.loads(text)
```

### `lastcmd`: `Result`

The last command's `Result`, as `$?`.

## The environment `@.env`

What `@.env` gives. Shell variables and `$NAME`: [variables](language/reference.md#variables).

The shell's variables, as `$NAME` outside a function: a `MutableMapping` (`[]`, `get`, `in`, `del`, iteration), with two methods of Xonsh's environment.

### `swap(**values: object)`

Export the variables for the duration of the block, in the running thread. On exit, also on an exception, each one has the value it had before, or is unset if it was.

```xoxo
with @.env.swap(LC_ALL="C"): $ sort names.txt
```

### `help(name: str)` → `None`

Print the documentation of the variable `name`.

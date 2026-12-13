# Performance against bash, zsh and nushell

Execution speed is not optimized (architecture, Principles). This page measures where xoxo stands, and when it is faster: when Python in the shell replaces an external program.

Measured 2026-12-13 at commit 61c598f, on Linux (8 cores), with bash 5.3, zsh 5.9 and nushell 0.117. Each snippet runs in a loop inside one shell process, timed by the shell; the best of 3 runs. Start-up is not included. To reproduce: `uv run python tools/bench_vs_shells.py [CASE-PREFIX…]`; its source holds the exact snippets.

## Start-up

`xoxo -c true` takes about 0.4 s; `bash -c true` 2 ms; `zsh -fc true` 20 ms. 0.4 s is the cost of about 150 external commands in bash.

## Common operations

| Operation | bash | zsh | nu | xoxo |
|---|---|---|---|---|
| Run an external (`/bin/true`) | 0.6 ms | 0.7 ms | 1.1 ms | 2.7 ms |
| Capture an external, `$(/bin/echo hi)` | 2.4 ms | 2.4 ms | 2.8 ms | 13 ms |
| `echo hi` to `/dev/null` | 6 µs | 4 µs | | 8 ms |
| `[ -f f ]` | 3 µs | 3 µs | 6 µs | 8 ms |
| Two-stage pipe, `echo hi \| tr a-z A-Z` | 3.0 ms | 3.0 ms | 4.4 ms | 14 ms |
| Three-stage pipe, `echo hi \| cat \| cat` | 3.8 ms | 3.9 ms | 5.8 ms | 118 ms |
| Glob 2000 files into a list | 0.9 ms | 0.7 ms | 4.6 ms | 4.3 ms |
| `**/*.py` in the Xonsh repository | | 3.0 ms | 76 ms | 5.6 ms |
| `cd d; cd ..` | 11 µs | 11 µs | 20 µs | 284 µs |
| Integer arithmetic, a function call | 2–3 µs | 1–7 µs | 1–3 µs | 0.1 µs |

- A command costs xoxo 3 to 15 ms, five times bash. This is not felt at the prompt; it adds up in a loop.
- `echo` and `test` are programs in xoxo, builtins in bash, zsh and nu. Python's `print` and `os.path.isfile` take under 2 µs.
- A pipeline whose next-to-last stage is still running when the last one ends costs about 100 ms more (three stages above; `sleep 0.005 | cat` takes 117 ms). It is Xonsh's: its `PrevProcCloser` thread polls every `min(1000 × $XONSH_PROC_FREQUENCY, 0.1)` s, and the last stage gets end of file only once that thread has closed the shell's copy of the pipe. `$XONSH_PROC_FREQUENCY = 1e-5` brings it down to about 10 ms.

## An external tool against the shell itself

In bash and zsh the easy way to do many small tasks is an external tool: 1 to 4 ms a call, around 20 ms from xoxo. A shell builtin often exists but is little known. In xoxo, Python is as easy to write as the tool and costs microseconds. Nushell's builtins are of the same kind, usually 2 to 10 times slower than Python's.

| Task | bash, with a tool | bash builtin | nu | xoxo, Python |
|---|---|---|---|---|
| Line count, `wc -l < f` | 3.0 ms | 35 µs (`mapfile`) | 62 µs | 16 µs |
| A JSON field, `jq -r .name` | 2.4 ms | | 152 µs | 19 µs |
| A YAML field, `yq .name` | 4.9 ms | | 429 µs | 642 µs (PyYAML) |
| Float division, `bc` | 1.5 ms | (zsh: 0.8 µs) | 1.0 µs | 0.1 µs |
| Today's date, `date +%F` | 3.5 ms | 18 µs (`printf %()T`) | 4.4 µs | 1.1 µs |
| Replace by regex, `sed` | 1.6 ms | (no regex) | 5.2 µs | 1.0 µs |
| Upper case, `tr a-z A-Z` | 3.2 ms | 2.8 µs (`${s^^}`) | 1.5 µs | 0.1 µs |
| A key of a `k=v` file, `grep \| cut` | 3.3 ms | 134 µs (`while read`) | 264 µs | 12 µs |
| `basename`, `stat -c %s`, `head -n1` | 2.5–2.8 ms | 3–8 µs (some) | 1–115 µs | 0.3–10 µs |
| `grep -c` in a 100-line file | 1.1 ms | | 390 µs | 23 µs |
| Top 5 words of 1000 lines, `sort \| uniq -c \| sort -rn \| head` | 6.9 ms | | 1.2 ms | 125 µs |

The Python forms:

```xoxo
n = len(open(f).readlines())
v = json.load(open("f.json"))["name"]
d = date.today().isoformat()
t = re.sub("fo+", "bar", s)
v = next(l[6:].strip() for l in open("conf.ini") if l.startswith("key25="))
n = sum("abc" in l for l in open(f))
top = Counter(open(f).read().split()).most_common(5)
```

### In a loop

The gap is per call, so it grows with the number of calls. Counting the files that contain a word, among 2000:

- bash, `grep -q` on each file in a loop: 1.74 s.
- bash, one call, `grep -l needle files/* | wc -l`: 11 ms; in xoxo the same line takes 130 ms (the pipeline delay above).
- xoxo, `sum("needle" in open(f).read() for f in g"files/*")`: 26 ms
- nu, `glob | where {open --raw … | str contains}`: 77 ms.

Reading the EXIF date of 200 photos:

- bash, `exiftool -s3 -DateTimeOriginal "$f"` in a loop: 17 s (exiftool is a Perl program: 86 ms to start).
- one `exiftool` call on the 200 files: 0.37 s.
- xoxo: The `exif` package is the plainest to write, `exif.Image(f).datetime_original`: 19 ms, and 147 ms to import it.

## Where the external tool wins

Programs written in C win on large data, where their start-up no longer counts:

- `grep -c` in a 42 MB file: grep 81 ms; Python 185 ms; nu 3.2 s.
- Top 5 words of 1M lines: `sort | uniq -c | sort -rn | head` 159 ms; `Counter` 148 ms; nu 708 ms.
- Sum of a CSV column, 10k rows: awk 5 ms; `csv.DictReader` 12 ms; nu 13 ms.
- Files over 870 bytes among 2000: `find -size` 4.8 ms; `os.path.getsize` in Python 8 ms; nu's `ls | where size > 870b` 16 ms.

In xoxo, avoid an external tool in a loop, and a pipeline of several programs where one Python call does the work.

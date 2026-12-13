"""Time shell snippets in bash, zsh, nushell and xoxo, per iteration, startup excluded.

    uv run python tools/bench_vs_shells.py [NAME-PREFIX…]

Each snippet runs N times in a loop inside one shell process, timed by the shell itself
($EPOCHREALTIME, date now, time.time()); the best of REPS runs (env, default 3) is printed. The data
(2000 small files, a 42 MB file, …) is generated once in a temp directory. Results:
`docs/technical/performance.md`.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XOXO = str(ROOT / ".venv" / "bin" / "xoxo")
XONSH_SRC = str(ROOT.parent / "xonsh")  # a source tree for the `**` rows
REPS = int(os.environ.get("REPS", "3"))


def make_data(d: Path) -> None:
    if (d / "done").exists():
        return
    rnd = random.Random(1)
    words = [
        "".join(rnd.choice("abcdefghij") for _ in range(rnd.randint(3, 6)))
        for _ in range(5000)
    ]
    (d / "files").mkdir(parents=True, exist_ok=True)
    for i in range(2000):
        lines = [
            " ".join(rnd.choices(words, k=8))
            + ("needle" if i % 10 == 0 and j == 5 else "")
            for j in range(20)
        ]
        (d / f"files/f{i:04}.txt").write_text("\n".join(lines) + "\n")
    with open(d / "big.txt", "w") as f:
        for _ in range(1_000_000):
            f.write(" ".join(rnd.choices(words, k=8)) + "\n")
    (d / "small.txt").write_text(
        "".join(" ".join(rnd.choices(words, k=8)) + "\n" for _ in range(100))
    )
    (d / "words.txt").write_text(
        "".join(rnd.choice(words[:2000]) + "\n" for _ in range(1_000_000))
    )
    (d / "words_small.txt").write_text(
        "".join(rnd.choice(words[:200]) + "\n" for _ in range(1000))
    )
    (d / "f.json").write_text(
        json.dumps({"name": "xoxo", "deps": [{"n": k} for k in range(50)]})
    )
    (d / "data.csv").write_text(
        "name,v\n" + "".join(f"r{k},{rnd.random():.4f}\n" for k in range(10000))
    )
    (d / "f.yaml").write_text(
        "name: xoxo\ndeps:\n"
        + "".join(f"  - n: {k}\n    v: '{k}.0'\n" for k in range(50))
    )
    (d / "conf.ini").write_text("".join(f"key{k}=value{k}\n" for k in range(50)))
    (d / "done").touch()


def V(shell, label, body, n, prelude=""):
    return dict(shell=shell, label=label, body=body, n=n, prelude=prelude)


def SH(label, body, n, prelude=""):
    return [V("bash", label, body, n, prelude), V("zsh", label, body, n, prelude)]


def N(label, body, n, prelude=""):
    return V("nu", label, body, n, prelude)


def C(name, *vs):
    return dict(
        name=name, variants=[x for v in vs for x in (v if isinstance(v, list) else [v])]
    )


S_PRE = 's="foo bar foo baz foo qux"'
X_S_PRE = 's = "foo bar foo baz foo qux"'

CASES = [
    # A. Common shell operations
    C(
        "A0 empty loop iteration",
        SH("(nothing)", ":", 20000),
        N("(nothing)", "", 20000),
        V("xoxo", "pass", "pass", 20000),
    ),
    C(
        "A1 run an external program",
        SH("/bin/true", "/bin/true", 500),
        N("^/bin/true", "^/bin/true", 500),
        V("xoxo", "$ /bin/true", "$ /bin/true", 200),
    ),
    C(
        "A2 echo to /dev/null",
        SH("echo hi >/dev/null (builtin)", "echo hi >/dev/null", 20000),
        V("xoxo", "$ echo hi > /dev/null", "$ echo hi > /dev/null", 200),
        V(
            "xoxo",
            "print('hi', file=f)",
            "print('hi', file=f)",
            20000,
            "f = open('/dev/null', 'w')",
        ),
    ),
    C(
        "A3 capture an external's output",
        SH("x=$(/bin/echo hi)", "x=$(/bin/echo hi)", 300),
        N("let x = (^/bin/echo hi)", "let x = (^/bin/echo hi)", 300),
        V("xoxo", "x = $(/bin/echo hi)", "x = $(/bin/echo hi)", 100),
    ),
    C(
        "A4 capture echo's output",
        SH("x=$(echo hi)", "x=$(echo hi)", 500),
        N("let x = (echo hi) (builtin)", "let x = (echo hi)", 20000),
        V("xoxo", "x = $(echo hi)", "x = $(echo hi)", 100),
    ),
    C(
        "A5 two-stage pipe",
        SH(
            "/bin/echo hi | tr a-z A-Z >/dev/null",
            "/bin/echo hi | tr a-z A-Z >/dev/null",
            300,
        ),
        N("same", "^/bin/echo hi | ^tr a-z A-Z o> /dev/null", 300),
        V("xoxo", "same", "$ /bin/echo hi | tr a-z A-Z > /dev/null", 100),
    ),
    C(
        "A6 three-stage pipe",
        SH(
            "/bin/echo hi | cat | cat >/dev/null",
            "/bin/echo hi | cat | cat >/dev/null",
            300,
        ),
        N("same", "^/bin/echo hi | ^cat | ^cat o> /dev/null", 300),
        V("xoxo", "same", "$ /bin/echo hi | cat | cat > /dev/null", 20),
    ),
    C(
        "A7 glob 2000 files into a list",
        SH("a=(files/*)", "a=(files/*)", 200),
        N("let a = (glob files/*)", "let a = (glob files/*)", 50),
        V("xoxo", 'a = g"files/*"', 'a = g"files/*"', 200),
    ),
    C(
        "A8 cd there and back",
        SH("cd files; cd ..", "cd files; cd ..", 20000),
        N("cd files; cd ..", "cd files; cd ..", 20000),
        V("xoxo", "$ cd files; cd ..", "$ cd files; cd ..", 200),
        V("xoxo", "os.chdir twice", "os.chdir('files'); os.chdir('..')", 20000),
    ),
    C(
        "A9 file test",
        SH("[ -f small.txt ]", "[ -f small.txt ]", 20000),
        N("'small.txt' | path exists", "'small.txt' | path exists", 20000),
        V("xoxo", "$ test -f small.txt", "$ test -f small.txt", 200),
        V("xoxo", "os.path.isfile", "os.path.isfile('small.txt')", 20000),
    ),
    C(
        "A10 integer arithmetic",
        SH("x=$((i*2+1))", "x=$((i*2+1))", 20000),
        N("let x = $i * 2 + 1", "let x = $i * 2 + 1", 20000),
        V("xoxo", "x = i*2+1", "x = i*2+1", 20000),
    ),
    C(
        "A11 function call",
        SH("f() { x=1; }; f", "f", 20000, prelude="f() { x=1; }"),
        N("def f [] { let x = 1 }; f", "f", 20000, "def f [] { let x = 1 }"),
        V("xoxo", "def f(): x = 1; f()", "f()", 20000, "def f():\n    x = 1"),
    ),
    # B. An external tool against the shell itself
    C(
        "B1 basename",
        SH('b=$(basename "$f")', 'b=$(basename "$f")', 300, prelude="f=/a/b/c.txt"),
        SH("b=${f##*/}", "b=${f##*/}", 20000, prelude="f=/a/b/c.txt"),
        N(
            "$f | path basename",
            "let b = ($f | path basename)",
            20000,
            "let f = '/a/b/c.txt'",
        ),
        V(
            "xoxo",
            "b = $(basename @(f))",
            "b = $(basename @(f))",
            100,
            "f = '/a/b/c.txt'",
        ),
        V(
            "xoxo",
            "b = os.path.basename(f)",
            "b = os.path.basename(f)",
            20000,
            "f = '/a/b/c.txt'",
        ),
    ),
    C(
        "B2 count the files containing 'needle' among 2000",
        SH(
            "loop of grep -q",
            'n=0; for f in files/*; do grep -q needle "$f" && n=$((n+1)); done',
            1,
        ),
        SH("grep -l needle files/* | wc -l", "n=$(grep -l needle files/* | wc -l)", 20),
        N("same pipeline", "let n = (^grep -l needle ...(glob files/*) | ^wc -l)", 10),
        N(
            "glob | where {open --raw | str contains} | length",
            "let n = (glob files/* | where {|f| open --raw $f | str contains needle} | length)",
            3,
        ),
        V("xoxo", "same pipeline", "n = $(grep -l needle files/* | wc -l)", 10),
        V(
            "xoxo",
            "same, /usr/bin/grep",
            "n = $(/usr/bin/grep -l needle files/* | wc -l)",
            10,
        ),
        V(
            "xoxo",
            "sum('needle' in open(f).read() for f in g\"files/*\")",
            "n = sum('needle' in open(f).read() for f in g\"files/*\")",
            20,
        ),
    ),
    C(
        "B3 line count, 100 lines",
        SH("n=$(wc -l < small.txt)", "n=$(wc -l < small.txt)", 300),
        V(
            "bash",
            "mapfile -t a < small.txt; n=${#a[@]}",
            "mapfile -t a < small.txt; n=${#a[@]}",
            5000,
        ),
        N(
            "open small.txt | lines | length",
            "let n = (open small.txt | lines | length)",
            5000,
        ),
        V(
            "xoxo",
            "n = $(wc -l < small.txt) |> int",
            "n = $(wc -l < small.txt) |> int",
            100,
        ),
        V(
            "xoxo",
            "n = len(open('small.txt').readlines())",
            "n = len(open('small.txt').readlines())",
            5000,
        ),
    ),
    C(
        "B4 a JSON field",
        SH("v=$(jq -r .name f.json)", "v=$(jq -r .name f.json)", 200),
        N("open f.json | get name", "let v = (open f.json | get name)", 5000),
        V(
            "xoxo",
            "v = json.load(open('f.json'))['name']",
            "v = json.load(open('f.json'))['name']",
            5000,
            "import json",
        ),
    ),
    C(
        "B5 float division",
        SH('r=$(echo "scale=3; $i/7" | bc)', 'r=$(echo "scale=3; $i/7" | bc)', 200),
        V("zsh", "(( r = i / 7.0 ))", "(( r = i / 7.0 ))", 20000),
        N("let r = $i / 7", "let r = $i / 7", 20000),
        V("xoxo", "r = i / 7", "r = i / 7", 20000),
    ),
    C(
        "B6 today's date",
        SH("d=$(date +%F)", "d=$(date +%F)", 300),
        V("bash", "printf -v d '%(%F)T' -1", "printf -v d '%(%F)T' -1", 20000),
        N(
            "date now | format date '%F'",
            "let d = (date now | format date '%F')",
            20000,
        ),
        V(
            "xoxo",
            "d = date.today().isoformat()",
            "d = date.today().isoformat()",
            20000,
            "from datetime import date",
        ),
    ),
    C(
        "B7 replace in a string",
        SH(
            "t=$(echo \"$s\" | sed 's/foo/bar/g')",
            "t=$(echo \"$s\" | sed 's/foo/bar/g')",
            300,
            prelude=S_PRE,
        ),
        SH("t=${s//foo/bar}", "t=${s//foo/bar}", 20000, prelude=S_PRE),
        N(
            "$s | str replace -a -r 'fo+' bar",
            "let t = ($s | str replace -a -r 'fo+' bar)",
            20000,
            S_PRE.replace("s=", "let s = "),
        ),
        V(
            "xoxo",
            "t = re.sub('fo+', 'bar', s)",
            "t = re.sub('fo+', 'bar', s)",
            20000,
            "import re\n" + X_S_PRE,
        ),
    ),
    C(
        "B8 upper case",
        SH(
            't=$(echo "$s" | tr a-z A-Z)',
            't=$(echo "$s" | tr a-z A-Z)',
            300,
            prelude=S_PRE,
        ),
        V("bash", "t=${s^^}", "t=${s^^}", 20000, S_PRE),
        N(
            "$s | str upcase",
            "let t = ($s | str upcase)",
            20000,
            S_PRE.replace("s=", "let s = "),
        ),
        V("xoxo", "t = s.upper()", "t = s.upper()", 20000, X_S_PRE),
    ),
    C(
        "B9 a key of a key=value file",
        SH(
            "v=$(grep '^key25=' conf.ini | cut -d= -f2)",
            "v=$(grep '^key25=' conf.ini | cut -d= -f2)",
            300,
        ),
        V(
            "bash",
            "while IFS== read -r k val …",
            "while IFS== read -r k val; do [[ $k == key25 ]] && { v=$val; break; }; done < conf.ini",
            3000,
        ),
        N(
            "open --raw | lines | parse '{k}={v}' | where k == key25",
            "let v = (open --raw conf.ini | lines | parse '{k}={v}' | where k == key25 | get v.0)",
            2000,
        ),
        V(
            "xoxo",
            "next(l[6:].strip() for l in open(…) if l.startswith('key25='))",
            "v = next(l[6:].strip() for l in open('conf.ini') if l.startswith('key25='))",
            5000,
        ),
    ),
    C(
        "B10 file size",
        SH("sz=$(stat -c %s small.txt)", "sz=$(stat -c %s small.txt)", 300),
        N("ls small.txt | get size.0", "let sz = (ls small.txt | get size.0)", 5000),
        V("xoxo", "os.path.getsize", "sz = os.path.getsize('small.txt')", 20000),
    ),
    C(
        "B11 first line",
        SH("h=$(head -n1 small.txt)", "h=$(head -n1 small.txt)", 300),
        SH("read -r h < small.txt", "read -r h < small.txt", 20000),
        N(
            "open small.txt | lines | first",
            "let h = (open small.txt | lines | first)",
            5000,
        ),
        V("xoxo", "open(…).readline()", "h = open('small.txt').readline()", 20000),
    ),
    C(
        "B12 top 5 words, 1000 lines",
        SH(
            "sort | uniq -c | sort -rn | head -5",
            "t=$(sort words_small.txt | uniq -c | sort -rn | head -5)",
            100,
        ),
        N(
            "open | lines | uniq -c | sort-by count -r | first 5",
            "let t = (open words_small.txt | lines | uniq -c | sort-by count -r | first 5)",
            500,
        ),
        V(
            "xoxo",
            "same pipeline",
            "t = $(sort words_small.txt | uniq -c | sort -rn | head -5)",
            10,
        ),
        V(
            "xoxo",
            "Counter(open(…).read().split()).most_common(5)",
            "t = Counter(open('words_small.txt').read().split()).most_common(5)",
            2000,
            "from collections import Counter",
        ),
    ),
    C(
        "B13 top 5 words, 1M lines",
        SH(
            "sort | uniq -c | sort -rn | head -5",
            "t=$(sort words.txt | uniq -c | sort -rn | head -5)",
            1,
        ),
        N(
            "open | lines | uniq -c | sort-by count -r | first 5",
            "let t = (open words.txt | lines | uniq -c | sort-by count -r | first 5)",
            1,
        ),
        V(
            "xoxo",
            "Counter(…).most_common(5)",
            "t = Counter(open('words.txt').read().split()).most_common(5)",
            3,
            "from collections import Counter",
        ),
    ),
    C(
        "B14 count lines containing 'abc', 42 MB",
        SH("n=$(grep -c abc big.txt)", "n=$(grep -c abc big.txt)", 3),
        N(
            "open | lines | where $it =~ abc | length",
            "let n = (open big.txt | lines | where $it =~ abc | length)",
            1,
        ),
        V(
            "xoxo",
            "sum('abc' in l for l in open(…))",
            "n = sum('abc' in l for l in open('big.txt'))",
            2,
        ),
    ),
    C(
        "B15 count lines containing 'abc', 100 lines",
        SH("n=$(grep -c abc small.txt)", "n=$(grep -c abc small.txt)", 300),
        N(
            "open | lines | where $it =~ abc | length",
            "let n = (open small.txt | lines | where $it =~ abc | length)",
            2000,
        ),
        V(
            "xoxo",
            "sum('abc' in l for l in open(…))",
            "n = sum('abc' in l for l in open('small.txt'))",
            5000,
        ),
    ),
    C(
        "B16 count the .py files of a source tree",
        SH(
            "find -name '*.py' | wc -l",
            f"n=$(find {XONSH_SRC} -name '*.py' | wc -l)",
            5,
        ),
        V("zsh", "a=(**/*.py); n=${#a}", f"a=({XONSH_SRC}/**/*.py); n=${{#a}}", 5),
        N(
            "glob …/**/*.py | length",
            f"let n = (glob '{XONSH_SRC}/**/*.py' | length)",
            5,
        ),
        V("xoxo", 'n = len(g"…/**/*.py")', f'n = len(g"{XONSH_SRC}/**/*.py")', 5),
    ),
    C(
        "B17 count the files over 870 bytes among 2000",
        SH("find files -size +870c | wc -l", "n=$(find files -size +870c | wc -l)", 20),
        N(
            "ls files | where size > 870b | length",
            "let n = (ls files | where size > 870b | length)",
            20,
        ),
        V(
            "xoxo",
            'sum(os.path.getsize(f) > 870 for f in g"files/*")',
            'n = sum(os.path.getsize(f) > 870 for f in g"files/*")',
            20,
        ),
    ),
    C(
        "B18 sum a CSV column, 10k rows",
        SH(
            "awk -F, 'NR>1 {s+=$2} END {print s}'",
            "t=$(awk -F, 'NR>1 {s+=$2} END {print s}' data.csv)",
            100,
        ),
        N(
            "open data.csv | get v | math sum",
            "let t = (open data.csv | get v | math sum)",
            50,
        ),
        V(
            "xoxo",
            "sum(float(r['v']) for r in csv.DictReader(open(…)))",
            "t = sum(float(r['v']) for r in csv.DictReader(open('data.csv')))",
            100,
            "import csv",
        ),
    ),
    C(
        "B19 a YAML field (PyYAML, a third-party library)",
        SH("v=$(yq .name f.yaml)", "v=$(yq .name f.yaml)", 100),
        N("open f.yaml | get name", "let v = (open f.yaml | get name)", 2000),
        V(
            "xoxo",
            "yaml.load(open(…), yaml.CSafeLoader)['name']",
            "v = yaml.load(open('f.yaml'), yaml.CSafeLoader)['name']",
            2000,
            "import yaml",
        ),
    ),
]


def script(shell, prelude, body, n, out):
    if shell in ("bash", "zsh"):
        mod = "zmodload zsh/datetime\n" if shell == "zsh" else ""
        return f'{mod}{prelude}\n_t0=$EPOCHREALTIME\nfor ((i=0;i<{n};i++)); do {body}; done\n_t1=$EPOCHREALTIME\necho "$_t0 $_t1" > {out}\n'
    if shell == "nu":
        return (
            f"{prelude}\nlet t0 = (date now | into int)\nfor i in 0..<{n} {{ {body} }}\n"
            f'let t1 = (date now | into int)\n$"($t0 / 1e9) ($t1 / 1e9)" | save -f {out}\n'
        )
    body = "\n".join("    " + line for line in body.splitlines())
    return f"import time, os\n{prelude}\n_s = time.time()\nfor i in range({n}):\n{body}\n_e = time.time()\nopen('{out}', 'w').write(f'{{_s}} {{_e}}')\n"


def run(tmp, data, env, v):
    out = tmp / "out.txt"
    path = tmp / f"case.{v['shell']}"
    path.write_text(script(v["shell"], v["prelude"], v["body"], v["n"], out))
    cmd = {
        "bash": ["bash", path],
        "zsh": ["zsh", "-f", path],
        "nu": ["nu", "-n", path],
        "xoxo": [XOXO, path],
    }[v["shell"]]
    best = None
    for _ in range(REPS):
        out.unlink(missing_ok=True)
        p = subprocess.run(
            cmd, cwd=data, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )
        if p.returncode or not out.exists():
            return f"ERR {p.returncode}: {p.stderr.decode()[-300:]}"
        s, e = map(float, out.read_text().split())
        t = (e - s) / v["n"]
        best = t if best is None else min(best, t)
    return best


def fmt(t):
    if isinstance(t, str):
        return t
    return (
        f"{t:.2f} s"
        if t >= 1
        else f"{t * 1e3:.2f} ms"
        if t >= 1e-3
        else f"{t * 1e6:.1f} µs"
    )


def main(sel):
    tmp = Path(tempfile.gettempdir()) / "xoxo-bench-vs-shells"
    data, home = tmp / "data", tmp / "home"
    home.mkdir(parents=True, exist_ok=True)
    make_data(data)
    env = dict(os.environ, HOME=str(home), LC_ALL="C")
    for c in CASES:
        if sel and not any(c["name"].startswith(x) for x in sel):
            continue
        print(f"## {c['name']}", flush=True)
        for v in c["variants"]:
            print(
                f"  {v['shell']:5} {fmt(run(tmp, data, env, v)):>10}  {v['label']}",
                flush=True,
            )


if __name__ == "__main__":
    main(sys.argv[1:])

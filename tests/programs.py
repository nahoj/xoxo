"""Programs without expectations, shared by several test modules as input (property,
highlighting and timing tests): SPEC §14 and §12 examples and mixed statements. Cases
with expectations are in `tests/cases/*.xo` (`tests/xocases.py`)."""

# SPEC §14 (examples), one statement or block per entry.
SPEC_14 = [
    "ls -la | grep py",
    "EDITOR=vim git rebase -i HEAD~3",
    "test -d build || mkdir build && cd build",
    "find . -name '*.orig' -exec rm {} \\;",
    "rg '\\bfoo\\b' src",
    "ssh user@host uptime",
    'echo "Hello $USER, you have @(len(todo)) items"',
    'echo "exit status: $?"',
    "(cd src && make)",
    "$ type ls",
    "ls -la |> .splitlines() |> len",
    "n = $(git rev-list --count HEAD) |> int",
    'git commit -m @(f"wip {n}")',
    "rm @($(fd -e pyc).splitlines())",
    "jq '.[] | .name' <| json.dumps(rows)",
    "@ rows |> json.dumps |$ jq '.[] | .name'",
    "root = $(cd @(d) && git rev-parse --show-toplevel)",
    'for f in Path("src").rglob("*.py"): $ wc -l @(f)',
    'if $ git diff --quiet: print("clean")',
    "while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)",
    "r = ![-oe make -j8]",
    "if not r: print(r.err)",
    "![-e make -j8].err.splitlines() |> len",
    "j = !(make -j8)",
    # M9: one-line nested blocks
    "with open(p) as fh: for line in fh: print(line.rstrip())",
    'for f in Path("src").rglob("*.py"): if f.stat().st_size > 100_000: $ wc -l @(f)',
    "if $ test -d .git: for f in $(git ls-files) |> .splitlines(): $ wc -l @(f)",
]

# The lines of SPEC §14 that are pure Unix text: M3 runs them (the others need `&&`,
# groups, `@(…)`, captures or Python, from M5).
PURE_U = [
    "ls -la | grep py",
    "EDITOR=vim git rebase -i HEAD~3",
    "find . -name '*.orig' -exec rm {} \\;",
    "rg '\\bfoo\\b' src",
    "ssh user@host uptime",
    'echo "exit status: $?"',
]
assert all(line in SPEC_14 for line in PURE_U)

# The xoxo column of SPEC §12, with names for the parts.
SPEC_12 = [
    "p",
    "p &",
    "!(p)",
    "![-e p]",
    "! p",
    "a && b",
    "a || b",
    "x |> f",
    "x |> g(it)",
    "x |> .m()",
    "p |> f",
    "x |$ p",
    "p <| x",
    "f <| x",
    "$ L",
    "![L]",
    "$(L)",
    "( L )",
    "( L ) > f",
    "x = $?",
    "x = $NAME",
    "make && @ notify('built')",
    "if $ test -d .git && git diff --quiet: print('clean')",
    "x = ![make]",
    "j = !(make)",
    "x = $(-e make)",
    "print($(ls))",
    "@ x |> json.dumps |$ jq . |> .splitlines()",
]

# Statements of every shape, from the scanner tests: a base for fragments.
MIXED = [
    "def deploy(): $ make && git push",
    "for h in hosts:\n    n = len(h)\n    $ ssh @(h) uptime\n",
    "with open(p) as fh: for line in fh: print(line.rstrip())",
    "x = (1,\n     2)\nls\n",
    "@@\nx = 1\n$ ls\n",
    "@deco\ndef f(): pass\n",
    "ls |\n  grep py\n",
    "a \\\n  b\n",
    "echo $(ls\n  pwd)",
    'echo "a$(echo "b$(ls |> f)")"',
    "x: int = 1",
    "if $ scp host: x",
    "@.env['X'] = 'c-t'\nx = @.env.get('HOME') @ y\n",
    "@@.imp.functools.cache\ndef f(): return f(@.lastcmd, a @.5)\n",
    "echo @.env @(@.env['X']) user@.host",
]
ALL = [*SPEC_14, *SPEC_12, *MIXED]


def mixed_text(size: int) -> str:
    """About ``size`` characters of programs: SPEC §14 lines and blocks, in a loop."""
    programs = [*SPEC_14, *MIXED]
    lines: list[str] = []
    total = 0
    while total < size:
        line = programs[len(lines) % len(programs)]
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines)[:size]

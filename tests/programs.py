"""Programs without expectations, shared by several test modules as input (property,
highlighting and timing tests): the examples, the forms of the language and mixed statements. Cases
with expectations are in `tests/cases/*.xo` (`tests/xocases.py`)."""

# The examples (the language's first set), one statement or block per entry.
EXAMPLES = [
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
    "r = ![make -j8 |-oe]",
    "if not r: print(r.err)",
    "![make -j8 |-e].err.splitlines() |> len",
    "j = !(make -j8)",
    # M9: one-line nested blocks
    "with open(p) as fh: for line in fh: print(line.rstrip())",
    'for f in Path("src").rglob("*.py"): if f.stat().st_size > 100_000: $ wc -l @(f)',
    "if $ test -d .git: for f in $(git ls-files) |> .splitlines(): $ wc -l @(f)",
]

# The lines of EXAMPLES that are pure Unix text: M3 runs them (the others need `&&`,
# subshells, `@(…)`, captures or Python, from M5).
PURE_U = [
    "ls -la | grep py",
    "EDITOR=vim git rebase -i HEAD~3",
    "find . -name '*.orig' -exec rm {} \\;",
    "rg '\\bfoo\\b' src",
    "ssh user@host uptime",
    'echo "exit status: $?"',
]
assert all(line in EXAMPLES for line in PURE_U)

# One line per form, with names for the parts.
FORMS = [
    "p",
    "p &",
    "!(p)",
    "![p |-e]",
    "! p",
    "a && b",
    "a || b",
    "x |> f",
    "x |> g(it)",
    "x |> .m()",
    "f = x => x",
    "a |> x => g(x)",
    "xs |> => _",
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
    "x = $(make |-e)",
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
ALL = [*EXAMPLES, *FORMS, *MIXED]


def mixed_text(size: int) -> str:
    """About ``size`` characters of programs: the example lines and blocks, in a loop."""
    programs = [*EXAMPLES, *MIXED]
    lines: list[str] = []
    total = 0
    while total < size:
        line = programs[len(lines) % len(programs)]
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines)[:size]


def file_text(size: int) -> str:
    """About ``size`` characters of a file the language server's jedi queries read: the
    same block repeated with numbered names (``greet_0``, ``out_0``, …). It parses."""
    blocks: list[str] = []
    total = 0
    while total < size:
        n = len(blocks)
        block = (
            f"def greet_{n}(name: str, n=1):\n"
            '    """Say hello."""\n'
            "    $ echo hello @(name)\n"
            f"    out_{n} = $(git status)\n"
            f"    return out_{n}.splitlines()\n"
            f"r_{n} = ![make]\n"
        )
        blocks.append(block)
        total += len(block)
    return "".join(blocks)

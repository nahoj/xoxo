"""The table of completion contexts: ("text with ¦ at the cursor", expected).

Rows follow the numbering of the completion study, §3.2. An expected value is a
function of the cursor offset, so that a row does not repeat spans: ``raw`` is the
source text that a candidate replaces (default: the quote and the prefix).
"""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from xoxo.completion.contexts import (
    Attr,
    CaptureFlags,
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    ExportName,
    Expr,
    GlobQualifiers,
    Module,
    Names,
    Nothing,
    Program,
    Py,
    PyBase,
    PyStrPath,
    Quote,
    Redir,
    Shadow,
    Typed,
    User,
    Word,
)
from xoxo.runtime.at_session import AtSession, EnvView
from xoxo.runtime.types import Job, Result
from xoxo.syntax.source import Span

Expected = Callable[[int], Context]
CURSOR = "¦"


def _span(cursor: int, raw: str) -> Span:
    return Span(cursor - len(raw), cursor)


def name(
    prefix: str = "",
    quote: Quote = "",
    *,
    start: bool = False,
    raw: str | None = None,
    source: bool = False,
) -> Expected:
    raw = quote + prefix if raw is None else raw
    word = Word(raw, None if source else prefix)
    return lambda c: CmdName(word, prefix, quote, _span(c, raw), start)


def arg(
    *argv: str | Word,
    prefix: str = "",
    quote: Quote = "",
    raw: str | None = None,
    value: int = 0,
    tilde: bool = False,
    glob: str = "",
) -> Expected:
    """The words are plain strings (raw = value) or ``Word``; the last is the one typed.
    ``glob``: the closer of the g-string it is in."""
    words = tuple(Word(w, w) if isinstance(w, str) else w for w in argv)
    raw = quote + prefix if raw is None else raw
    return lambda c: CmdArg(
        words, prefix, quote, _span(c, raw), value, tilde, glob=glob
    )


def brace(
    *argv: str,
    raw: str,
    prefix: str,
    head: int,
    alt: str | None = None,
    value: int = 0,
    tilde: bool = False,
    source: bool = False,
    glob: str = "",
) -> Expected:
    """An argument with a brace alternative at the cursor: ``raw`` is the word
    as typed, ``prefix`` the path the alternative names (source text with ``source``),
    ``head`` how much of it was typed outside the span, ``alt`` the span's text
    (default: the prefix after the head)."""
    words = (*(Word(w, w) for w in argv), Word(raw, None if source else prefix))
    text = prefix[head:] if alt is None else alt
    return lambda c: CmdArg(words, prefix, "", _span(c, text), value, tilde, head, glob)


def redir(
    prefix: str = "", quote: Quote = "", *, source: bool = False, raw: str | None = None
) -> Expected:
    """``source``: the prefix is source text, as for a word with a substitution."""
    raw = quote + prefix if raw is None else raw
    word = Word(raw, None if source else prefix)
    return lambda c: Redir(word, prefix, quote, _span(c, raw))


def assign(
    var: str, prefix: str = "", quote: Quote = "", *, source: bool = False
) -> Expected:
    raw = quote + prefix
    word = Word(raw, None if source else prefix)
    return lambda c: EnvAssignVal(var, word, prefix, quote, _span(c, raw))


def exported(prefix: str = "") -> Expected:
    """A name after `export` or `local -x`."""
    return lambda c: ExportName(prefix, _span(c, prefix))


def env(prefix: str = "", *, braced: bool = False, in_dq: bool = False) -> Expected:
    return lambda c: EnvVar(prefix, braced, in_dq, _span(c, prefix))


def user(prefix: str = "") -> Expected:
    return lambda c: User(prefix, _span(c, prefix))


def program(prefix: str) -> Expected:
    """A program name after `=`."""
    return lambda c: Program(prefix, _span(c, prefix))


def flags(opener: str = "$(", typed: str = "") -> Expected:
    """The flag word after `$(`, `![`, `!(`: one more letter at the cursor."""
    return lambda c: CaptureFlags("", Span(c, c), opener, typed)


def qualifiers(typed: str = "") -> Expected:
    """One more glob qualifier after `(` and ``typed``."""
    return lambda c: GlobQualifiers("", Span(c, c), typed)


def nothing(reason: str) -> Expected:
    return lambda c: Nothing(reason)


def py(base: PyBase, prefix: str = "") -> Expected:
    return lambda c: Py(base, prefix, _span(c, prefix))


def names(prefix: str = "", *, start: bool = False) -> Expected:
    """``start``: the name starts a statement."""
    return py(Names(start), prefix)


def attr(*chain: str, prefix: str = "") -> Expected:
    return py(Attr(chain), prefix)


def typed(cls: type, prefix: str = "") -> Expected:
    return py(Typed(cls), prefix)


def expr(
    source: str,
    *,
    prefix: str = "",
    free: tuple[str, ...] = (),
    env: tuple[tuple[str, str], ...] = (),
) -> Expected:
    """An expression for inference: ``source`` is the shadow, ending with the prefix,
    and the cursor is at its end."""
    lines = source.split("\n")
    shadow = Shadow(source, len(lines), len(lines[-1]), free, env)
    return py(Expr(shadow), prefix)


def module(dotted: str, prefix: str = "", *, members: bool = False) -> Expected:
    return py(Module(dotted, members), prefix)


def strpath(prefix: str, quote: Literal["'", '"'], *, path: bool = False) -> Expected:
    return lambda c: PyStrPath(prefix, quote, _span(c, prefix), path)


def sub(raw: str) -> Word:
    """A word with a substitution: it has no value."""
    return Word(raw, None)


# (study row, text, expected)
U_TABLE: list[tuple[str, str, Expected]] = [
    ("1", f"{CURSOR}", name(start=True)),
    # `export` and `local -x`: names, then `NAME=word`
    ("-", f"export {CURSOR}", exported()),
    ("-", f"export PA{CURSOR}", exported("PA")),
    ("-", f"export A=1 B{CURSOR}", exported("B")),
    ("-", f"local -x {CURSOR}", exported()),
    ("-", f"( export {CURSOR}", exported()),
    ("-", f"export X={CURSOR}", assign("X")),
    ("-", f"export A X=/tm{CURSOR}", assign("X", "/tm")),
    ("-", f"export X=$HO{CURSOR}", env("HO")),
    ("-", f"export{CURSOR}", name("export", start=True)),
    ("-", f"export a; ec{CURSOR}", name("ec", start=True)),
    ("-", f"$ export {CURSOR}", arg("export", "")),
    ("2", f"im{CURSOR}", name("im", start=True)),
    ("3", f"if{CURSOR}", name("if", start=True)),
    ("4", f"fo{CURSOR}", name("fo", start=True)),
    ("6", f"os.pa{CURSOR}", name("os.pa", start=True)),  # a command until the `(`
    ("53", f"ls; c{CURSOR}", name("c", start=True)),
    ("-", f"sleep 1 & ec{CURSOR}", name("ec", start=True)),
    ("-", f"diff <(ec{CURSOR}", name("ec", start=True)),
    ("-", f"diff <(sort a) <(ls {CURSOR}", arg("ls", "")),
    ("9", f"git ch{CURSOR}", arg("git", "ch", prefix="ch")),
    ("9", f"git {CURSOR}", arg("git", "")),
    ("9", f"git commit -m {CURSOR}", arg("git", "commit", "-m", "")),
    ("10", f'git commit -m "fix{CURSOR}', arg("git", "commit", "-m", Word('"fix', "fix"), prefix="fix", quote='"')),
    ("10", f"git commit -m 'fix{CURSOR}", arg("git", "commit", "-m", Word("'fix", "fix"), prefix="fix", quote="'")),
    ("11", f"ls 'my d{CURSOR}", arg("ls", Word("'my d", "my d"), prefix="my d", quote="'")),
    ("11", f"ls my\\ d{CURSOR}", arg("ls", Word("my\\ d", "my d"), prefix="my d", raw="my\\ d")),
    # a `\` that ends the text is typed text, not a continuation
    ("d182", f"cd \\{CURSOR}", arg("cd", "\\", prefix="\\")),
    ("d182", f"cd \\a\\{CURSOR}", arg("cd", "\\a\\", prefix="\\a\\")),
    ("d182", f"ls my\\{CURSOR}", arg("ls", "my\\", prefix="my\\")),
    ("d182", f"echo a \\{CURSOR}", arg("echo", "a", "\\", prefix="\\")),
    ("d182", f"echo a \\\nb{CURSOR}", arg("echo", "a", "b", prefix="b")),
    ("11", f"echo '''ab{CURSOR}", arg("echo", Word("'''ab", "ab"), prefix="ab", quote="'''")),
    ("11", f'echo """ab{CURSOR}', arg("echo", Word('"""ab', "ab"), prefix="ab", quote='"""')),
    ("12", f"echo $HO{CURSOR}", env("HO")),
    ("12", f"echo ${CURSOR}", env("")),
    ("12", f"echo a$HO{CURSOR}", env("HO")),
    ("13", f'echo "$HO{CURSOR}', env("HO", in_dq=True)),
    ("13", f'echo "a ${CURSOR}', env("", in_dq=True)),
    ("13", f"echo ${{HO{CURSOR}", env("HO", braced=True)),
    ("13", f'echo "${{HO{CURSOR}', env("HO", braced=True, in_dq=True)),
    ("14", f"echo '$HO{CURSOR}", arg("echo", Word("'$HO", "$HO"), prefix="$HO", quote="'")),
    ("15", f"echo ${{HOME:-{CURSOR}", arg("echo", "", prefix="")),
    ("15", f"echo ${{HOME:-/t{CURSOR}", arg("echo", "/t", prefix="/t")),
    ("15", f"cat ${{X:-/us{CURSOR}", arg("cat", "/us", prefix="/us")),
    ("18", f'echo "$(git log -1 --format="%{CURSOR}',
     arg("git", "log", "-1", Word('--format="%', "--format=%"), prefix="--format=%", quote='"', raw='--format="%', value=9)),
    ("19", f"ls --prefix=/us{CURSOR}", arg("ls", "--prefix=/us", prefix="--prefix=/us", value=9)),
    ("19", f"ls a=b{CURSOR}", arg("ls", "a=b", prefix="a=b", value=2)),
    ("19", f"ls --prefix=~/{CURSOR}", arg("ls", "--prefix=~/", prefix="--prefix=~/", value=9, tilde=True)),
    ("19", f"ls --prefix={CURSOR}", arg("ls", "--prefix=", prefix="--prefix=", value=9)),
    ("19", f"ls =1{CURSOR}", arg("ls", "=1", prefix="=1")),  # a leading `=` is no option
    ("19", f"ls '--a=b{CURSOR}", arg("ls", Word("'--a=b", "--a=b"), prefix="--a=b", quote="'")),
    ("19", f"ls -x --o=/{CURSOR}", arg("ls", "-x", "--o=/", prefix="--o=/", value=4)),
    ("err", f"echo ![ls].{CURSOR}", nothing("`![…]` and `!(…)` are not words")),
    ("err", f"echo $[ls].{CURSOR}", nothing("`$[…]` is not a word")),
    ("err", f"echo print($(ls).{CURSOR}", nothing("`(` inside a word")),
    ("err", f"ls (x) fo{CURSOR}", arg("ls", sub("(x)"), "fo", prefix="fo")),
    ("cf", f"x = $(ls |-{CURSOR}", flags()),
    ("cf", f"x = $(ls | -{CURSOR}", flags()),
    ("cf", f"echo $(ls |-{CURSOR}", flags()),
    ("cf", f"x = $(ls |-e{CURSOR}", flags("$(", "e")),
    ("cf", f"x = ![make |-{CURSOR}", flags("![")),
    ("cf", f"![make |-o{CURSOR}", flags("![", "o")),
    ("cf", f"![make |-oe{CURSOR}", flags("![", "oe")),
    ("cf", f"x = !(make |-{CURSOR}", flags("!(")),
    ("cf", f"x = $(ls |$ cat |-{CURSOR}", flags()),  # the pipeline after `|$ `
    ("cf", f"x = $(ls |-e {CURSOR}", nothing("only the closer may follow the capture flags")),
    ("cf", f"x = ![make |-o {CURSOR}", nothing("only the closer may follow the capture flags")),
    ("cf", f"x = $(-{CURSOR}", name("-", start=True)),  # right after the opener: a command
    ("cf", f"x = $( -{CURSOR}", name("-", start=True)),
    ("cf", f"x = $(a -{CURSOR}", arg("a", "-", prefix="-")),  # not after a `|`
    ("cf", f"x = $(a |&-{CURSOR}", name("-")),  # `|&` has no flags
    ("cf", f"x = $( (ls |-{CURSOR}", name("-")),  # not the end of the form
    ("cf", f"ls |-{CURSOR}", name("-")),  # not in a form
    ("19", f"ls > ou{CURSOR}", redir("ou")),
    ("19", f"ls 2>> {CURSOR}", redir("")),
    ("19", f"cat < {CURSOR}", redir("")),
    ("19", f"cat <{CURSOR}", redir("")),
    ("19", f"cat < 'a b{CURSOR}", redir("a b", "'")),
    ("20", f"make 2> {CURSOR}", redir("")),
    ("20", f"make &> o{CURSOR}", redir("o")),
    ("19", f"ls > $HOME/fo{CURSOR}", redir("$HOME/fo", source=True)),
    ("21", f"FOO=$HOME/fo{CURSOR}", assign("FOO", "$HOME/fo", source=True)),
    ("21", f"FOO={CURSOR}", assign("FOO")),
    ("21", f"FOO=ba{CURSOR}", assign("FOO", "ba")),
    ("21", f'FOO="a b{CURSOR}', assign("FOO", "a b", '"')),
    ("22", f"FOO=bar gi{CURSOR}", name("gi")),
    # `NAME=value` with no command (decision 209): its value is a prefix's
    ("-", f"x=1 y={CURSOR}", assign("y")),
    ("-", f"a || x=fo{CURSOR}", assign("x", "fo")),
    ("-", f"x={CURSOR} && a", assign("x")),
    ("-", f"( x=fo{CURSOR}", assign("x", "fo")),
    ("-", f"x=1 && gr{CURSOR}", name("gr")),
    ("-", f"x=1; {CURSOR}", name(start=True)),
    ("22", f"A=1 B=2 {CURSOR}", name()),
    ("23", f"sudo gi{CURSOR}", arg("sudo", "gi", prefix="gi")),
    ("23", f"time {CURSOR}", arg("time", "")),
    ("24", f"ls | gr{CURSOR}", name("gr")),
    ("24", f"ls |& gr{CURSOR}", name("gr")),
    ("24", f"make && {CURSOR}", name()),
    ("24", f"make || x; {CURSOR}", name(start=True)),
    ("24", f"(cd sr{CURSOR}", arg("cd", "sr", prefix="sr")),
    ("-", f"{{ ma{CURSOR}", name("ma", start=True)),  # `{ L }` (2026-11-22)
    ("-", f"{{ cd sr{CURSOR}", arg("cd", "sr", prefix="sr")),
    ("-", f"{{ a; ma{CURSOR}", name("ma", start=True)),
    ("-", f"{{ a; }} && ma{CURSOR}", name("ma")),
    # a statement of a body, after Python too (decision 208)
    ("-", f"( x = 2; ec{CURSOR}", name("ec", start=True)),
    ("-", f"(\n  for f in y:\n      f()\n  ec{CURSOR}", name("ec", start=True)),
    ("-", f"x = $( for f in y: $ ec{CURSOR}", name("ec")),
    ("-", f"(\n  x = 1\n  ls {CURSOR}", arg("ls", "")),
    # after `@ ` or a header's colon, Python
    ("-", f"( @ x = 1; y{CURSOR}", names("y", start=True)),
    ("-", f"( for f in y: f{CURSOR}", names("f", start=True)),
    ("-", f"echo ${{ ma{CURSOR}", name("ma", start=True)),  # `${ L }`
    ("-", f'echo "${{ ls sr{CURSOR}', arg("ls", "sr", prefix="sr")),
    ("24", f"ls |{CURSOR}", name()),
    ("25", f"ls |$PA{CURSOR}", env("PA")),
    ("26", f"ls |$ {CURSOR}", name()),
    ("33", f"@ rows |> json.dumps |$ jq {CURSOR}", arg("jq", "")),
    ("34", f"x = ![git st{CURSOR}", arg("git", "st", prefix="st")),
    ("34", f"n = $(echo {CURSOR}", arg("echo", "")),
    ("36", f"if $ git diff --qu{CURSOR}", arg("git", "diff", "--qu", prefix="--qu")),
    ("36", f"if $ {CURSOR}", name()),
    ("38", f"if $ scp host:{CURSOR}", arg("scp", "host:", prefix="host:")),
    ("41", f"for h in hs:\n    $ ssh @(h) up{CURSOR}", arg("ssh", sub("@(h)"), "up", prefix="up")),
    ("44", f"@(build) {CURSOR}", arg(sub("@(build)"), "")),
    ("45", f"ls -la \\\n --colo{CURSOR}", arg("ls", "-la", "--colo", prefix="--colo")),
    ("45", f"ls |\n gr{CURSOR}", name("gr")),
    ("46", f"def f(): $ make && git pu{CURSOR}", arg("git", "pu", prefix="pu")),
    # after header colons (M9): a `$ ` statement after a colon is U
    ("91", f"if a: if b: $ gi{CURSOR}", name("gi")),
    ("91", f"for f in fs: if f: $ wc -l {CURSOR}", arg("wc", "-l", "")),
    ("91", f"if $ test -d x: for f in $(ls {CURSOR}", arg("ls", "")),
    ("91", f"for f in fs: $ echo @(f); ec{CURSOR}", name("ec", start=True)),
    ("91", f"@ for f in fs: $ gi{CURSOR}", name("gi")),
    ("48", f"echo $?{CURSOR}", nothing("`$?` is not completed")),
    ("49", f"# x{CURSOR}", nothing("a comment")),
    ("49", f"echo a # b{CURSOR}", nothing("a comment")),
    ("50", f"cd ~/Doc{CURSOR}", arg("cd", "~/Doc", prefix="~/Doc")),
    ("50", f"echo ~ro{CURSOR}", user("ro")),
    ("50", f"echo ~{CURSOR}", user("")),
    ("52", f"echo {{a,b{CURSOR}", brace("echo", raw="{a,b", prefix="b", head=0)),
    ("52", f"ls src/{{co{CURSOR}", brace("ls", raw="src/{co", prefix="src/co", head=4)),
    ("52", f"cp src/{{main.py,ut{CURSOR}",
     brace("cp", raw="src/{main.py,ut", prefix="src/ut", head=4)),
    ("52", f"ls {{co{CURSOR}", brace("ls", raw="{co", prefix="co", head=0)),
    ("52", f"ls {{{CURSOR}", brace("ls", raw="{", prefix="", head=0)),
    ("52", f"ls a{{x,b{{c,d{CURSOR}", brace("ls", raw="a{x,b{c,d", prefix="abd", head=2)),
    ("52", f"ls --include={{src,te{CURSOR}",
     brace("ls", raw="--include={src,te", prefix="--include=te", head=10, value=10)),
    ("52", f"ls {{~/D{CURSOR}", brace("ls", raw="{~/D", prefix="~/D", head=0, tilde=True)),
    ("52", f"ls $HOME/{{Do{CURSOR}",
     brace("ls", raw="$HOME/{Do", prefix="$HOME/Do", head=6, source=True)),
    ("52", f"ls {{a,b}}/fo{CURSOR}", nothing("paths: not completed after a closed `{…}`")),
    ("52", f"ls x{{1..3}}y{{a,{CURSOR}", nothing("paths: not completed after a closed `{…}`")),
    ("52", f"ls {{..}}/s{CURSOR}", arg("ls", "{..}/s", prefix="{..}/s")),
    ("52", f"ls {{a{{1,2}},b{CURSOR}", brace("ls", raw="{a{1,2},b", prefix="b", head=0)),
    ("52", f"find . -exec rm {{}} {CURSOR}", arg("find", ".", "-exec", "rm", "{}", "")),
    ("52", f"ls {{x}}/{CURSOR}", arg("ls", "{x}/", prefix="{x}/")),
    ("52", f"ls 'src/{{co{CURSOR}",
     arg("ls", Word("'src/{co", "src/{co"), prefix="src/{co", quote="'")),
    ("52", f"ls src/\\{{co{CURSOR}", arg("ls", Word("src/\\{co", "src/{co"), prefix="src/{co", raw="src/\\{co")),
    ("52", f'ls "{{a,b{CURSOR}', arg("ls", Word('"{a,b', "{a,b"), prefix="{a,b", quote='"')),
    ("52", f"cat >{{a{CURSOR}", redir("{a")),
    ("52", f"X={{a{CURSOR}", assign("X", "{a")),
    ("52", f"echo $(ls src/{{co{CURSOR}", brace("ls", raw="src/{co", prefix="src/co", head=4)),
    ("53", f"ls @{CURSOR}", names()),  # T36.1: as after `@(`
    ("53", f"curl -d @da{CURSOR}", names("da")),
    ("53", f"curl -d a@da{CURSOR}", arg("curl", "-d", "a@da", prefix="a@da")),
    ("53", f'curl -d "x"@da{CURSOR}', names("da")),
    ("53", f"curl -d @f(da{CURSOR}", names("da")),
    ("54", f"@{CURSOR}", name("@", start=True)),
    ("60", f"x = 5 && {CURSOR}", nothing("`&&` is only valid in a Unix list")),
    ("61", f"make & {CURSOR}", name(start=True)),
    ("64", f'd["{CURSOR}', name("d[", '"', start=True, raw='d["')),
    # g-strings (T26.3): an argument word of no command, never a command name
    ("g", f'x = g"{CURSOR}', arg("", "", glob='"')),
    ("g", f'x = g"sr{CURSOR}', arg("", "sr", prefix="sr", glob='"')),
    ("g", f"x = gp'src/*.p{CURSOR}", arg("", "src/*.p", prefix="src/*.p", glob="'")),
    ("g", f'x = g"$HO{CURSOR}', env("HO")),
    ("g", f'x = g"${{HO{CURSOR}', env("HO", braced=True)),
    ("g", f'x = g"~us{CURSOR}', user("us")),
    ("g", f'x = g"~/{CURSOR}', arg("", "~/", prefix="~/", glob='"')),
    ("g", f'x = g"$D/s{CURSOR}', arg("", sub("$D/s"), prefix="$D/s", glob='"')),
    ("g", f"x = g\"'my d{CURSOR}", arg("", Word("'my d", "my d"), prefix="my d", quote="'", glob='"')),
    ("g", f'x = g"{{src,te{CURSOR}', brace("", raw="{src,te", prefix="te", head=0, glob='"')),
    ("g", f'x = g"$(ls s{CURSOR}', arg("ls", "s", prefix="s")),
    ("g", f'echo @(g"sr{CURSOR}', arg("", "sr", prefix="sr", glob='"')),
    # `=NAME`: the path of a program (decision 200)
    ("=", f"ls -l =pyth{CURSOR}", program("pyth")),
    ("=", f"=gi{CURSOR}", program("gi")),
    ("=", f"cat < =gi{CURSOR}", program("gi")),
    ("=", f"A==gi{CURSOR}", program("gi")),
    ("=", f"export A==gi{CURSOR}", program("gi")),
    ("=", f"ls ={CURSOR}", arg("ls", "=", prefix="=")),
    ("=", f"ls '=py{CURSOR}", arg("ls", Word("'=py", "=py"), prefix="=py", quote="'")),
    ("=", f"ls \\=py{CURSOR}", arg("ls", Word("\\=py", "=py"), prefix="=py", raw="\\=py")),
    ("=", f"[[ a == =py{CURSOR}", arg("", "a", "==", "=py", prefix="=py")),
    ("=", f"ls --x=py{CURSOR}", arg("ls", "--x=py", prefix="--x=py", value=4)),
    ("=", f'x = g"=py{CURSOR}', arg("", "=py", prefix="=py", glob='"')),
]  # fmt: skip

# Rows of the table for Python positions.
P_TABLE: list[tuple[str, str, Expected]] = [
    ("5", f"x = os.pa{CURSOR}", attr("os", prefix="pa")),
    ("5", f"x = os.path.jo{CURSOR}", attr("os", "path", prefix="jo")),
    ("5", f"x = os.{CURSOR}", attr("os")),
    ("-", f"export X = {CURSOR}", names()),
    ("-", f"local -x X = pa{CURSOR}", names("pa")),
    ("-", f"def f():\n    loc{CURSOR}", names("loc", start=True)),
    ("-", f"def f():\n    local -x X = os.{CURSOR}", attr("os")),
    ("5", f"x = pa{CURSOR}", names("pa")),
    ("7", f"@ os.pa{CURSOR}", attr("os", prefix="pa")),
    ("7", f"@@\nos.pa{CURSOR}", attr("os", prefix="pa")),
    ("8", f"type {CURSOR}", names()),
    ("8", f"match {CURSOR}", names()),
    ("16", f"echo @(os.pa{CURSOR}", attr("os", prefix="pa")),
    ("17", f'echo "n=@(len(to{CURSOR}', names("to")),
    ("27", f"ls |> .sp{CURSOR}", typed(str, "sp")),
    ("27", f"ls |> it.sp{CURSOR}", typed(str, "sp")),
    ("27", f"ls |> .{CURSOR}", typed(str)),
    ("30", f"@ x |> .{CURSOR}", attr("x")),
    ("30", f"@ x |> it.sp{CURSOR}", attr("x", prefix="sp")),
    ("32", f"ls |> f | gr{CURSOR}", names("gr")),
    ("34", f"print($(ls |> .sp{CURSOR}", typed(str, "sp")),
    ("35", f"n = $(git rev-list --count HEAD |> in{CURSOR}", names("in")),
    ("37", f"if $ git diff --quiet: pr{CURSOR}", names("pr", start=True)),
    ("39", f"for f in files: wc{CURSOR}", names("wc", start=True)),
    # in a body with Python statements
    ("5", f"( x = os.pa{CURSOR}", attr("os", prefix="pa")),
    ("5", f"{{\n    for p in ps:\n        p.na{CURSOR}", attr("p", prefix="na")),
    (
        "34",
        f"y = $(for s in a: $ echo @(s.up{CURSOR}",
        expr("for s in a:\n    s.up", prefix="up", free=("a",)),
    ),
    ("40", f"for f in files: $ wc -l @(f{CURSOR}", names("f")),
    ("42", f"make && @ noti{CURSOR}", names("noti")),
    ("43", f"if found && si{CURSOR}", nothing("`&&` is only valid in a Unix list")),
    ("29", f"@ ![make |-e].e{CURSOR}", typed(Result, "e")),
    ("47", f"@ $?.{CURSOR}", typed(Result)),
    ("47", f"x = $?.r{CURSOR}", typed(Result, "r")),
    ("54", f"@ $?.pi{CURSOR}", typed(Result, "pi")),
    ("54", f"@ ![ls].re{CURSOR}", typed(Result, "re")),
    ("53", f"@ x = 3; pr{CURSOR}", names("pr", start=True)),
    ("53", f"import os; os.getc{CURSOR}", attr("os", prefix="getc")),
    ("41", f"print(x); pr{CURSOR}", names("pr", start=True)),
    ("55", f"@my_deco{CURSOR}", names("my_deco")),
    ("56", f"import o{CURSOR}", module("", "o")),
    ("56", f"import os.pa{CURSOR}", module("os", "pa")),
    ("56", f"import os, js{CURSOR}", module("", "js")),
    ("56", f"from os import pa{CURSOR}", module("os", "pa", members=True)),
    ("56", f"from os.pa{CURSOR}", module("os", "pa")),
    ("56", f"from . import x{CURSOR}", module(".", "x", members=True)),
    ("56", f"from os import (a, pa{CURSOR}", module("os", "pa", members=True)),
    ("56", f"import os as {CURSOR}", nothing("a new name")),
    ("57", f'$EDITOR = "vi{CURSOR}', strpath("vi", '"')),
    ("57", f'@ open("/us{CURSOR}', strpath("/us", '"')),
    ("57", f"x = 'a b{CURSOR}", strpath("a b", "'")),
    # p-strings (T25.3): a path, and its `~` is the home directory
    ("p", f'x = p"/us{CURSOR}', strpath("/us", '"', path=True)),
    ("p", f"x = pr'~/{CURSOR}", strpath("~/", "'", path=True)),
    ("p", f'x = Rp"""a{CURSOR}', strpath("a", '"', path=True)),
    ("p", f'x = pf"{{x}}/a{CURSOR}', strpath("{x}/a", '"', path=True)),
    ("57", f'x = """a{CURSOR}', strpath("a", '"')),
    # g-strings (T26.3): after one, a list
    ("g", f'x = g"*".app{CURSOR}', typed(list, "app")),
    (
        "g",
        f'x = gp"*"[0].ste{CURSOR}',
        expr(
            "__xoxo_s0__: list[Path]\n__xoxo_s0__[0].ste".replace(
                "__xoxo_s0__: list[Path]",
                "from pathlib import Path\n__xoxo_s0__: list[Path]",
            ),
            prefix="ste",
        ),
    ),
    ("g", f'x = g"*" |> .app{CURSOR}', typed(list, "app")),
    ("g", f'x = g"*"{CURSOR}', nothing("nothing to complete here")),
    ("62", f"@ a & {CURSOR}", names()),
    ("63", f'echo @(f"{{$(ls |> .sp{CURSOR}', typed(str, "sp")),
    ("63", f'echo @(f"{{x.re{CURSOR}', attr("x", prefix="re")),
    # `$(…)` and `![…]` have a known type
    ("-", f"x = $(ls).sp{CURSOR}", typed(str, "sp")),
    ("p", f'x = p"/tmp".exi{CURSOR}', typed(Path, "exi")),
    ("p", f'@ p"/tmp".{CURSOR}', typed(Path)),
    ("p", f'x = pf"{{a}}/b".{CURSOR}', typed(Path)),
    ("p", f'x = p"a" |> .{CURSOR}', typed(Path)),
    ("p", f'x = p"a" |> .na{CURSOR}', typed(Path, "na")),
    (
        "p",
        f'x = p"/tmp".parent.na{CURSOR}',
        expr(
            "from pathlib import Path\n__xoxo_s0__: Path\n__xoxo_s0__.parent.na",
            prefix="na",
        ),
    ),
    (
        "p",
        f'x = f(p"/tmp", 1).par{CURSOR}',
        expr(
            "from pathlib import Path\n__xoxo_s0__: Path\nf(__xoxo_s0__, 1).par",
            prefix="par",
            free=("f",),
        ),
    ),
    ("-", f"x = ${{ ls }}.sp{CURSOR}", typed(str, "sp")),
    ("-", f"x = ![make].{CURSOR}", typed(Result)),
    ("-", f"@ ![ls].{CURSOR}", typed(Result)),
    ("-", f"@ $[ls].{CURSOR}", typed(Result)),
    ("-", f"x = $[ls].re{CURSOR}", typed(Result, "re")),
    ("-", f"@ ![ls |-e].er{CURSOR}", typed(Result, "er")),
    ("-", f"@ !(ls).{CURSOR}", typed(Job)),
    ("-", f"@ !(ls |-o).wa{CURSOR}", typed(Job, "wa")),
    ("-", f"![ls].{CURSOR}", typed(Result)),  # a statement that starts with `![` is P
    ("-", f"x = ![make $(a)].o{CURSOR}", typed(Result, "o")),
    # `@.` is xoxo's session object: its three names, then what each one is
    ("at", f"x = @.{CURSOR}", typed(AtSession)),
    ("at", f"@.{CURSOR}", typed(AtSession)),  # a statement start, while typing
    ("at", f"@.en{CURSOR}", typed(AtSession, "en")),
    ("at", f"@@.imp.fu{CURSOR}", module("", "fu")),
    ("at", f"x = @.env.{CURSOR}", typed(EnvView)),
    ("at", f"x = @.env.sw{CURSOR}", typed(EnvView, "sw")),
    ("at", f"x = @.lastcmd.re{CURSOR}", typed(Result, "re")),
    ("at", f"x = @.imp.{CURSOR}", module("")),
    ("at", f"x = @.imp.js{CURSOR}", module("", "js")),
    ("at", f"x = @.imp.os.pa{CURSOR}", module("os", "pa", members=True)),
    ("at", f"x = @.nope.{CURSOR}", nothing("`@.` has `env`, `imp` and `lastcmd`")),
    ("at", f"echo @(@.env.{CURSOR}", typed(EnvView)),
    ("at", f"x = @.env['HO{CURSOR}", env("HO")),
    ("at", f'x = @.env["{CURSOR}', env()),
    ("at", f"x = @.env.get('HO{CURSOR}", env("HO")),
    ("at", f"@.env.get( 'PA{CURSOR}", env("PA")),
    ("at", f"@.env['X'] = f(@.env['HO{CURSOR}", env("HO")),
    ("at", f"x = a @.{CURSOR}", nothing("needs inference")),  # a matmul, not the object
    ("at", f"x = @.env.get('a', 'b{CURSOR}", strpath("b", "'")),
    # what needs inference is the shadow of its expression, for jedi
    ("-", f"x = f(a).b{CURSOR}", expr("f(a).b", prefix="b", free=("f", "a"))),
    ("-", f"x = d[0].b{CURSOR}", expr("d[0].b", prefix="b", free=("d",))),
    ("-", f"x = a.b(c).d{CURSOR}", expr("a.b(c).d", prefix="d", free=("a", "c"))),
    # the input of a stage after Python stages: the stages before it are assignments
    (
        "-",
        f"ls |> f |> .sp{CURSOR}",
        expr(
            "__xoxo_v0__: str\n__xoxo_v1__ = f(__xoxo_v0__)\nit = __xoxo_v1__\nit.sp",
            prefix="sp",
            free=("f",),
        ),
    ),
    (
        "-",
        f"ls |> it[0].st{CURSOR}",
        expr("__xoxo_v0__: str\nit = __xoxo_v0__\nit[0].st", prefix="st"),
    ),
    ("-", f"x = (1).b{CURSOR}", expr("(1).b", prefix="b")),
    (
        "28",
        f"ls |> .splitlines() |> it[0].st{CURSOR}",
        expr(
            "__xoxo_v0__: str\n__xoxo_v1__ = __xoxo_v0__.splitlines()\nit = __xoxo_v1__\nit[0].st",
            prefix="st",
        ),
    ),
    (
        "31",
        f"@ foo() |> .{CURSOR}",
        expr("__xoxo_v0__ = foo()\nit = __xoxo_v0__\nit.", free=("foo",)),
    ),
    ("-", f"x = f(a){CURSOR}", nothing("nothing to complete here")),
    ("-", f"x = 'a'{CURSOR}", nothing("nothing to complete here")),
    ("-", f"x = (a, b{CURSOR}", names("b")),
    ("-", f"x = {CURSOR}", names()),
    ("-", f"x = f({CURSOR}", names()),
    ("-", f"x = a +{CURSOR}", names()),
    ("-", f"if x:\n    {CURSOR}", names(start=True)),
    ("-", f"if x:\n    y = os.{CURSOR}", attr("os")),
    ("-", f"if x: {CURSOR}", names(start=True)),
    # after header colons (M9): the default after a colon is P
    ("91", f"if a: for f in fs: {CURSOR}", names(start=True)),
    ("91", f"if a: for f in fs: pri{CURSOR}", names("pri", start=True)),
    ("91", f"else: for x in y: {CURSOR}", names(start=True)),
    # after a clause that follows a statement (T12.4)
    ("102", f"if a: x() else: pri{CURSOR}", names("pri", start=True)),
    ("102", f"if a: x() else: $ gi{CURSOR}", name("gi")),
    ("102", f"try: x() except OSE{CURSOR}", names("OSE")),
    (
        "91",
        f"with open(p) as fh: fh.re{CURSOR}",
        expr("with open(p) as fh:\n    fh.re", prefix="re", free=("open", "p")),
    ),
    # arrow lambdas: the first parameter of a stage is the value of its pipe
    ("=>", f"ls |> x => x.sp{CURSOR}", typed(str, "sp")),
    ("=>", f"ls |> x =>x.{CURSOR}", typed(str)),
    ("=>", f"ls |> (x => x.sp{CURSOR}", typed(str, "sp")),
    ("=>", f"ls |> => _.sp{CURSOR}", typed(str, "sp")),
    ("=>", f"ls |> (=> _.sp{CURSOR}", typed(str, "sp")),
    ("59", f"ls |> (it => it.sp{CURSOR}", typed(str, "sp")),
    ("=>", f"@ x |> y => y.sp{CURSOR}", attr("x", prefix="sp")),
    ("=>", f"@ a |> (x, y=1) => x.{CURSOR}", attr("a")),
    ("=>", f"@ a |> x => y => x.{CURSOR}", attr("a")),
    (
        "=>",
        f"ls |> x => x.a.{CURSOR}",
        expr("__xoxo_v0__: str\nx = __xoxo_v0__\nx.a."),
    ),
    # the other parameters, and a lambda that is no stage: as a `lambda`'s
    ("58", f"f = (x, y) => x.{CURSOR}", attr("x")),
    ("=>", f"@ a |> (x, y) => y.{CURSOR}", attr("y")),
    ("=>", f"@ a |> x => x => x.{CURSOR}", attr("x")),
    ("=>", f"@ f <| x => x.{CURSOR}", attr("x")),
    ("=>", f"ls |> map(x => x.{CURSOR}", attr("x")),
    ("=>", f"f = x => x |> .{CURSOR}", attr("x")),
    # walking left, a stage lambda is crossed whole
    (
        "=>",
        f"ls |> x => x > 3 |> .{CURSOR}",
        expr(
            "__xoxo_v0__: str\n__xoxo_v1__ = (lambda x: x > 3)(__xoxo_v0__)\nit = __xoxo_v1__\nit."
        ),
    ),
    # a name after `=>` is like one after any operator
    ("=>", f"f = x => pr{CURSOR}", names("pr")),
    ("=>", f"ls |> x => {CURSOR}", names()),
    # a name that a header of the line binds is inferred, with the headers (T9.7)
    (
        "91",
        f"for p in ps: p.na{CURSOR}",
        expr("for p in ps:\n    p.na", prefix="na", free=("ps",)),
    ),
    ("91", f"for p in ps: os.pa{CURSOR}", attr("os", prefix="pa")),
    # a comprehension's target and a lambda's parameter are not bound by the header
    ("91", f"if any(p.ok for p in ps): p.na{CURSOR}", attr("p", prefix="na")),
    ("91", f"for x in map(lambda q: q, z): q.re{CURSOR}", attr("q", prefix="re")),
    (
        "91",
        f"if any((y := p) for p in ps): y.{CURSOR}",
        expr("if any((y := p) for p in ps):\n    y.", free=("any", "ps")),
    ),
    # the chain does not reach into the header: it is the header's stages, then `f.`
    (
        "91",
        f"for f in xs |> sorted: f.{CURSOR}",
        expr(
            "__xoxo_v0__ = xs\n__xoxo_v1__ = sorted(__xoxo_v0__)\nfor f in __xoxo_v1__:\n    f.",
            free=("xs", "sorted"),
        ),
    ),
    ("91", f"if a: f(x).{CURSOR}", expr("if a:\n    f(x).", free=("f", "x", "a"))),
    ("91", f"if f(x).{CURSOR}", expr("f(x).", free=("f", "x"))),
    ("-", f"@ x = $ {CURSOR}", nothing("`$ ` is not allowed here")),
]

U_TABLE += [
    # glob qualifiers, in a list that is not closed yet
    ("-", f"ls *({CURSOR}", qualifiers()),
    ("-", f"echo **/*.log({CURSOR}", qualifiers()),
    ("-", f"ls f({CURSOR}", qualifiers()),
    ("-", f'ls "a b"*({CURSOR}', qualifiers()),
    ("-", f'x = g"*({CURSOR}', qualifiers()),
    ("-", f"cat < *({CURSOR}", qualifiers()),
    ("-", f"ls *(.{CURSOR}", qualifiers(".")),
    ("-", f"ls *(^{CURSOR}", qualifiers("^")),
    ("-", f"ls *(x{CURSOR}", nothing("`(` inside a word")),
    ("-", f"ls *(.)({CURSOR}", nothing("`(` inside a word")),
    ("-", f"ls ({CURSOR}", nothing("`(` inside a word")),
    ("-", f"[[ a == f*({CURSOR}", arg("", "")),  # an operand: paths
    ("-", f"export A=*({CURSOR}", nothing("`(` inside a word")),
]

# Rows for features that come later: they must fail until then.
LATER: list[tuple[str, str, Expected, str]] = [
    ("51", f"ls *.p{CURSOR}", nothing("a glob"), "later: glob completion"),
]

# P8: closers that the editor inserted after the cursor change nothing.
P8_PAIRS: list[tuple[str, str]] = [
    (f"ls src/{{co{CURSOR}}}", f"ls src/{{co{CURSOR}"),
    (f'git commit -m "fix{CURSOR}"', f'git commit -m "fix{CURSOR}'),
    (f"echo $({CURSOR})", f"echo $({CURSOR}"),
    (f"echo 'ab{CURSOR}'", f"echo 'ab{CURSOR}"),
    (f"(cd sr{CURSOR})", f"(cd sr{CURSOR}"),
    (f'echo "$HO{CURSOR}"', f'echo "$HO{CURSOR}'),
    (f"echo ${{HO{CURSOR}}}", f"echo ${{HO{CURSOR}"),
    (f"x = ![git st{CURSOR}]", f"x = ![git st{CURSOR}"),
    (f"echo @(os.pa{CURSOR})", f"echo @(os.pa{CURSOR}"),
    (f"x = f(os.pa{CURSOR})", f"x = f(os.pa{CURSOR}"),
    (f"if a: for f in fs: f(os.pa{CURSOR})", f"if a: for f in fs: f(os.pa{CURSOR}"),
    (
        f"with open(p) as fh: $ cat @(fh.na{CURSOR})",
        f"with open(p) as fh: $ cat @(fh.na{CURSOR}",
    ),
    (f'x = f"{{os.pa{CURSOR}}}"', f'x = f"{{os.pa{CURSOR}'),
    (f'$EDITOR = "vi{CURSOR}"', f'$EDITOR = "vi{CURSOR}'),
    (f"ls *({CURSOR})", f"ls *({CURSOR}"),
    (f"ls *(.{CURSOR})", f"ls *(.{CURSOR}"),
    (f'x = g"*({CURSOR})"', f'x = g"*({CURSOR}'),
]

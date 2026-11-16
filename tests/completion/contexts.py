"""The table of completion contexts: ("text with ¦ at the cursor", expected).

Rows follow the numbering of the completion study, §3.2. An expected value is a
function of the cursor offset, so that a row does not repeat spans: ``raw`` is the
source text that a candidate replaces (default: the quote and the prefix).
"""

from collections.abc import Callable

from xoxo.completion.contexts import (
    CmdArg,
    CmdName,
    Context,
    EnvAssignVal,
    EnvVar,
    Nothing,
    Quote,
    Redir,
    User,
    Word,
)
from xoxo.syntax.source import Span

Expected = Callable[[int], Context]
CURSOR = "¦"


def _span(cursor: int, raw: str) -> Span:
    return Span(cursor - len(raw), cursor)


def name(
    prefix: str = "", quote: Quote = "", *, start: bool = False, raw: str | None = None
) -> Expected:
    raw = quote + prefix if raw is None else raw
    return lambda c: CmdName(prefix, quote, _span(c, raw), start)


def arg(
    *argv: str | Word, prefix: str = "", quote: Quote = "", raw: str | None = None
) -> Expected:
    """The words are plain strings (raw = value) or ``Word``; the last is the one typed."""
    words = tuple(Word(w, w) if isinstance(w, str) else w for w in argv)
    raw = quote + prefix if raw is None else raw
    return lambda c: CmdArg(words, prefix, quote, _span(c, raw))


def redir(prefix: str = "", quote: Quote = "", *, raw: str | None = None) -> Expected:
    raw = quote + prefix if raw is None else raw
    return lambda c: Redir(prefix, quote, _span(c, raw))


def assign(var: str, prefix: str = "", quote: Quote = "") -> Expected:
    return lambda c: EnvAssignVal(var, prefix, quote, _span(c, quote + prefix))


def env(prefix: str = "", *, braced: bool = False, in_dq: bool = False) -> Expected:
    return lambda c: EnvVar(prefix, braced, in_dq, _span(c, prefix))


def user(prefix: str = "") -> Expected:
    return lambda c: User(prefix, _span(c, prefix))


def nothing(reason: str) -> Expected:
    return lambda c: Nothing(reason)


def sub(raw: str) -> Word:
    """A word with a substitution: it has no value."""
    return Word(raw, None)


# (study row, text, expected)
U_TABLE: list[tuple[str, str, Expected]] = [
    ("1", f"{CURSOR}", name(start=True)),
    ("2", f"im{CURSOR}", name("im", start=True)),
    ("3", f"if{CURSOR}", name("if", start=True)),
    ("4", f"fo{CURSOR}", name("fo", start=True)),
    ("6", f"os.pa{CURSOR}", name("os.pa", start=True)),
    ("9", f"git ch{CURSOR}", arg("git", "ch", prefix="ch")),
    ("9", f"git {CURSOR}", arg("git", "")),
    ("9", f"git commit -m {CURSOR}", arg("git", "commit", "-m", "")),
    ("10", f'git commit -m "fix{CURSOR}', arg("git", "commit", "-m", Word('"fix', "fix"), prefix="fix", quote='"')),
    ("10", f"git commit -m 'fix{CURSOR}", arg("git", "commit", "-m", Word("'fix", "fix"), prefix="fix", quote="'")),
    ("11", f"ls 'my d{CURSOR}", arg("ls", Word("'my d", "my d"), prefix="my d", quote="'")),
    ("11", f"ls my\\ d{CURSOR}", arg("ls", Word("my\\ d", "my d"), prefix="my d", raw="my\\ d")),
    ("12", f"echo $HO{CURSOR}", env("HO")),
    ("12", f"echo ${CURSOR}", env("")),
    ("12", f"echo a$HO{CURSOR}", env("HO")),
    ("13", f'echo "$HO{CURSOR}', env("HO", in_dq=True)),
    ("13", f"echo ${{HO{CURSOR}", env("HO", braced=True)),
    ("13", f'echo "${{HO{CURSOR}', env("HO", braced=True, in_dq=True)),
    ("14", f"echo '$HO{CURSOR}", arg("echo", Word("'$HO", "$HO"), prefix="$HO", quote="'")),
    ("15", f"echo ${{HOME:-{CURSOR}", arg("echo", sub("${HOME:-"), prefix="")),
    ("15", f"echo ${{HOME:-/t{CURSOR}", arg("echo", sub("${HOME:-/t"), prefix="/t")),
    ("18", f'echo "$(git log -1 --format="%{CURSOR}',
     arg("git", "log", "-1", Word('--format="%', "--format=%"), prefix="--format=%", quote='"', raw='--format="%')),
    ("19", f"ls > ou{CURSOR}", redir("ou")),
    ("19", f"ls 2>> {CURSOR}", redir("")),
    ("19", f"cat < {CURSOR}", redir("")),
    ("19", f"cat <{CURSOR}", redir("")),
    ("19", f"cat < 'a b{CURSOR}", redir("a b", "'")),
    ("20", f"make 2> {CURSOR}", redir("")),
    ("20", f"make &> o{CURSOR}", redir("o")),
    ("21", f"FOO={CURSOR}", assign("FOO")),
    ("21", f"FOO=ba{CURSOR}", assign("FOO", "ba")),
    ("21", f'FOO="a b{CURSOR}', assign("FOO", "a b", '"')),
    ("22", f"FOO=bar gi{CURSOR}", name("gi")),
    ("22", f"A=1 B=2 {CURSOR}", name()),
    ("23", f"sudo gi{CURSOR}", arg("sudo", "gi", prefix="gi")),
    ("23", f"time {CURSOR}", arg("time", "")),
    ("24", f"ls | gr{CURSOR}", name("gr")),
    ("24", f"ls |& gr{CURSOR}", name("gr")),
    ("24", f"make && {CURSOR}", name()),
    ("24", f"make || x; {CURSOR}", name(start=True)),
    ("24", f"(cd sr{CURSOR}", arg("cd", "sr", prefix="sr")),
    ("24", f"ls |{CURSOR}", name()),
    ("25", f"ls |$PA{CURSOR}", env("PA")),
    ("26", f"ls |$ {CURSOR}", name()),
    ("33", f"@ rows |> json.dumps |$ jq {CURSOR}", arg("jq", "")),
    ("34", f"x = ?(git st{CURSOR}", arg("git", "st", prefix="st")),
    ("34", f"n = $(echo {CURSOR}", arg("echo", "")),
    ("36", f"if $ git diff --qu{CURSOR}", arg("git", "diff", "--qu", prefix="--qu")),
    ("36", f"if $ {CURSOR}", name()),
    ("38", f"if $ scp host:{CURSOR}", arg("scp", "host:", prefix="host:")),
    ("41", f"for h in hs:\n    $ ssh @(h) up{CURSOR}", arg("ssh", sub("@(h)"), "up", prefix="up")),
    ("44", f"@(build) {CURSOR}", arg(sub("@(build)"), "")),
    ("45", f"ls -la \\\n --colo{CURSOR}", arg("ls", "-la", "--colo", prefix="--colo")),
    ("45", f"ls |\n gr{CURSOR}", name("gr")),
    ("46", f"def f(): $ make && git pu{CURSOR}", arg("git", "pu", prefix="pu")),
    ("48", f"echo $?{CURSOR}", nothing("`$?` is not completed")),
    ("49", f"# x{CURSOR}", nothing("a comment")),
    ("49", f"echo a # b{CURSOR}", nothing("a comment")),
    ("50", f"cd ~/Doc{CURSOR}", arg("cd", "~/Doc", prefix="~/Doc")),
    ("50", f"echo ~ro{CURSOR}", user("ro")),
    ("50", f"echo ~{CURSOR}", user("")),
    ("53", f"ls @{CURSOR}", arg("ls", "@", prefix="@")),
    ("53", f"curl -d @da{CURSOR}", arg("curl", "-d", "@da", prefix="@da")),
    ("54", f"@{CURSOR}", name("@", start=True)),
    ("60", f"x = 5 && {CURSOR}", nothing("`&&` is only valid in a Unix list")),
    ("61", f"make & {CURSOR}", name(start=True)),
    ("64", f'd["{CURSOR}', name("d[", '"', start=True)),
]  # fmt: skip

# P8: closers that the editor inserted after the cursor change nothing.
P8_PAIRS: list[tuple[str, str]] = [
    (f'git commit -m "fix{CURSOR}"', f'git commit -m "fix{CURSOR}'),
    (f"echo $({CURSOR})", f"echo $({CURSOR}"),
    (f"echo 'ab{CURSOR}'", f"echo 'ab{CURSOR}"),
    (f"(cd sr{CURSOR})", f"(cd sr{CURSOR}"),
    (f'echo "$HO{CURSOR}"', f'echo "$HO{CURSOR}'),
    (f"echo ${{HO{CURSOR}}}", f"echo ${{HO{CURSOR}"),
    (f"x = ?(git st{CURSOR})", f"x = ?(git st{CURSOR}"),
]

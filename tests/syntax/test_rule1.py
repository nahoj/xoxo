"""Rule 1: the mode of a character is decided by the text before it.

Scanning a prefix of a text gives the same modes as scanning the whole text, up to the
declared exceptions: a statement whose Unix or Python start depends on what follows
(OPEN-1 and keywords), and the last token of the prefix, which may still grow
(`|$` into `|$ `, `:` into a header colon, `&` into `&&`), which includes the few
characters before the end. And the characters of an "unterminated string literal" of the
whole text: it has no right reading, and a prefix of it can still be closed.
"""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from tests.programs import ALL
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Mode, ScanResult, Tok

STATEMENT_MARKERS = (Tok.STMT_U, Tok.STMT_P, Tok.FILE_DEFAULT_P)
# Measured over 23k random texts with no look-ahead, the only mismatch at the end of a
# prefix is `|$` growing into `|$ `: an operator reads two characters ahead.
LOOK_AHEAD = 2


def char_modes(result: ScanResult, length: int) -> list[Mode | None]:
    """The mode of every character covered by a token (None for the others)."""
    modes: list[Mode | None] = [None] * length
    covered = 0
    for token in result.tokens:
        if token.kind is Tok.ERROR and token.start < covered:
            continue  # errors found after the fact overlap the text they refer to
        covered = max(covered, token.end)
        for i in range(token.start, token.end):
            modes[i] = token.mode
    return modes


def statement_kinds(result: ScanResult) -> dict[int, Tok]:
    return {t.start: t.kind for t in result.tokens if t.kind in STATEMENT_MARKERS}


def check_prefixes(text: str, default: Mode) -> None:
    src = SourceFile("t", text)
    full = scan(src, default=default)
    full_modes = char_modes(full, len(text))
    full_statements = statement_kinds(full)
    unterminated = {
        i
        for t in full.tokens
        if t.diagnostic is not None
        and t.diagnostic.message == "unterminated string literal"
        for i in range(t.start, t.end)
    }
    boundaries = sorted({t.end for t in full.tokens if t.end > t.start})
    for n in boundaries:
        prefix = scan(src, default=default, stop=n)
        # The end of the prefix may still change what it is: an operator reads at most
        # three characters ahead (`|$ `), and the last token may still grow.
        last = max((t.start for t in prefix.tokens if t.end > t.start), default=0)
        limit = max(0, min(last, n - LOOK_AHEAD))
        # A statement that started differently was classified by what followed on its
        # first line (OPEN-1, keywords): the one bounded look-ahead of the language.
        prefix_statements = statement_kinds(prefix)
        for start in sorted(
            set(prefix_statements) | {s for s in full_statements if s < n}
        ):
            if full_statements.get(start) is not prefix_statements.get(start):
                assert "\n" not in text[start:n].replace("\\\n", ""), (text, n, start)
                limit = min(limit, start)
        prefix_modes = char_modes(prefix, n)
        # Only characters that both scans cover: one scan may leave whitespace bare
        # where the other has a token over it (an ERROR token for a whole literal).
        for i in range(limit):
            if i in unterminated:
                continue
            before, after = prefix_modes[i], full_modes[i]
            assert before is None or after is None or before is after, (text, n, i)


FRAGMENTS = [
    "ls", "-la", "x", "1", "git", "cd", "make", " ", "  ", "\n", "\n    ", ";", "#",
    "|", "||", "&&", "&", "|&", "|>", "<|", "|$ ", "|$", "<", ">", ">>", "2>",
    "2>&1", "&>", "'", '"', "'''", '"""', "f'", 'f"', "\\", "\\\n", "$", "$ ", "@", "@ ",
    "@@", "$X", "${X}", "${X:-d}", "$?", "$(", "![", "!(", " |-e", "@(", "(", ")", "[", "]", "{", "}",
    "{a,b}", "=", "==", "+=", ":", "if", "else", "for", "in", "def", "lambda", "not",
    "return", "import", ".", ",", "~", "*", "!", "=>", "FOO=1", "host:", "@deco",
    "{ ", " }", "${ ", "; }", "{ a; }", "[ch]", "[]a]", "[(]", "\\[", "\\}", "if a: ", "for x in y: ", "with open(p) as fh: ", "if a: if b: ", "for f in fs: $ ", ": for f in fs: ", "else: ", "match x: ", "case 1: ", "\\\n", "$ ls", "@ x", "if $ a:", "x = $(ls)", "p'", 'p"', 'pf"{', "Rp'", 'p"a" ', "print(", "f(a, b)", " else: ", " except E: ", "if a: x() else: ", "@ if a: ", "@ for x in y: ", "print(x)", "os.f(", "; ", "@thread x",
    "export ", "local -x ", "local ", "export", "-x ",
    "g'", 'g"', 'gp"', 'g"a b"', 'g"*.py"', 'g"$(ls)*"', "g'\"a\"'", 'g"{a,b}"', 'fg"', 'g"@(x)"',
    "[[ ", " ]]", "[[ a == ", " =~ ", "[[ $x =~ (a ", " && ! ",
    "( x = 1; ", "( if a:\n", "{ for x in y: ", "\n  ", "![ pass ", "|-e",
]  # fmt: skip


@settings(max_examples=400, deadline=None)
@given(text=st.lists(st.sampled_from(FRAGMENTS), min_size=1, max_size=12).map("".join))
@pytest.mark.parametrize("default", [Mode.U, Mode.P])
def test_modes_of_a_prefix_are_modes_of_the_whole(text: str, default: Mode) -> None:
    check_prefixes(text, default)


@settings(max_examples=150, deadline=None)
@given(
    lines=st.lists(st.sampled_from(ALL), min_size=1, max_size=4).map("\n".join),
    tail=st.lists(st.sampled_from(FRAGMENTS), max_size=5).map("".join),
)
def test_modes_of_a_prefix_on_whole_lines(lines: str, tail: str) -> None:
    check_prefixes(lines + tail, Mode.U)


# Found by hypothesis: one scan leaves the whitespace bare, the other covers it with
# the ERROR token of a whole literal, so the modes were compared against nothing.
REGRESSIONS = [
    ("f'{if $ a:\n    &&f'@(|$}=\n", Mode.P),
    # the look-ahead of rule 4 stops at the line end, also inside a quote
    ("'\n'x = $(ls)", Mode.U),
    ('"""a\nb""" = 1', Mode.U),
    # rule 6 (a call in the first word) against rule 4's P2 error
    ("f(a, b)$(x = $(ls)", Mode.U),
    ('print(1, 2, sep = "-")', Mode.U),
    # a whole that is one unterminated string; a prefix can still be closed
    ('pf"{g"a b" }(\n', Mode.P),
]


def test_an_error_over_a_capture_opener_does_not_break_the_order() -> None:
    """Found by hypothesis (seed 24) after T7.0e: `@$(` is an ERROR over 0-3 and the
    capture at 1-3 is scanned all the same."""
    for default in Mode:
        scan(SourceFile("t", "@$("), default=default)


@pytest.mark.parametrize(("text", "default"), REGRESSIONS)
def test_regressions(text: str, default: Mode) -> None:
    check_prefixes(text, default)


@pytest.mark.parametrize("text", ALL)
def test_spec_examples(text: str) -> None:
    check_prefixes(text, Mode.U)
    check_prefixes(text + "\n", Mode.U)


def test_the_declared_exception_is_real() -> None:
    """`x` is a command until ` = ` follows: the prefix is not the whole."""
    src = SourceFile("t", "x = 5")
    assert scan(src, stop=1).tokens[0].kind is Tok.STMT_U
    assert scan(src).tokens[0].kind is Tok.STMT_P


@given(text=st.text(alphabet="ab $@()[]{}|&;:<>'\"\\\n#=!?~*.f", max_size=30))
@example("![:[]]")  # the error of the glob class, inside the word
@settings(max_examples=300, deadline=None)
def test_scanning_always_terminates_and_stays_in_order(text: str) -> None:
    for default in Mode:
        result = scan(SourceFile("t", text), default=default)
        position = 0
        for token in result.tokens:
            assert token.start <= token.end <= len(text)
            if token.kind.name == "ERROR":
                # An ERROR may cover text that tokens follow: `@$(` is
                # reported over three characters while its `$(` is still scanned.
                position = max(position, token.start)
            elif token.diagnostic is None or token.start >= position:
                assert token.start >= position
                position = token.end
        assert result.stack[0].kind.name == "MODULE"

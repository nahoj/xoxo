"""g-strings (T26.2, decision 154): GLOB_OPEN, the word in a U_GLOB frame, GLOB_CLOSE."""

import pytest

from tests.syntax.helpers import frames, modes, scanned, show
from xoxo.syntax.tokens import Mode, Tok

P = "STMT_P"

GLOBS = [
    ('x = g"*.py"', f'{P} PY[x] PY[=] GLOB_OPEN[g"] W_TEXT[*.py] GLOB_CLOSE["]'),
    ("x = gp'*'", f"{P} PY[x] PY[=] GLOB_OPEN[gp'] W_TEXT[*] GLOB_CLOSE[']"),
    ('x = pg"a"', f'{P} PY[x] PY[=] GLOB_OPEN[pg"] W_TEXT[a] GLOB_CLOSE["]'),
    ('x = g""', f'{P} PY[x] PY[=] GLOB_OPEN[g"] GLOB_CLOSE["]'),
    ('x = g"$D/*.{py,md}"',
     f'{P} PY[x] PY[=] GLOB_OPEN[g"] VAR[$D] W_TEXT[/*.{{py,md}}] GLOB_CLOSE["]'),
    ('x = g"$(echo "a")*"',
     f'{P} PY[x] PY[=] GLOB_OPEN[g"] SUBST_OPEN[$(] W_TEXT[echo] DQ_OPEN["] DQ_TEXT[a] '
     'DQ_CLOSE["] CLOSE[)] W_TEXT[*] GLOB_CLOSE["]'),
    ("x = g'\"a b\"*'",
     f"{P} PY[x] PY[=] GLOB_OPEN[g'] DQ_OPEN[\"] DQ_TEXT[a b] DQ_CLOSE[\"] W_TEXT[*] "
     "GLOB_CLOSE[']"),
    ('x = g"a\\"b"',
     f'{P} PY[x] PY[=] GLOB_OPEN[g"] W_TEXT[a] W_ESC[\\"] W_TEXT[b] GLOB_CLOSE["]'),
    ('x = g"#a=b"',
     f'{P} PY[x] PY[=] GLOB_OPEN[g"] W_TEXT[#a=b] GLOB_CLOSE["]'),
    ('x = g"@(d)/*"',
     f'{P} PY[x] PY[=] GLOB_OPEN[g"] PSUBST_OPEN[@(] PY[d] CLOSE[)] W_TEXT[/*] '
     'GLOB_CLOSE["]'),
    ('g"*"[0]', f'{P} GLOB_OPEN[g"] W_TEXT[*] GLOB_CLOSE["] PY_OPEN[[] PY[0] PY_CLOSE[]]'),
    ('x = f"{g\'*\'}"',
     f"{P} PY[x] PY[=] PY_STR[f\"{{] GLOB_OPEN[g'] W_TEXT[*] GLOB_CLOSE['] PY_STR[}}\"]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), GLOBS)
def test_g_strings(text: str, expected: str) -> None:
    assert show(text, Mode.P) == expected


def test_the_value_of_the_opener_says_whether_paths() -> None:
    tokens = scanned('x = g"a"; y = gp"a"; z = pg"a"', Mode.P).tokens
    assert [t.value for t in tokens if t.kind is Tok.GLOB_OPEN] == ["", "p", "p"]


def test_modes_inside_and_around_a_g_string() -> None:
    assert modes('x = g"$D*"', Mode.P) == "PPPPUUP"
    assert modes('x = g""', Mode.P) == "PPPPP"


def test_what_follows_a_g_string_is_read_as_after_a_string() -> None:
    result = scanned('x = g"a" if y else z', Mode.P)
    assert not result.diagnostics


def test_a_closer_inside_a_g_string_ends_no_frame_below() -> None:
    # the `}` is an unmatched closer of the word, not the end of `${`
    result = scanned('${ echo @(g"}") }', Mode.U)
    assert [d.message for d in result.diagnostics] == ["unmatched `}`"]


def test_an_open_g_string_leaves_its_frame_when_scanning_a_prefix() -> None:
    text = 'x = g"sr'
    assert frames(text, Mode.P, stop=len(text)) == ["MODULE", "P_REGION", "U_GLOB"]


def test_an_open_quote_inside_a_prefix_stays_open() -> None:
    text = "x = g\"a'b"
    assert frames(text, Mode.P, stop=len(text))[-2:] == ["U_GLOB", "U_SQ"]


@pytest.mark.parametrize("text", ['x = g"*', 'x = g"*\ny = 1', 'x = g"a\\\nb"'])
def test_a_g_string_ends_at_its_line(text: str) -> None:
    result = scanned(text, Mode.P)
    assert [d.message for d in result.diagnostics] == ["unterminated g-string"]
    assert result.diagnostics[0].span.start == 4


def test_the_next_line_scans_as_usual_after_an_unterminated_g_string() -> None:
    result = scanned('x = g"*\ny = 1', Mode.P)
    kinds = [t.kind for t in result.tokens]
    assert kinds.count(Tok.STMT_P) == 2
    assert len(result.diagnostics) == 1


@pytest.mark.parametrize("text", ['x = g"it\'s*"', "x = g'a\"b*'"])
def test_a_quote_of_the_other_kind_must_close_on_the_line(text: str) -> None:
    result = scanned(text + "\ny = 1", Mode.P)
    assert [d.message for d in result.diagnostics] == ["unterminated g-string"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('x = g"a b"', "a blank is not allowed in a g-string yet"),
        ('x = g"a;b"', "`;` is not allowed in a g-string yet"),
        ('x = g"a|b"', "`|` is not allowed in a g-string yet"),
        ('x = g"a>b"', "`>` is not allowed in a g-string yet"),
        ('x = g"a)"', "`)` inside a g-string"),
        ('x = g"(a)"', "`(` inside a word"),
        ('x = g"{a"', "unclosed `{`"),
        ('x = g"""a"""', "a g-string has one quote, not three"),
        ('x = fg"a"', "a g-string has no replacement fields"),
        ('x = os.g"a"', "a xoxo form cannot be used here"),
        ('x = g"a" "b"', "a g-string cannot be joined to another string"),
        ('x = "a" g"b"', "a g-string cannot be joined to another string"),
    ],
)
def test_g_string_errors(text: str, message: str) -> None:
    diagnostics = scanned(text, Mode.P).diagnostics
    assert diagnostics[0].message == message


def test_a_blank_run_is_one_error() -> None:
    assert len(scanned('x = g"a  ; b"', Mode.P).diagnostics) == 1


@pytest.mark.parametrize("text", ['x = G"a"', 'x = gr"a"', 'x = gg"a"', 'x = xg"a"'])
def test_not_a_g_prefix_is_a_name_then_a_string(text: str) -> None:
    kinds = [t.kind for t in scanned(text, Mode.P).tokens]
    assert Tok.GLOB_OPEN not in kinds
    assert kinds.count(Tok.PY_STR) == 1


GLUED_GLOB_PREFIXES = ['echo g"x"', "echo gp'x'", 'echo pg"x"', 'echo fg"x"']


@pytest.mark.parametrize("text", GLUED_GLOB_PREFIXES)
def test_g_prefix_glued_to_a_quote_in_a_word_is_an_error(text: str) -> None:
    (diagnostic,) = scanned(text).diagnostics
    word = text[5:-3].rstrip("'\"")
    assert diagnostic.hint == (
        "a word is a glob already: write it without `g` and the quotes, "
        f"or for the text, quote the letters: `'{word}'\"…\"`"
    )


def test_g_prefix_glued_to_a_quote_at_the_line_start_has_its_own_hint() -> None:
    (diagnostic,) = scanned('g"*.py"').diagnostics
    assert diagnostic.hint == (
        "start the line with `@ ` for a glob, "
        "or for the text, quote the letters: `'g'\"…\"`"
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('echo @(g")")', "`)` inside a g-string"),
        ('![echo @(g"]")]', "unmatched `]`"),
        ('$(echo @(g")"))', "`)` inside a g-string"),
    ],
)
def test_a_closer_inside_a_g_string_closes_no_form_below(
    text: str, message: str
) -> None:
    assert scanned(text).diagnostics[0].message == message

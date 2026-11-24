import ast
import itertools

import pytest

from xoxo.syntax.pylex import PATH_PREFIXES, PREFIXES, scan_py_string, string_start


def prefix_cases() -> list[str]:
    cases = []
    for prefix in [*sorted(PREFIXES), "", "U"]:
        for variant in sorted(
            {prefix, prefix.upper(), prefix.capitalize()}
        ):  # sorted: same ids in every xdist worker
            cases.append(f'{variant}"x"')
    return cases


# Complete literals. A tail is appended in the test: the scan must stop at the quote.
COMPLETE = [
    *prefix_cases(),
    "'x'", '"x"', "''", '""', "'''x'''", '"""x"""', "'''a\nb'''", '"""a "q" b"""',
    r"'it\'s'", r'"say \"hi\""', r"'\\'", r"'a\\\''", "'a\\\nb'",
    r"r'\''", r"r'\\'", r'rb"\d+\""', "'''a'b''c'''", "''''a'''", "'''a\\'''b'''",
    'f"{x}"', 'f"a{x}b{y}c"', 'f"{{literal}}"', 'f"{{{x}}}"', 'f"{x!r}"', 'f"{x=}"',
    'f"{x = }"', 'f"{x:>10}"', 'f"{x:{w}}"', 'f"{x!r:>{w}.{p}}"', 'f"{x != y}"',
    'f"{x["k"]}"', "f'{x[\"k\"]}'", 'f"{f\'{y}\'}"', 'f"{f"{y}"}"', 'f"{"a" "b"}"',
    'f"{x:%Y-%m}"', 'f"{d[\'a\']:>{n}}"', 'f"{lambda_}"', 'f"{(lambda y: y)(1)}"',
    'f"{ {1: 2}[1] }"', 'f"{x}\\n"', 'f"\\{x}"', 'f"\\N{DIGIT ONE}{x}"', 'rf"\\N{x}"',
    'f"""{x}\n{y}"""', 'f"{\nx\n}"', 'f"}"', 'f"a}}b"', 'F"{x}"', 'Rf"{x}"',
    'f"{x:\\n}"',
]  # fmt: skip


@pytest.mark.parametrize("literal", COMPLETE)
def test_complete_literal(literal: str) -> None:
    text = literal + " tail"
    scan = scan_py_string(text, 0)
    assert scan is not None
    assert (scan.end, scan.closed) == (len(literal), True)
    assert scan_py_string(literal, 0) == scan  # nothing after it: same result


@pytest.mark.filterwarnings("ignore::SyntaxWarning")
@pytest.mark.parametrize("literal", COMPLETE)
def test_agrees_with_ast(literal: str) -> None:
    """Python parses the literal as one string ending exactly where pylex says."""
    try:
        tree = ast.parse(literal, mode="eval")
    except SyntaxError:
        pytest.skip("not valid Python on its own (a lone `}` or similar)")
    end = tree.body.end_col_offset
    lines = literal.split("\n")
    assert (tree.body.end_lineno, end) == (len(lines), len(lines[-1].encode()))


# (text, end, prefix, quote) for literals that never close.
UNCLOSED = [
    ("'abc", 4, "", "'"),
    ('"abc', 4, "", '"'),
    ("'", 1, "", "'"),
    ("'''abc\ndef", 10, "", "'''"),
    ('"""abc"', 7, "", '"""'),
    ("'''", 3, "", "'''"),
    ("'abc\\", 5, "", "'"),  # a backslash at the very end
    ("rb'abc", 6, "rb", "'"),
    ("'abc\ndef'", 4, "", "'"),  # a one-line literal ends at the newline
    ('"it\\"s', 6, "", '"'),
    ('f"{x', 4, "f", '"'),
    ('f"{x["k', 7, "f", '"'),
    ('f"{x:{w', 7, "f", '"'),
    ('f"abc', 5, "f", '"'),
    ('f"{', 3, "f", '"'),
    ('f"a\nb"', 3, "f", '"'),
    ('f"""{x}\n', 8, "f", '"""'),
    ("f\"{'a", 5, "f", '"'),
    ('f"{f"{y}"', 9, "f", '"'),
]


@pytest.mark.parametrize(("text", "end", "prefix", "quote"), UNCLOSED)
def test_unclosed(text: str, end: int, prefix: str, quote: str) -> None:
    scan = scan_py_string(text, 0)
    assert scan is not None
    got = (scan.end, scan.closed, scan.prefix, scan.quote)
    assert got == (end, False, prefix, quote)


# (literal, [(whole field, expression)]): the outermost replacement fields.
FIELDS = [
    ('f"{x}"', [("{x}", "x")]),
    ('f"a{x}b{y}c"', [("{x}", "x"), ("{y}", "y")]),
    ('f"{{x}}"', []),
    ('f"{{{x}}}"', [("{x}", "x")]),
    ('f"{x!r}"', [("{x!r}", "x")]),
    ('f"{x=}"', [("{x=}", "x=")]),
    ('f"{x:>10}"', [("{x:>10}", "x")]),
    ('f"{x!r:>{w}}"', [("{x!r:>{w}}", "x")]),
    ('f"{x:{w}.{p}}"', [("{x:{w}.{p}}", "x")]),
    ('f"{x["k"]}"', [('{x["k"]}', 'x["k"]')]),
    ('f"{f"{y}"}"', [('{f"{y}"}', 'f"{y}"')]),
    ('f"{ {1: 2}[1] }"', [("{ {1: 2}[1] }", " {1: 2}[1] ")]),
    ('f"{(lambda y: y)(1)}"', [("{(lambda y: y)(1)}", "(lambda y: y)(1)")]),
    ('f"{x != y}"', [("{x != y}", "x != y")]),
    ('f"{a}{b}"', [("{a}", "a"), ("{b}", "b")]),
    ('f"\\N{DIGIT ONE}{x}"', [("{x}", "x")]),
    ('rf"\\N{x}"', [("{x}", "x")]),
    ('f"\\{x}"', [("{x}", "x")]),
    ('f"{$NAME}"', [("{$NAME}", "$NAME")]),
    ('f"{$(ls)}"', [("{$(ls)}", "$(ls)")]),
    ('"{x}"', []),
    ('rb"{x}"', []),
]  # fmt: skip


@pytest.mark.parametrize(("literal", "expected"), FIELDS)
def test_fields(literal: str, expected: list[tuple[str, str]]) -> None:
    scan = scan_py_string(literal, 0)
    assert scan is not None and scan.closed
    got = [
        (literal[f.start : f.end], literal[f.start + 1 : f.expr_end])
        for f in scan.fields
    ]
    assert got == expected
    assert all(f.closed for f in scan.fields)


def test_open_field() -> None:
    text = 'f"a{x.y'
    scan = scan_py_string(text, 0)
    assert scan is not None and not scan.closed
    (field,) = scan.fields
    assert (field.start, field.expr_end, field.end, field.closed) == (3, 7, 7, False)
    assert text[field.start + 1 : field.expr_end] == "x.y"


def test_flags() -> None:
    flags = [
        (text, (s.raw, s.is_bytes, s.formatted))
        for text in ['r"x"', 'Rb"x"', 'bR"x"', 'f"x"', 'rT"x"', '"x"']
        if (s := scan_py_string(text, 0))
    ]
    assert flags == [
        ('r"x"', (True, False, False)),
        ('Rb"x"', (True, True, False)),
        ('bR"x"', (True, True, False)),
        ('f"x"', (False, False, True)),
        ('rT"x"', (True, False, True)),
        ('"x"', (False, False, False)),
    ]


def test_starts_at_pos() -> None:
    text = "x = rb'a' + 1"
    scan = scan_py_string(text, 4)
    assert scan is not None
    assert (scan.start, scan.prefix, scan.body_start, scan.end) == (4, "rb", 7, 9)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "x",
        "x'a'",
        'abc"x"',
        "bu'x'",
        "ur'x'",
        "bf'x'",
        "rbr'x'",
        "1'x'",
        " 'x'",
        "r",
    ],
)
def test_no_string_starts_here(text: str) -> None:
    assert scan_py_string(text, 0) is None
    assert string_start(text, 0) is None


def test_every_prefix_combination_is_decided() -> None:
    """Only the documented prefixes (in any letter case) start a string."""
    letters = "rbuftRBUFT"
    accepted = {
        "".join(p)
        for n in (1, 2)
        for p in itertools.product(letters, repeat=n)
        if string_start(f'{"".join(p)}"x"', 0) is not None
    }
    assert {p.lower() for p in accepted} == PREFIXES


def test_path_prefixes_are_p_with_r_and_f_in_any_order() -> None:
    assert {
        "p", "pr", "rp", "pf", "fp", "prf", "rpf", "rfp", "pfr", "fpr", "frp",
    } == PATH_PREFIXES  # fmt: skip


@pytest.mark.parametrize("prefix", sorted(PATH_PREFIXES))
def test_a_p_prefix_in_any_letter_case_of_r_and_f_starts_a_string(prefix: str) -> None:
    for variant in sorted({prefix, prefix.replace("r", "R"), prefix.replace("f", "F")}):
        text = f'{variant}"x"'
        scan = scan_py_string(text, 0)
        assert scan is not None
        assert (scan.path, scan.prefix, scan.body_start) == (
            True, variant, len(variant) + 1
        )  # fmt: skip
        assert scan.formatted == ("f" in prefix)
        assert scan.raw == ("r" in prefix)


@pytest.mark.parametrize(
    "text",
    ['P"x"', 'Pr"x"', 'pb"x"', 'pu"x"', 'pt"x"', 'pp"x"', 'xp"x"', 'prr"x"', 'rpr"x"',
     'prb"x"', 'pfb"x"', 'bpr"x"'],
)  # fmt: skip
def test_not_a_path_prefix(text: str) -> None:
    assert scan_py_string(text, 0) is None
    assert string_start(text, 0) is None


def test_a_plain_string_is_not_a_path() -> None:
    scan = scan_py_string('rf"x"', 0)
    assert scan is not None
    assert not scan.path

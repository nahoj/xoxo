"""The lexer of the prompt: fragments by line, the style, the shared scan."""

from typing import Any

import pytest
from prompt_toolkit.document import Document
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend, FakeSources
from xoxo.completion.engine import Engine
from xoxo.config import config
from xoxo.repl.completer import session_completer
from xoxo.repl.lexer import DEFAULT_STYLE, XoxoLexer, fragment_style, make_style
from xoxo.repl.loop import Repl
from xoxo.runtime import Session
from xoxo.syntax.scan_cache import ScanCache


def lines(text: str, count: int | None = None) -> list[list[tuple[str, str]]]:
    get_line = XoxoLexer(ScanCache()).lex_document(Document(text))
    return [
        [(style, piece) for style, piece, *_ in get_line(n)]
        for n in range(count or text.count("\n") + 1)
    ]


C, W, OP = (
    "class:xoxo.u class:xoxo.u.command",
    "class:xoxo.u class:xoxo.u.word",
    ("class:xoxo.u class:xoxo.u.operator"),
)

# (text, fragments of each line)
ROWS = [
    ("", [[]]),
    ("ls", [[(C, "ls")]]),
    (
        "ls -la | grep py",
        [
            [
                (C, "ls"),
                ("", " "),
                (W, "-la"),
                ("", " "),
                (OP, "|"),
                ("", " "),
                (C, "grep"),
                ("", " "),
                (W, "py"),
            ]
        ],
    ),
    # two lines: a continued pipeline, then a Python statement
    (
        "ls |\n  grep py",
        [
            [(C, "ls"), ("", " "), (OP, "|")],
            [("", "  "), (C, "grep"), ("", " "), (W, "py")],
        ],
    ),
    # the sigil has only its own class (no mode prefix: both modes share it)
    (
        "@ x",
        [
            [
                ("class:xoxo.sigil", "@"),
                ("", " "),
                ("class:xoxo.p class:xoxo.p.name", "x"),
            ]
        ],
    ),
    # a span that crosses a line end is cut at it (a string with a newline)
    (
        "echo 'a\nb'",
        [
            [(C, "echo"), ("", " "), ("class:xoxo.u class:xoxo.u.string", "'a")],
            [("class:xoxo.u class:xoxo.u.string", "b'")],
        ],
    ),
]


@pytest.mark.parametrize(("text", "expected"), ROWS)
def test_fragments_line_by_line(
    text: str, expected: list[list[tuple[str, str]]]
) -> None:
    assert lines(text) == expected


def test_a_line_past_the_end_gives_nothing() -> None:
    get_line = XoxoLexer(ScanCache()).lex_document(Document("ls"))
    assert get_line(1) == [] and get_line(-1) == [] and get_line(99) == []


def test_the_fragments_of_every_line_rebuild_the_text() -> None:
    from tests.programs import ALL

    for text in ALL:
        got = "\n".join("".join(piece for _, piece in line) for line in lines(text))
        assert got == text


def counting_spans(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    import xoxo.repl.lexer as lexer_module

    calls: list[tuple[int, int]] = []
    real = lexer_module.spans

    def counting(text: str, result: Any, start: int = 0, end: int | None = None) -> Any:
        calls.append((start, end or 0))
        return real(text, result, start, end)

    monkeypatch.setattr(lexer_module, "spans", counting)
    return calls


def test_the_lines_of_one_statement_are_read_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "d = {\n" + "".join(f"    'k{i}': {i},\n" for i in range(40)) + "}"
    calls = counting_spans(monkeypatch)
    assert len(lines(text)) == 42
    assert len(calls) == 1


def test_one_line_statements_are_read_once_each(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "\n".join(f"echo {i}" for i in range(40))
    calls = counting_spans(monkeypatch)
    lines(text)
    assert len(calls) == 40


def test_a_nested_line_of_three_headers_is_read_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "with open(p) as fh: for line in fh: if line: print(line)"
    calls = counting_spans(monkeypatch)
    assert len(lines(text)) == 1
    assert len(calls) == 1


def test_the_reading_is_not_kept_between_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lexer = XoxoLexer(ScanCache())
    calls = counting_spans(monkeypatch)
    for _ in range(2):
        lexer.lex_document(Document("echo a\necho b"))(0)
    assert len(calls) == 2


# --- the style ---------------------------------------------------------------------


def color(style: Any, cls: str) -> str:
    return str(style.get_attrs_for_style_str(f"class:xoxo.{cls}").color)


def test_the_default_style_uses_only_ansi_colors_and_no_backgrounds() -> None:
    style = make_style()
    for cls, rule in DEFAULT_STYLE.items():
        for word in rule.split():
            assert word in ("bold", "italic", "underline") or word.startswith("ansi")
        assert style.get_attrs_for_style_str(f"class:xoxo.{cls}").bgcolor in (
            "",
            None,
        )
    assert color(style, "u.command") == "ansigreen"
    assert color(style, "u.word") in ("", "None")  # plain
    assert color(style, "p.name") in ("", "None")


def test_every_class_that_spans_can_have_has_a_default_style() -> None:
    """The style classes."""
    expected = {
        "u.command", "u.command.unknown", "u.word", "u.string", "u.escape",
        "u.variable", "u.operator", "u.redirect", "u.assign", "p.keyword", "p.builtin", "p.number", "p.string",
        "p.operator", "p.name", "p.variable", "sigil", "form", "pipe", "comment",
        "error",
    }  # fmt: skip
    assert set(DEFAULT_STYLE) == expected


def test_an_override_reaches_the_style_with_or_without_the_prefix() -> None:
    style = make_style({"u.command": "ansired", "xoxo.p.keyword": "ansiblue"})
    assert color(style, "u.command") == "ansired"
    assert color(style, "p.keyword") == "ansiblue"
    assert color(style, "u.string") == "ansiyellow"  # the rest is the default


def test_the_mode_class_tints_every_class_of_the_mode() -> None:
    style = make_style({"u": "underline"})
    attrs = style.get_attrs_for_style_str("class:xoxo.u class:xoxo.u.command")
    assert attrs.underline is True


# --- a command that does not exist (decision 162) ---------------------------------

KNOWN = frozenset({"git", "ls"})
UNKNOWN = "u.command.unknown"


def marked(text: str, known: frozenset[str] | None = KNOWN) -> list[str]:
    """The text of the fragments of the class `u.command.unknown`."""
    get_line = XoxoLexer(ScanCache(), lambda: known).lex_document(Document(text))
    return [
        piece
        for n in range(text.count("\n") + 1)
        for style, piece, *_ in get_line(n)
        if style.endswith(UNKNOWN)
    ]


# (text, the command names marked)
UNKNOWN_ROWS = [
    ("gti status", ["gti"]),
    ("git status", []),
    ("ls | gti", ["gti"]),
    ("ls|gti", ["gti"]),
    ("x = $(gti)", ["gti"]),
    ("gti\ngit\nfoo", ["gti", "foo"]),
    ("FOO=1 git", []),
    ("FOO=1 gti", ["gti"]),
    ("./gti", []),
    ("'gti'", []),
    ('"gti" x', []),
    ("$X/gti", []),
    ("gt*", []),
    ("e{a,b}", []),
    ("~/gti", []),
    ("a\\ b", []),
    ("gti\\ b", []),
    ("x=gti", []),
    ("x = 1", []),
]


@pytest.mark.parametrize(("text", "names"), UNKNOWN_ROWS)
def test_a_command_that_does_not_exist_is_marked(text: str, names: list[str]) -> None:
    assert marked(text) == names


def test_nothing_is_marked_without_a_snapshot() -> None:
    assert marked("gti status", None) == []


def test_the_unknown_class_inherits_the_style_of_the_command_class() -> None:
    style = make_style({"u.command": "underline"})
    attrs = style.get_attrs_for_style_str(fragment_style(UNKNOWN))
    assert attrs.underline is True
    assert attrs.color == "ansired"
    off = make_style({UNKNOWN: ""}).get_attrs_for_style_str(fragment_style(UNKNOWN))
    assert off.color == "ansigreen"


def test_a_new_snapshot_changes_the_invalidation_hash() -> None:
    current: list[frozenset[str] | None] = [None]
    lexer = XoxoLexer(ScanCache(), lambda: current[0])
    none = lexer.invalidation_hash()
    assert lexer.invalidation_hash() == none
    current[0] = frozenset({"git"})
    first = lexer.invalidation_hash()
    assert first != none
    assert lexer.invalidation_hash() == first
    current[0] = frozenset({"git", "gti"})
    assert lexer.invalidation_hash() != first


# --- in the REPL -------------------------------------------------------------------


def make_repl(pipe: Any) -> Repl:
    session = Session(FakeBackend(), {})
    session.namespace["__xoxo__"] = session.ops
    return Repl(session, input=pipe, output=DummyOutput())


def test_the_repl_has_a_lexer_and_the_style_of_the_config() -> None:
    saved = dict(config.style)
    config.style["u.command"] = "ansired"
    try:
        with create_pipe_input() as pipe:
            shell = make_repl(pipe)
    finally:
        config.style.clear()
        config.style.update(saved)
    assert isinstance(shell.prompt.lexer, XoxoLexer)
    assert color(shell.prompt.style, "u.command") == "ansired"


def test_the_repl_marks_unknown_commands_once_warm_and_follows_the_names() -> None:
    with create_pipe_input() as pipe:
        shell = make_repl(pipe)
    backend = shell.session.backend
    assert isinstance(backend, FakeBackend)
    lexer = shell.prompt.lexer
    assert isinstance(lexer, XoxoLexer)

    def reds() -> list[str]:
        get_line = lexer.lex_document(Document("gti"))
        return [p for style, p, *_ in get_line(0) if style.endswith(UNKNOWN)]

    backend.commands = {"git": "executable"}
    assert reds() == []  # no snapshot before the warm-up
    shell._on_warm()  # what the warm-up thread calls
    assert reds() == ["gti"]
    snapshot = shell._known
    backend.commands = {"git": "executable", "gti": "alias"}
    shell._refresh_known()  # before the next prompt
    assert reds() == []
    shell._refresh_known()
    assert shell._known is not snapshot
    again = shell._known
    shell._refresh_known()
    assert shell._known is again  # unchanged names keep the object


def test_plain_lines_when_highlighting_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read at each render: `shopt -u highlight` applies to the next keystroke."""
    with create_pipe_input() as pipe:
        lexer = make_repl(pipe).prompt.lexer
    assert isinstance(lexer, XoxoLexer)
    document = Document("ls -la\nx = 1")
    colored = lexer.invalidation_hash()
    assert lexer.lex_document(document)(0) != [("", "ls -la")]
    monkeypatch.setattr(config, "highlight", False)
    assert lexer.invalidation_hash() != colored
    get_line = lexer.lex_document(document)
    assert [get_line(0), get_line(1), get_line(2)] == [
        [("", "ls -la")],
        [("", "x = 1")],
        [],
    ]


def test_the_lexer_and_the_analyzer_hold_the_same_cache() -> None:
    with create_pipe_input() as pipe:
        shell = make_repl(pipe)
    assert isinstance(shell.prompt.lexer, XoxoLexer)
    completer = session_completer(shell.session, None, shell.cache)
    assert shell.prompt.lexer._cache is shell.cache
    assert completer._engine._analyzer._cache is shell.cache  # type: ignore[attr-defined]
    # an engine or analyzer made without one still has its own
    assert Engine(FakeSources())._analyzer._cache is not shell.cache


def test_an_input_typed_at_the_prompt_runs_the_same(
    capfd: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend(stdout=[b"HI\n"])
    session = Session(backend, {})
    session.namespace["__xoxo__"] = session.ops
    with create_pipe_input() as pipe:
        pipe.send_text("echo hi | tr a-z A-Z\r\x04")
        Repl(session, input=pipe, output=DummyOutput()).run()
    assert [c.argv for c in backend.started[0]] == [
        ("echo", "hi"),
        ("tr", "a-z", "A-Z"),
    ]

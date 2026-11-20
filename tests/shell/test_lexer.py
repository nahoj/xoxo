"""The lexer of the prompt (A§12.1): fragments by line, the style, the shared scan."""

from typing import Any

import pytest
from prompt_toolkit.document import Document
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from tests.fakes import FakeBackend, FakeSources
from xoxo.completion.engine import Engine
from xoxo.config import config
from xoxo.runtime import Session
from xoxo.shell.completer import session_completer
from xoxo.shell.lexer import DEFAULT_STYLE, XoxoLexer, make_style
from xoxo.shell.repl import Repl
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
    from tests.cases import ALL

    for text in ALL:
        got = "\n".join("".join(piece for _, piece in line) for line in lines(text))
        assert got == text


def counting_spans(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    import xoxo.shell.lexer as lexer_module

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
    """The classes of A§12.1."""
    expected = {
        "u.command", "u.word", "u.string", "u.escape", "u.variable", "u.operator",
        "u.redirect", "u.assign", "p.keyword", "p.builtin", "p.number", "p.string",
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

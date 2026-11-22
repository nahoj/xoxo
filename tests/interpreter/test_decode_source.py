"""``decode_source``: UTF-8 text in, one line on stderr out."""

import pytest

from xoxo.interpreter.execute import decode_source


def test_valid_text_is_a_source_file() -> None:
    src = decode_source("<stdin>", "echo é\n".encode())
    assert src is not None
    assert (src.name, src.text) == ("<stdin>", "echo é\n")


def test_an_invalid_byte_is_reported_with_its_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert decode_source("<stdin>", b"a\nb\n\xff\n") is None
    assert (
        capsys.readouterr().err
        == "xoxo: <stdin>: line 3: not valid UTF-8 (byte 0xff)\n"
    )

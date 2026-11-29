"""``lsp.server.location_there``: jedi's code point columns in the negotiated encoding."""

from pathlib import Path

import pytest
from lsprotocol import types

from xoxo.lsp import server as lsp_server
from xoxo.lsp.positions import Encoding
from xoxo.lsp.python import There


@pytest.fixture
def source_file(tmp_path: Path) -> Path:
    path = tmp_path / "m.py"
    path.write_text("x = 1\n😀 = 1; name = 2\n", encoding="utf-8")
    return path


# (encoding, expected start and end characters of `name` on line 2)
ROWS = [(Encoding.UTF32, 7, 11), (Encoding.UTF16, 8, 12), (Encoding.UTF8, 10, 14)]


@pytest.mark.parametrize(("enc", "start", "end"), ROWS, ids=[r[0].value for r in ROWS])
def test_there_in_the_negotiated_encoding(
    source_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    enc: Encoding,
    start: int,
    end: int,
) -> None:
    monkeypatch.setattr(type(lsp_server.server), "encoding", enc)
    found = lsp_server.location_there(There(str(source_file), 2, 7, 4))
    assert found.uri == source_file.as_uri()
    assert found.range == types.Range(types.Position(1, start), types.Position(1, end))


def test_there_in_an_unreadable_file(tmp_path: Path) -> None:
    found = lsp_server.location_there(There(str(tmp_path / "gone.py"), 3, 2, 5))
    assert found.range == types.Range(types.Position(2, 2), types.Position(2, 7))

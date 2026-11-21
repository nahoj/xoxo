"""``trace on``: xonsh prints each traced line as a list of pygments tokens, which
used to be printed as that list."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e


def test_trace_prints_text_not_a_token_list(xoxo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    script = tmp_path / "s.xo"
    script.write_text("trace on\ntrace color true\necho hi\n")
    done = xoxo(str(script))
    assert done.returncode == 0, done.stderr
    # Not a terminal: no escape sequences, whatever `trace color` says.
    assert done.stdout == "s.xo:2:trace color true\ns.xo:3:echo hi\nhi\n"

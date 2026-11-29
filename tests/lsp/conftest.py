"""The language server's checks collect Python's warnings: its ``start`` installs the
hook (decision 173), so the in-process tests do too. Each test's own ``catch_warnings``
(pytest's) ends it."""

import pytest

from xoxo.compiler import pywarnings


@pytest.fixture(autouse=True)
def _warnings_hook() -> None:
    pywarnings.install()

"""The client's options: ``initializationOptions`` and ``didChangeConfiguration`` (A§21)."""

import pytest
from lsprotocol import types

from xoxo.config import config
from xoxo.lsp.server import did_change_configuration, server


def change(settings: object) -> tuple[bool, bool]:
    did_change_configuration(types.DidChangeConfigurationParams(settings=settings))
    return config.carapace, config.jedi


def test_settings_under_xoxo_override_the_initialization_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config, "carapace", True)
    monkeypatch.setattr(config, "jedi", True)
    monkeypatch.setattr(server, "initial_options", {"jedi": False})
    assert change({"xoxo": {"carapace": False, "jedi": True}}) == (False, True)
    # the settings are the whole configuration: a key left out goes back
    assert change({"xoxo": {"jedi": "no", "x": 1}}) == (True, False)
    assert change({"carapace": False}) == (True, False)
    assert change({"xoxo": {"carapace": False}}) == (False, False)
    assert change(None) == (True, False)

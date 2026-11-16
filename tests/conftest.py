"""Shared pytest configuration."""

import pytest


def pytest_configure(config: pytest.Config) -> None:
    """Register the markers used by the suite."""
    config.addinivalue_line("markers", "e2e: runs xoxo as a subprocess")
    config.addinivalue_line("markers", "perf: latency budget, run with -m perf")

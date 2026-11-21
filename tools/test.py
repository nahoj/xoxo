"""Run pytest in a sandbox: the real home is out of reach.

    uv run tools/test.py -n auto           the whole suite
    uv run tools/test.py -m perf           any pytest arguments

Linux only, with bubblewrap (`bwrap`). Inside, the system is read-only, `$HOME` is
an empty tmpfs (gone at exit), `/tmp` is private, and only the repository is
writable. The directories of `PATH` under the home are mounted read-only, with the
targets of the links they hold, so that tools such as atuin and carapace are found.
The tests' own guards (`isolated_home`, `real_home_is_left_alone` in
`tests/conftest.py`) still apply when pytest runs without this script.
Standard library only.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _readable(home: Path) -> list[Path]:
    """The `PATH` directories under the home, and where their entries point."""
    found: set[Path] = set()
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        directory = Path(entry)
        if not directory.is_absolute() or not directory.is_dir():
            continue
        if directory.is_relative_to(home):
            found.add(directory)
            found.add(directory.resolve())
            try:
                for child in directory.iterdir():
                    if child.is_symlink():
                        found.add(child.resolve().parent)
            except OSError:
                pass
    base = Path(sys.base_prefix).resolve()  # the interpreter, if under the home
    if base.is_relative_to(home):
        found.add(base)
    # a venv's `bin/python` may name the interpreter through a link (uv's
    # `cpython-3.13-…` for `cpython-3.13.18-…`): each hop's install directory
    hop = Path(sys.executable)
    for _ in range(8):
        if not hop.is_symlink():
            break
        hop = hop.parent / os.readlink(hop)
        if hop.is_absolute() and hop.is_relative_to(home):
            found.add(hop.parent.parent)
    return sorted(p for p in found if p.is_relative_to(home) and p.exists())


def main() -> int:
    bwrap = shutil.which("bwrap")
    if not sys.platform.startswith("linux") or bwrap is None:
        print("tools/test.py needs Linux and bubblewrap (`bwrap`)", file=sys.stderr)
        return 2
    home = Path.home().resolve()
    args = [bwrap, "--ro-bind", "/", "/", "--tmpfs", str(home)]
    for path in _readable(home):
        args += ["--ro-bind", str(path), str(path)]
    args += [
        "--bind", str(ROOT), str(ROOT),
        "--tmpfs", "/tmp",
        "--dev-bind", "/dev", "/dev",
        "--proc", "/proc",
        "--die-with-parent",
        "--setenv", "XOXO_TEST_SANDBOX", "1",
        "--chdir", str(ROOT),
        sys.executable, "-m", "pytest", *sys.argv[1:],
    ]  # fmt: skip
    os.execv(bwrap, args)


if __name__ == "__main__":
    sys.exit(main())

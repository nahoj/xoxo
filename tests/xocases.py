"""Test cases written as xoxo text: the `.xo` files of `tests/cases/`.

A case file is still xoxo, so an editor highlights it through xoxo-lsp. A case is the
text as typed, followed by what it should give:

- ``#> `` one line of the expected stdout of ``xoxo -c TEXT`` (``#>`` alone: an empty line)
- ``#? N`` the expected exit status of ``xoxo -c TEXT`` (0 when not given)
- ``#=`` alone, then the expected lowering as Python code, up to the next blank line.
  ``O`` stands for ``__xoxo__``. The lowering and this code are compared as ASTs, so the
  code may be laid out freely. Read as xoxo, it is Python: the editor highlights it so.

A case with a ``#=`` block is a lowering case; a case with ``#>`` or ``#?`` lines, or with
no expectation at all (stdout empty, status 0), is a run case. A case may be both: the
``#=`` block comes last.

Cases are separated by blank lines. Before a case's text, ``# `` lines are notes (they
are not part of the case) and ``#: `` lines are directives:

- ``#: interactive``, ``#: script``: lower as at the prompt, or as in a script (the default)
- ``#: blank-lines``: the text runs up to the first expectation line, blank lines included
- ``#: no-eol``: the expected stdout has no final newline

A block of directives alone sets them for every case after it in the file. A case with
expectations and no text is the empty program.
"""

import ast
import dataclasses
import re
from pathlib import Path

import pytest

CASES = Path(__file__).parent / "cases"
_MARKERS = ("#>", "#?")
_LOWERING = "#="
_DIRECTIVES = frozenset({"interactive", "script", "blank-lines", "no-eol"})


@dataclasses.dataclass(frozen=True)
class Case:
    path: Path
    line: int  # of the first line of text (or of the first expectation)
    text: str
    lowering: str | None  # None: not a lowering case
    stdout: str | None  # None: not a run case
    status: int
    interactive: bool

    @property
    def id(self) -> str:
        first = self.text.split("\n", 1)[0]
        return f"{self.path.name}:{self.line} {first}"

    def show(self) -> str:
        """The case as a failure message shows it."""
        return f"{self.path.name}:{self.line}\n{self.text}"


def run_expectations(stdout: str, status: int) -> str:
    """``stdout`` and ``status`` as the lines of a case file, for a failure to show: the
    actual side can be pasted into the file. Output without a final newline ends in
    ``(no-eol)``."""
    # `wc` pads its numbers on macOS: blanks around a line do not count
    lines = [line.strip() for line in stdout.split("\n")]
    if stdout.endswith("\n"):
        lines.pop()
    elif stdout:
        lines[-1] += "(no-eol)"
    out = [f"#> {line}" if line else "#>" for line in lines if stdout]
    if status:
        out.append(f"#? {status}")
    return "\n".join(out)


def lowering_dump(module: ast.Module) -> str:
    """``ast.dump`` of a lowering, with ``__xoxo__`` named ``O`` as in the case files.

    The functions of bodies are numbered from 0 in order of appearance: their real
    numbers are unique in the process."""
    dump = ast.dump(module).replace("Name(id='__xoxo__'", "Name(id='O'")
    numbers: dict[str, str] = {}
    return re.sub(
        r"__xoxo_b\d+__",
        lambda match: numbers.setdefault(match[0], f"__xoxo_b{len(numbers)}__"),
        dump,
    )


class CaseFileError(Exception):
    pass


def _marker(line: str) -> str | None:
    for marker in _MARKERS:
        if line == marker or line.startswith(marker + " "):
            return marker
    return None


def _rest(line: str) -> str:
    return line[3:]  # after the marker and its space


def parse(path: Path) -> list[Case]:
    """The cases of one file."""
    cases: list[Case] = []
    defaults: set[str] = set()
    lines = path.read_text().split("\n")
    i = 0

    def fail(message: str) -> CaseFileError:
        return CaseFileError(f"{path}:{i + 1}: {message}")

    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        directives = set(defaults)
        own: set[str] = set()
        while (
            i < len(lines)
            and lines[i].startswith("#")
            and _marker(lines[i]) is None
            and lines[i] != _LOWERING
        ):
            if lines[i].startswith("#:"):
                for word in lines[i][2:].split():
                    if word not in _DIRECTIVES:
                        raise fail(f"unknown directive {word!r}")
                    own.add(word)
            i += 1
        if "interactive" in own:
            directives.discard("script")
        if "script" in own:
            directives.discard("interactive")
        directives |= own
        start = i
        text: list[str] = []
        while i < len(lines) and _marker(lines[i]) is None and lines[i] != _LOWERING:
            if not lines[i].strip() and "blank-lines" not in directives:
                break
            text.append(lines[i])
            i += 1
        expected: dict[str, list[str]] = {marker: [] for marker in _MARKERS}
        while i < len(lines) and (marker := _marker(lines[i])) is not None:
            expected[marker].append(_rest(lines[i]))
            i += 1
        lowering = None
        if i < len(lines) and lines[i] == _LOWERING:
            i += 1
            code: list[str] = []
            while i < len(lines) and lines[i].strip():
                code.append(lines[i])
                i += 1
            lowering = "\n".join(code)
        if i < len(lines) and lines[i].strip():
            raise fail("a case ends at a blank line")
        if not text and lowering is None and not any(expected.values()):
            if own and i == start:  # a block of directives alone
                defaults = directives
            continue
        if len(expected["#?"]) > 1:
            raise fail("more than one `#?`")
        runs = bool(expected["#>"] or expected["#?"]) or lowering is None
        stdout = None
        if runs:
            stdout = "".join(line + "\n" for line in expected["#>"])
            if "no-eol" in directives:
                stdout = stdout.removesuffix("\n")
        cases.append(
            Case(
                path=path,
                line=start + 1,
                text="\n".join(text),
                lowering=lowering,
                stdout=stdout,
                status=int(expected["#?"][0]) if expected["#?"] else 0,
                interactive="interactive" in directives,
            )
        )
    return cases


def all_cases() -> list[Case]:
    return [case for path in sorted(CASES.glob("*.xo")) for case in parse(path)]


def lowering_cases() -> list[object]:
    """``pytest.param``s of the lowering cases."""
    return [pytest.param(c, id=c.id) for c in all_cases() if c.lowering is not None]


def run_cases() -> list[object]:
    """``pytest.param``s of the run cases."""
    return [pytest.param(c, id=c.id) for c in all_cases() if c.stdout is not None]

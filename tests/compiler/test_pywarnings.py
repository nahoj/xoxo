"""Python's warnings of a check, collected per thread (decision 173)."""

import threading
import warnings
from collections.abc import Iterator

import pytest

from xoxo.compiler import analyse, pywarnings
from xoxo.syntax import SourceFile


@pytest.fixture(autouse=True)
def hook(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The hook is put in place for the test and the previous one comes back after."""
    monkeypatch.setattr(warnings, "showwarning", warnings.showwarning)
    pywarnings.install()
    yield


def lines(text: str) -> list[int]:
    """The lines of the warnings of ``text``."""
    src = SourceFile("<w>", text)
    return [src.line_col(d.span.start)[0] for d in analyse(src, warnings=True).warnings]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('x = "\\d"\n', [1]),
        ("x = 0\nif x is 1: pass\n", [2]),  # a warning of compile()
        ('$ echo @("\\d")\n', [1]),  # an `expr` region
        ('a = 1\nb = 2\nif a: x = "\\d"\n', [3]),  # a nested line
        ("x = 1\n", []),
    ],
    ids=["string", "is literal", "expr region", "nested line", "none"],
)
def test_the_warnings_of_a_text(text: str, expected: list[int]) -> None:
    assert lines(text) == expected


def test_the_same_text_twice_warns_twice() -> None:
    assert lines('x = "\\d"\n') == [1]
    assert lines('x = "\\d"\n') == [1]


def test_a_warning_spans_its_line_from_the_first_non_blank() -> None:
    text = 'if 1:\n    x = "\\d"  \n'
    [found] = analyse(SourceFile("<w>", text), warnings=True).warnings
    assert text[found.span.start : found.span.end] == 'x = "\\d"  '
    assert "invalid escape sequence" in found.message


def test_threads_collect_their_own() -> None:
    results: dict[str, set[tuple[int, ...]]] = {"warned": set(), "clean": set()}

    def work(name: str, text: str) -> None:
        for _ in range(50):
            results[name].add(tuple(lines(text)))

    threads = [
        threading.Thread(target=work, args=("warned", 'x = "\\d"\n')),
        threading.Thread(target=work, args=("clean", "x = 1\n")),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == {"warned": {(1,)}, "clean": {()}}


def test_a_thread_that_does_not_collect_reaches_the_previous_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []
    monkeypatch.setattr(
        warnings, "showwarning", lambda message, *rest: seen.append(str(message))
    )
    pywarnings.install()  # over the recorder: it becomes the previous one

    def work() -> None:
        warnings.warn_explicit("w", SyntaxWarning, "<x>", 1)

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    assert seen == ["w"]
    assert not pywarnings.active()


def test_collecting_nests() -> None:
    with pywarnings.collecting() as outer:
        with pywarnings.collecting() as inner:
            warnings.warn_explicit("in", SyntaxWarning, "<x>", 1)
        warnings.warn_explicit("out", SyntaxWarning, "<x>", 2)
    assert [m for m, _, _ in inner] == ["in"]
    assert [m for m, _, _ in outer] == ["out"]
    assert not pywarnings.active()


def test_install_is_idempotent_and_the_filters_stay() -> None:
    before = list(warnings.filters)
    pywarnings.install()
    pywarnings.install()
    lines('x = "\\d"\n')
    assert warnings.filters == before
    assert pywarnings.installed()

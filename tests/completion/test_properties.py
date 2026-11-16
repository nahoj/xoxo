"""Properties of ``analyze`` (completion study §4.8)."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.cases import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.completion.analyze import analyze
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Tok

texts = st.lists(st.sampled_from([*FRAGMENTS, *ALL]), min_size=1, max_size=10).map(
    "".join
)


@settings(max_examples=300, deadline=None)
@given(text=texts, suffix=texts, data=st.data())
def test_text_after_the_cursor_changes_nothing(
    text: str, suffix: str, data: st.DataObject
) -> None:
    """The kind of context is read from the text before the cursor only (rule 1)."""
    cursor = data.draw(st.integers(0, len(text)))
    assert analyze(text[:cursor], cursor) == analyze(text[:cursor] + suffix, cursor)


@settings(max_examples=300, deadline=None)
@given(text=texts, data=st.data())
def test_the_kind_of_a_prefix_is_that_of_the_whole(
    text: str, data: st.DataObject
) -> None:
    """`kind(analyze(t[:c], c)) == kind(analyze(t, c))`, up to the declared OPEN-1
    look-ahead: a first word that is only an assignment target once ` = ` follows."""
    cursor = data.draw(st.integers(0, len(text)))
    whole = scan(SourceFile("t", text))
    markers = {
        t.start: t.kind for t in whole.tokens if t.kind in (Tok.STMT_U, Tok.STMT_P)
    }
    prefix = scan(SourceFile("t", text), stop=cursor)
    for token in prefix.tokens:
        if (
            token.kind in (Tok.STMT_U, Tok.STMT_P)
            and markers.get(token.start) is not token.kind
        ):
            return  # the classification of this statement depends on what follows
    assert type(analyze(text[:cursor], cursor)) is type(analyze(text, cursor))


@settings(max_examples=200, deadline=None)
@given(text=texts, data=st.data())
def test_analyze_never_raises(text: str, data: st.DataObject) -> None:
    analyze(text, data.draw(st.integers(-3, len(text) + 3)))


def test_analyze_does_not_look_at_the_process(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:  # type: ignore[no-untyped-def]
    """The same text gives the same context whatever PATH, the environment, the cwd."""
    cases = [("git ch", 6), ("echo $HO", 8), ("x = os.pa", 9), ("ls ", 3), ("im", 2)]
    before = [analyze(t, c) for t, c in cases]
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "git").write_text("")
    assert [analyze(t, c) for t, c in cases] == before

"""Properties of ``analyze`` (completion study §4.8)."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.programs import ALL
from tests.syntax.test_rule1 import FRAGMENTS
from tests.syntax.test_scan_cache import PIECES, apply_edit, edits
from xoxo.completion.analyze import Analyzer, analyze
from xoxo.completion.contexts import (
    CmdArg,
    CmdName,
    EnvAssignVal,
    EnvVar,
    GlobQualifiers,
    Program,
    Py,
    PyStrPath,
    Redir,
    User,
)
from xoxo.syntax.scanner import scan
from xoxo.syntax.source import SourceFile
from xoxo.syntax.tokens import Mode, ScanResult, Tok

STATEMENTS = (Tok.STMT_U, Tok.STMT_P)

texts = st.lists(st.sampled_from([*FRAGMENTS, *ALL]), min_size=1, max_size=10).map(
    "".join
)


U_CONTEXTS = (
    CmdName,
    CmdArg,
    Redir,
    EnvAssignVal,
    EnvVar,
    User,
    Program,
    GlobQualifiers,
)
P_CONTEXTS = (Py, PyStrPath)
# Tokens after which the text is not of their own mode: structure (a newline, a `;`)
# and the openers of a form of the other mode (`@(`, `$(`). Also the operators that
# may still grow into another token when more is typed (`|` into `||`, `&` into `&&`,
# `:` into a header colon: the growable endings of test_rule1).
STRUCTURE = frozenset(
    {
        Tok.STMT_U, Tok.STMT_P, Tok.NEWLINE, Tok.SEMI, Tok.AMP, Tok.COMMENT, Tok.CONT,
        Tok.HEADER_COLON, Tok.INDENT, Tok.FILE_DEFAULT_P, Tok.ERROR, Tok.PIPE,
        Tok.UPIPE, Tok.REDIR, Tok.LPIPE, Tok.VPIPE, Tok.CAPTURE_FLAGS,
        Tok.SUBST_OPEN, Tok.PSUBST_OPEN, Tok.RESULT_OPEN, Tok.JOB_OPEN, Tok.SUBSHELL_OPEN,
        Tok.UNCAPTURED_OPEN,
    }
)  # fmt: skip


def _target_errors(result: ScanResult) -> set[int]:
    """Where the scan found a statement whose first word is an invalid target."""
    return {
        d.span.start
        for d in result.diagnostics
        if d.message.startswith("this assignment target")
    }


@settings(max_examples=400, deadline=None)
@given(text=texts, data=st.data())
def test_the_context_at_the_end_of_a_token_is_of_its_mode(
    text: str, data: st.DataObject
) -> None:
    """With the cursor at the end of a token of the whole scan, a U context means
    that the token is U text and a P context that it is P text. Skipped: structure
    tokens and statements whose mode depends on what follows (OPEN-1)."""
    whole = scan(SourceFile("t", text))
    # A g-string's opener is P text, the cursor after it is in its U word (T26.3). A
    # lone `@` at a word start is literal in the whole text, and where the text may go
    # on (a prefix) the start of `@name` (T36.1).
    tokens = [
        t
        for t in whole.tokens
        if t.end > t.start
        and t.kind not in STRUCTURE
        and t.kind is not Tok.GLOB_OPEN
        and not (t.kind is Tok.W_TEXT and text[t.start : t.end] == "@")
    ]
    if not tokens:
        return
    token = data.draw(st.sampled_from(tokens))
    prefix = scan(SourceFile("t", text), stop=token.end)
    markers = {t.start: t.kind for t in whole.tokens if t.kind in STATEMENTS}
    if any(
        markers.get(t.start) is not t.kind
        for t in prefix.tokens
        if t.kind in STATEMENTS
    ):
        return  # the classification of a statement depends on what follows
    if _target_errors(whole) != _target_errors(prefix):
        return  # so does the error of a target that needs `@ ` (rule 4, P2)
    context = analyze(text[: token.end], token.end)
    if isinstance(context, U_CONTEXTS):
        assert token.mode is Mode.U, (text, token, context)
    elif isinstance(context, P_CONTEXTS):
        assert token.mode is Mode.P, (text, token, context)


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


@settings(max_examples=300, deadline=None)
@given(
    text=st.lists(st.sampled_from(PIECES), min_size=1, max_size=14).map("".join),
    steps=edits(),
    cursors=st.lists(st.integers(0, 1000), min_size=6),
)
def test_the_analyzer_equals_analyze_over_edit_sequences(
    text: str, steps: list[tuple[int, int, str]], cursors: list[int]
) -> None:
    """Reusing the scan of the last call changes nothing but the time it takes."""
    analyzer = Analyzer()
    for edit, cursor in zip(steps, cursors, strict=False):
        text = apply_edit(text, edit)
        at = len(text) * cursor // 1000
        assert analyzer.analyze(text, at) == analyze(text, at)
        assert analyzer.analyze(text, len(text)) == analyze(text, len(text))

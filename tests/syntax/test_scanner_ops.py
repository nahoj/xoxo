"""U operators, redirections, captures, line ends (T2.5)."""

import pytest

from tests.syntax.helpers import frames, scanned, show
from xoxo.syntax.tokens import Tok

S = "STMT_U"

OPERATORS = [
    ("a | b", f"{S} W_TEXT[a] PIPE[|] W_TEXT[b]"),
    ("a |& b", f"{S} W_TEXT[a] PIPE_AMP[|&] W_TEXT[b]"),
    ("a || b", f"{S} W_TEXT[a] OR_OR[||] W_TEXT[b]"),
    ("a && b", f"{S} W_TEXT[a] AND_AND[&&] W_TEXT[b]"),
    ("a|b||c&&d", f"{S} W_TEXT[a] PIPE[|] W_TEXT[b] OR_OR[||] W_TEXT[c] AND_AND[&&] W_TEXT[d]"),
    ("a |> f", f"{S} W_TEXT[a] VPIPE[|>] PY[f]"),
    ("a |> .upper() |> len",
     f"{S} W_TEXT[a] VPIPE[|>] PY[.] PY[upper] PY_OPEN[(] PY_CLOSE[)] VPIPE[|>] PY[len]"),
    ("a <| x", f"{S} W_TEXT[a] LPIPE[<|] PY[x]"),
    ("a |$ b", f"{S} W_TEXT[a] UPIPE[|$] W_TEXT[b]"),
    ("a |$ b |$ c", f"{S} W_TEXT[a] UPIPE[|$] W_TEXT[b] UPIPE[|$] W_TEXT[c]"),
    ("a; b", f"{S} W_TEXT[a] SEMI[;] {S} W_TEXT[b]"),
    ("a &", f"{S} W_TEXT[a] AMP[&]"),
    ("a & # note", f"{S} W_TEXT[a] AMP[&] COMMENT[# note]"),
    ("a &; b", f"{S} W_TEXT[a] AMP[&] SEMI[;] {S} W_TEXT[b]"),
    ("a & b", f"{S} W_TEXT[a] AMP[&] {S} W_TEXT[b]"),
    ("a &\nb", f"{S} W_TEXT[a] AMP[&] NEWLINE[\\n] {S} W_TEXT[b]"),
    ("(a &)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] AMP[&] CLOSE[)]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), OPERATORS)
def test_operators(text: str, expected: str) -> None:
    assert show(text) == expected


# `|$` is an operator only before whitespace; `?` is a glob character.
CONTEXT_SENSITIVE = [
    ("ls |$PAGER", f"{S} W_TEXT[ls] PIPE[|] VAR[$PAGER]"),
    ("ls |$ pager", f"{S} W_TEXT[ls] UPIPE[|$] W_TEXT[pager]"),
    ("ls |$", f"{S} W_TEXT[ls] UPIPE[|$]"),
    ("ls |$\tx", f"{S} W_TEXT[ls] UPIPE[|$] W_TEXT[x]"),
    ("ls file?>out", f"{S} W_TEXT[ls] W_TEXT[file?] REDIR[>] W_TEXT[out]"),
    ("ls file ?> f", f"{S} W_TEXT[ls] W_TEXT[file] W_TEXT[?] REDIR[>] W_TEXT[f]"),
    ("ls ?>f", f"{S} W_TEXT[ls] W_TEXT[?] REDIR[>] W_TEXT[f]"),
    ("ls a?", f"{S} W_TEXT[ls] W_TEXT[a?]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), CONTEXT_SENSITIVE)
def test_context_sensitive_operators(text: str, expected: str) -> None:
    assert show(text) == expected


def test_pipe_dollar_before_the_end_of_a_prefix() -> None:
    """While typing `|$` it may still become `|$NAME`."""
    assert show("ls |$", stop=5) == f"{S} W_TEXT[ls] PIPE[|] VAR[$]"


REDIRECTIONS = [
    ("a < f", f"{S} W_TEXT[a] REDIR[<] W_TEXT[f]"),
    ("a <<< x", f"{S} W_TEXT[a] REDIR[<<<] W_TEXT[x]"),
    ("a > f", f"{S} W_TEXT[a] REDIR[>] W_TEXT[f]"),
    ("a >f", f"{S} W_TEXT[a] REDIR[>] W_TEXT[f]"),
    ("a >> f", f"{S} W_TEXT[a] REDIR[>>] W_TEXT[f]"),
    ("a 2> f", f"{S} W_TEXT[a] REDIR[2>] W_TEXT[f]"),
    ("a 2>> f", f"{S} W_TEXT[a] REDIR[2>>] W_TEXT[f]"),
    ("a &> f", f"{S} W_TEXT[a] REDIR[&>] W_TEXT[f]"),
    ("a &>> f", f"{S} W_TEXT[a] REDIR[&>>] W_TEXT[f]"),
    ("a 2>&1", f"{S} W_TEXT[a] REDIR[2>&1]"),
    ("a 1>&2", f"{S} W_TEXT[a] REDIR[1>&2]"),
    ("a >&2", f"{S} W_TEXT[a] REDIR[>&2]"),
    ("a 2>&1 b", f"{S} W_TEXT[a] REDIR[2>&1] W_TEXT[b]"),
    ("a 2>&1 | b", f"{S} W_TEXT[a] REDIR[2>&1] PIPE[|] W_TEXT[b]"),
    ("a > $f", f"{S} W_TEXT[a] REDIR[>] VAR[$f]"),
    ("a > 'x y'", f"{S} W_TEXT[a] REDIR[>] W_SQ['x y']"),
    ("a > @(f)", f"{S} W_TEXT[a] REDIR[>] PSUBST_OPEN[@(] PY[f] CLOSE[)]"),
    ("a | b > f", f"{S} W_TEXT[a] PIPE[|] W_TEXT[b] REDIR[>] W_TEXT[f]"),
    # only a `2` at the start of a word is a descriptor
    ("echo 1>f", f"{S} W_TEXT[echo] W_TEXT[1] REDIR[>] W_TEXT[f]"),
    ("echo 3>f", f"{S} W_TEXT[echo] W_TEXT[3] REDIR[>] W_TEXT[f]"),
    ("echo a2>f", f"{S} W_TEXT[echo] W_TEXT[a2] REDIR[>] W_TEXT[f]"),
    ("echo 22>f", f"{S} W_TEXT[echo] W_TEXT[22] REDIR[>] W_TEXT[f]"),
    # a redirection may come first; its target is not the command
    (">f cmd", f"{S} REDIR[>] W_TEXT[f] W_TEXT[cmd]"),
    ("> FOO=1 cmd", f"{S} REDIR[>] W_TEXT[FOO=1] W_TEXT[cmd]"),
    ("FOO=1 >f cmd", f"{S} ENV_ASSIGN[FOO=] W_TEXT[1] REDIR[>] W_TEXT[f] W_TEXT[cmd]"),
    # reserved forms
    ("a >(b)", f"{S} W_TEXT[a] ERROR[>(] W_TEXT[b] ERROR[)]"),
    ("a <<(b)", f"{S} W_TEXT[a] ERROR[<<(] PROC_OPEN[<(] {S} W_TEXT[b] CLOSE[)]"),
    # `<(L)`: a word, or a part of one; the rules of `$(`
    ("a <(b)", f"{S} W_TEXT[a] PROC_OPEN[<(] {S} W_TEXT[b] CLOSE[)]"),
    ("a --f=<(b)x", f"{S} W_TEXT[a] W_TEXT[--f=] PROC_OPEN[<(] {S} W_TEXT[b] CLOSE[)] W_TEXT[x]"),
    ("cat =(ls)", f"{S} W_TEXT[cat] ERROR[=(] {S} W_TEXT[ls] CLOSE[)]"),
    ("a < <(b)", f"{S} W_TEXT[a] REDIR[<] PROC_OPEN[<(] {S} W_TEXT[b] CLOSE[)]"),
    ("a <(b <(c))", f"{S} W_TEXT[a] PROC_OPEN[<(] {S} W_TEXT[b] PROC_OPEN[<(] {S} W_TEXT[c] CLOSE[)] CLOSE[)]"),
    ("a <(b | c; d)", f"{S} W_TEXT[a] PROC_OPEN[<(] {S} W_TEXT[b] PIPE[|] W_TEXT[c] SEMI[;] {S} W_TEXT[d] CLOSE[)]"),
    ("a `b`", f"{S} W_TEXT[a] ERROR[`] W_TEXT[b] ERROR[`]"),
    # `{ L }` and `${ L }` (2026-11-22): `}` closes as a whole word
    ("{ a; }", f"{S} BRACE_OPEN[{{] {S} W_TEXT[a] SEMI[;] CLOSE[}}]"),
    ("{ a }", f"{S} BRACE_OPEN[{{] {S} W_TEXT[a] CLOSE[}}]"),
    ("{ a }x }", f"{S} BRACE_OPEN[{{] {S} W_TEXT[a] CLOSE[}}] W_TEXT[x] ERROR[}}]"),
    ("{ a b} }", f"{S} BRACE_OPEN[{{] {S} W_TEXT[a] W_TEXT[b] CLOSE[}}] ERROR[}}]"),
    ("{ a {b} }", f"{S} BRACE_OPEN[{{] {S} W_TEXT[a] W_TEXT[{{b}}] CLOSE[}}]"),
    ("echo [a\nb]", f"{S} W_TEXT[echo] W_TEXT[[a] CONT[\\n] W_TEXT[b]]"),
    ("echo *.[(]x", f"{S} W_TEXT[echo] W_TEXT[*.[(]x]"),
    ("{ a; }> f", f"{S} BRACE_OPEN[{{] {S} W_TEXT[a] SEMI[;] CLOSE[}}] REDIR[>] W_TEXT[f]"),
    ("{a; }", f"{S} W_TEXT[{{a] ERROR[{{] SEMI[;] {S} ERROR[}}]"),
    ("{;", f"{S} W_TEXT[{{] ERROR[{{] SEMI[;]"),
    ("echo { a }", f"{S} W_TEXT[echo] W_TEXT[{{] W_TEXT[a] W_TEXT[}}]"),
    ("echo a }", f"{S} W_TEXT[echo] W_TEXT[a] ERROR[}}]"),
    ("echo ${ a; }", f"{S} W_TEXT[echo] CSUBST_OPEN[${{] {S} W_TEXT[a] SEMI[;] CLOSE[}}]"),
    ("echo ${ a }/x", f"{S} W_TEXT[echo] CSUBST_OPEN[${{] {S} W_TEXT[a] CLOSE[}}] W_TEXT[/x]"),
    ("echo ${ a b}x", f"{S} W_TEXT[echo] CSUBST_OPEN[${{] {S} W_TEXT[a] W_TEXT[b] CLOSE[}}] W_TEXT[x]"),
    ("echo ${HOME}", f"{S} W_TEXT[echo] VAR_BRACED[${{HOME}}]"),
    ('echo "${ a; }/x"', f"{S} W_TEXT[echo] DQ_OPEN[\"] CSUBST_OPEN[${{] {S} W_TEXT[a] SEMI[;] CLOSE[}}] DQ_TEXT[/x] DQ_CLOSE[\"]"),
    ("{ x |$ cat }", f"{S} BRACE_OPEN[{{] {S} W_TEXT[x] UPIPE[|$] W_TEXT[cat] CLOSE[}}]"),
    ("{ $(a }) }", f"{S} BRACE_OPEN[{{] {S} SUBST_OPEN[$(] {S} W_TEXT[a] ERROR[}}] CLOSE[)] CLOSE[}}]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), REDIRECTIONS)
def test_redirections(text: str, expected: str) -> None:
    assert show(text) == expected


# A redirection with no target followed by `&`: the typo `2> &1` (decision 33).
@pytest.mark.parametrize(
    "text", ["make 2> &1", "echo a >& f", "echo a 2>& 1", "make 2> &1 | cat"]
)
def test_a_redirection_with_no_target_before_ampersand(text: str) -> None:
    diagnostic = scanned(text).diagnostics[0]
    assert diagnostic.message.endswith("needs a target")
    assert diagnostic.hint == "`2>&1` is written without spaces"


# Text after a `&` inside a form is an error (decision 33).
@pytest.mark.parametrize("text", ["$(a & b)", "![a & b]", "(a & b)", "{ a & b; }"])
def test_ampersand_followed_by_text_in_a_form_is_an_error(text: str) -> None:
    assert scanned(text).diagnostics[0].message == "`&` must end the command"


# --- a `>`, `2>` or `&>` with no target is an error (no target-less captures) -------

UNTARGETED = [
    ("make >", f"{S} W_TEXT[make] REDIR[>] ERROR[>]"),
    ("make 2>", f"{S} W_TEXT[make] REDIR[2>] ERROR[2>]"),
    ("make &>", f"{S} W_TEXT[make] REDIR[&>] ERROR[&>]"),
    ("make -j8 &>", f"{S} W_TEXT[make] W_TEXT[-j8] REDIR[&>] ERROR[&>]"),
    ("(make -j8 &>)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[make] W_TEXT[-j8] REDIR[&>] ERROR[&>] CLOSE[)]"),
    ("make 2> && x", f"{S} W_TEXT[make] REDIR[2>] ERROR[2>] AND_AND[&&] W_TEXT[x]"),
    ("a | b 2>", f"{S} W_TEXT[a] PIPE[|] W_TEXT[b] REDIR[2>] ERROR[2>]"),
    ("a 2> | b", f"{S} W_TEXT[a] REDIR[2>] ERROR[2>] PIPE[|] W_TEXT[b]"),
    ("a 2> |> f", f"{S} W_TEXT[a] REDIR[2>] ERROR[2>] VPIPE[|>] PY[f]"),
    ("a 2> ; b", f"{S} W_TEXT[a] REDIR[2>] ERROR[2>] SEMI[;] {S} W_TEXT[b]"),
    ("a 2> &", f"{S} W_TEXT[a] REDIR[2>] ERROR[2>] AMP[&]"),
    ("a 2> # c", f"{S} W_TEXT[a] REDIR[2>] COMMENT[# c] ERROR[2>]"),
    ("a 2>\nb", f"{S} W_TEXT[a] REDIR[2>] ERROR[2>] NEWLINE[\\n] {S} W_TEXT[b]"),
    ("a 2> f", f"{S} W_TEXT[a] REDIR[2>] W_TEXT[f]"),
    ("a 2> f &>", f"{S} W_TEXT[a] REDIR[2>] W_TEXT[f] REDIR[&>] ERROR[&>]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), UNTARGETED)
def test_a_redirection_without_target_is_an_error(text: str, expected: str) -> None:
    assert show(text) == expected


@pytest.mark.parametrize(
    "text", ["make >>", "make <", "make 2>>", "make <<<", "make &>>"]
)
def test_other_redirections_need_a_target(text: str) -> None:
    result = scanned(text)
    (diagnostic,) = result.diagnostics
    assert diagnostic.message.endswith("needs a target")


def test_a_redirection_right_after_one_without_target_is_an_error() -> None:
    assert show("a > > f") == f"{S} W_TEXT[a] REDIR[>] ERROR[>] REDIR[>] W_TEXT[f]"
    assert show("a <2>&1") == f"{S} W_TEXT[a] REDIR[<] ERROR[<] REDIR[2>&1]"


def test_a_prefix_has_a_redirection_that_may_get_its_target() -> None:
    assert show("make 2>", stop=7) == f"{S} W_TEXT[make] REDIR[2>]"
    assert show("make 2> ", stop=8) == f"{S} W_TEXT[make] REDIR[2>]"


# --- lines and continuation (language reference, Lines) ---------------------------------------------------

CONTINUATION = [
    ("ls |\ngrep", f"{S} W_TEXT[ls] PIPE[|] CONT[\\n] W_TEXT[grep]"),
    ("ls |&\ngrep", f"{S} W_TEXT[ls] PIPE_AMP[|&] CONT[\\n] W_TEXT[grep]"),
    ("a &&\nb", f"{S} W_TEXT[a] AND_AND[&&] CONT[\\n] W_TEXT[b]"),
    ("a ||\nb", f"{S} W_TEXT[a] OR_OR[||] CONT[\\n] W_TEXT[b]"),
    ("a |>\nf", f"{S} W_TEXT[a] VPIPE[|>] CONT[\\n] PY[f]"),
    ("a <|\nf", f"{S} W_TEXT[a] LPIPE[<|] CONT[\\n] PY[f]"),
    ("a |$\nb", f"{S} W_TEXT[a] UPIPE[|$] CONT[\\n] W_TEXT[b]"),
    ("a \\\nb", f"{S} W_TEXT[a] CONT[\\\\n] W_TEXT[b]"),
    ("ls | # c\ngrep", f"{S} W_TEXT[ls] PIPE[|] COMMENT[# c] CONT[\\n] W_TEXT[grep]"),
    ("ls |\n  grep", f"{S} W_TEXT[ls] PIPE[|] CONT[\\n] W_TEXT[grep]"),
    ("a &\nb", f"{S} W_TEXT[a] AMP[&] NEWLINE[\\n] {S} W_TEXT[b]"),
    ("a\nb", f"{S} W_TEXT[a] NEWLINE[\\n] {S} W_TEXT[b]"),
    ("a 2>\nb", f"{S} W_TEXT[a] REDIR[2>] ERROR[2>] NEWLINE[\\n] {S} W_TEXT[b]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), CONTINUATION)
def test_continuation(text: str, expected: str) -> None:
    assert show(text) == expected


# A newline inside a subshell or `$(` ends a statement, unless something continues.
NEWLINES_IN_BODIES = [
    ("(a\nb)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] NEWLINE[\\n] {S} W_TEXT[b] CLOSE[)]"),
    ("(a;\nb)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] SEMI[;] NEWLINE[\\n] {S} W_TEXT[b] CLOSE[)]"),
    ("(\na)", f"{S} SUBSHELL_OPEN[(] NEWLINE[\\n] {S} W_TEXT[a] CLOSE[)]"),
    ("(a |\nb)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] PIPE[|] CONT[\\n] W_TEXT[b] CLOSE[)]"),
    ("(a\n\nb)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] NEWLINE[\\n] NEWLINE[\\n] {S} W_TEXT[b] CLOSE[)]"),
    ("(a\n)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] NEWLINE[\\n] CLOSE[)]"),
    ("echo $(a\nb)",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[a] NEWLINE[\\n] {S} W_TEXT[b] CLOSE[)]"),
    ("(a; b)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] SEMI[;] {S} W_TEXT[b] CLOSE[)]"),
    ("(a) x", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[a] CLOSE[)] W_TEXT[x]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), NEWLINES_IN_BODIES)
def test_newlines_in_bodies(text: str, expected: str) -> None:
    assert show(text) == expected


# --- `:` in the header of a compound statement --------------------------------------

HEADER_COLONS = [
    ("if $ scp host: x",
     "STMT_P PY[if] OPEN_U[$] W_TEXT[scp] W_TEXT[host] HEADER_COLON[:] STMT_P PY[x]"),
    ("if $ grep -q error: log",
     "STMT_P PY[if] OPEN_U[$] W_TEXT[grep] W_TEXT[-q] W_TEXT[error] HEADER_COLON[:] "
     "STMT_P PY[log]"),
    ("if $ scp host:x y: z",
     "STMT_P PY[if] OPEN_U[$] W_TEXT[scp] W_TEXT[host:x] W_TEXT[y] HEADER_COLON[:] "
     "STMT_P PY[z]"),
    ("if $ true:\n  x",
     "STMT_P PY[if] OPEN_U[$] W_TEXT[true] HEADER_COLON[:] NEWLINE[\\n] INDENT[  ] "
     "STMT_P PY[x]"),
    ("if $ true:", "STMT_P PY[if] OPEN_U[$] W_TEXT[true] HEADER_COLON[:]"),
    ("if $ git diff --quiet: print('clean')",
     "STMT_P PY[if] OPEN_U[$] W_TEXT[git] W_TEXT[diff] W_TEXT[--quiet] HEADER_COLON[:] "
     "STMT_P PY[print] PY_OPEN[(] PY_STR['clean'] PY_CLOSE[)]"),
    ("for f in $ ls: x",
     "STMT_P PY[for] PY[f] PY[in] OPEN_U[$] W_TEXT[ls] HEADER_COLON[:] STMT_P PY[x]"),
    ("if $ a && b: x",
     "STMT_P PY[if] OPEN_U[$] W_TEXT[a] AND_AND[&&] W_TEXT[b] HEADER_COLON[:] STMT_P PY[x]"),
    ("while not $ ping -c1 host > /dev/null: sleep()",
     "STMT_P PY[while] PY[not] OPEN_U[$] W_TEXT[ping] W_TEXT[-c1] W_TEXT[host] REDIR[>] "
     "W_TEXT[/dev/null] HEADER_COLON[:] STMT_P PY[sleep] PY_OPEN[(] PY_CLOSE[)]"),
    # a statement's `$ ` is not in a header; subshells hide the colon
    ("$ scp host: x", f"{S} OPEN_U[$] W_TEXT[scp] W_TEXT[host:] W_TEXT[x]"),
    ("if $ (a: b): x",
     "STMT_P PY[if] OPEN_U[$] SUBSHELL_OPEN[(] STMT_U W_TEXT[a:] W_TEXT[b] CLOSE[)] "
     "HEADER_COLON[:] STMT_P PY[x]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), HEADER_COLONS)
def test_header_colon_in_u(text: str, expected: str) -> None:
    assert show(text) == expected


def test_a_colon_at_the_end_of_a_prefix_is_still_a_word() -> None:
    """Row 38: `if $ scp host:` may become `host:path`."""
    assert show("if $ scp host:", stop=14) == (
        "STMT_P PY[if] OPEN_U[$] W_TEXT[scp] W_TEXT[host:]"
    )


# --- `NAME=value` alone -------------------------------------------------------------

A1 = f"{S} ENV_ASSIGN[FOO=] W_TEXT[1]"
# an assignment (decision 209): no error
ENV_ALONE = [
    ("x=5", f"{S} ENV_ASSIGN[x=] W_TEXT[5]"),
    ("A=1 B=2", f"{S} ENV_ASSIGN[A=] W_TEXT[1] ENV_ASSIGN[B=] W_TEXT[2]"),
    ("FOO=1; ls", f"{A1} SEMI[;] {S} W_TEXT[ls]"),
    ("FOO=1\nls", f"{A1} NEWLINE[\\n] {S} W_TEXT[ls]"),
    ("FOO=1 && a", f"{A1} AND_AND[&&] W_TEXT[a]"),
    ("a || FOO=1", f"{S} W_TEXT[a] OR_OR[||] ENV_ASSIGN[FOO=] W_TEXT[1]"),
    ("(FOO=1)", f"{S} SUBSHELL_OPEN[(] {S} ENV_ASSIGN[FOO=] W_TEXT[1] CLOSE[)]"),
    ("a | b && FOO=1",
     f"{S} W_TEXT[a] PIPE[|] W_TEXT[b] AND_AND[&&] ENV_ASSIGN[FOO=] W_TEXT[1]"),
    ("x='=3'", f"{S} ENV_ASSIGN[x=] W_SQ['=3']"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ENV_ALONE)
def test_env_assignment_alone(text: str, expected: str) -> None:
    assert show(text) == expected


NO_EFFECT = "`NAME=value` alone has no effect here"
# (text, message, the text under the error)
ENV_ERRORS = [
    ("FOO=1 | grep", NO_EFFECT, "FOO=1"),
    ("FOO=1 |& grep", NO_EFFECT, "FOO=1"),
    ("a | FOO=1", NO_EFFECT, "FOO=1"),
    ("a |& FOO=1", NO_EFFECT, "FOO=1"),
    ("FOO=1 |$ a", NO_EFFECT, "FOO=1"),
    ("a |$ FOO=1", NO_EFFECT, "FOO=1"),
    ("a && FOO=1 <| x", NO_EFFECT, "FOO=1"),
    ("FOO=1 |> len", NO_EFFECT, "FOO=1"),
    ("! FOO=1", NO_EFFECT, "FOO=1"),
    ("FOO=1 &", NO_EFFECT, "FOO=1"),
    ("FOO=1 & ls", NO_EFFECT, "FOO=1"),
    ("( FOO=1 & )", NO_EFFECT, "FOO=1"),
    ("FOO=1 > f", NO_EFFECT, "FOO=1 > f"),
    ("FOO=1 2>&1 # c", NO_EFFECT, "FOO=1 2>&1"),
    (">f FOO=1", NO_EFFECT, "FOO=1"),
    ("!(FOO=1)", NO_EFFECT, "FOO=1"),
    ("FOO=1 (a)", NO_EFFECT, "FOO=1"),
    ("FOO=1 { a; }", NO_EFFECT, "FOO=1"),
    ("x==3", "`x==3` is no comparison here", "x==3"),
    ("a && x== && b", "`x==` is no comparison here", "x=="),
    ("x=1 y==$(a b) # c", "`y==$(a b)` is no comparison here", "y==$(a b)"),
    ("(x==3)", "`x==3` is no comparison here", "x==3"),
]


@pytest.mark.parametrize(("text", "message", "under"), ENV_ERRORS)
def test_env_assignment_alone_errors(text: str, message: str, under: str) -> None:
    (diagnostic,) = scanned(text).diagnostics
    span = diagnostic.span
    assert (diagnostic.message, text[span.start : span.end]) == (message, under)


def test_the_hint_of_a_comparison_without_blanks() -> None:
    (diagnostic,) = scanned("x==3").diagnostics
    assert diagnostic.hint == "`@ x == 3`"


ENV_WITH_COMMAND = [
    "FOO=1 cmd",
    "FOO= cmd",
    "A=1 B=2 cmd",
    "a | FOO=1 b",
    "FOO=1 cmd; x=2 y",
    "x==3 cmd",
    ">f FOO=1 cmd",
    "! FOO=1 a | b",
]


@pytest.mark.parametrize("text", ENV_WITH_COMMAND)
def test_env_assignment_before_a_command_is_fine(text: str) -> None:
    assert not scanned(text).diagnostics


def test_env_only_in_a_prefix_may_still_get_its_command() -> None:
    assert not scanned("FOO=1", stop=5).diagnostics
    assert not scanned("FOO=1 ", stop=6).diagnostics


# --- `&&`, `||` and `@ ` ------------------------------------------------------------

AFTER_LIST_OPERATORS = [
    ("make && @ notify()",
     f"{S} W_TEXT[make] AND_AND[&&] OPEN_P[@] PY[notify] PY_OPEN[(] PY_CLOSE[)]"),
    ("a || @ x", f"{S} W_TEXT[a] OR_OR[||] OPEN_P[@] PY[x]"),
    ("a && @x", f"{S} W_TEXT[a] AND_AND[&&] W_TEXT[@x]"),
    ("a | @ x", f"{S} W_TEXT[a] PIPE[|] W_TEXT[@] W_TEXT[x]"),
    ("a @ x", f"{S} W_TEXT[a] W_TEXT[@] W_TEXT[x]"),
    ("a && \\\n@ x", f"{S} W_TEXT[a] AND_AND[&&] CONT[\\\\n] OPEN_P[@] PY[x]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), AFTER_LIST_OPERATORS)
def test_python_operand_after_a_list_operator(text: str, expected: str) -> None:
    assert show(text) == expected


# --- frames of operators ------------------------------------------------------------

FRAMES = [
    ("ls |> len", ["MODULE", "U_LIST", "P_REGION"]),
    ("ls |$ cat", ["MODULE", "U_LIST", "U_LIST"]),
    ("ls |$ cat |> f", ["MODULE", "U_LIST", "P_REGION"]),
    ("ls |$ cat |$ wc", ["MODULE", "U_LIST", "U_LIST"]),
    ("ls |$ cat && x", ["MODULE", "U_LIST"]),
    ("make && @ x", ["MODULE", "U_LIST", "P_REGION"]),
    ("ls | grep", ["MODULE", "U_LIST"]),
    ("(a | b", ["MODULE", "U_LIST", "BODY", "U_LIST"]),
    ("if $ a", ["MODULE", "P_REGION", "U_LIST"]),
    ("if $ a:", ["MODULE"]),
    ("if $ a: b", ["MODULE", "P_REGION"]),
]


@pytest.mark.parametrize(("text", "expected"), FRAMES)
def test_frames(text: str, expected: list[str]) -> None:
    assert frames(text) == expected


def test_pipeline_only_frame_flags() -> None:
    right = scanned("ls |$ cat").stack[-1]
    assert (right.pipeline_only, right.list_ctx, right.opener) == (
        True,
        False,
        Tok.UPIPE,
    )
    left = scanned("ls |$ cat").stack[1]
    assert (left.pipeline_only, left.list_ctx) == (False, True)


def test_list_frames_allow_list_operators() -> None:
    for text in ("a", "$ a", "(a", "echo $(a"):
        assert scanned(text).stack[-1].list_ctx is True

"""Every transition between U and P (T2.6)."""

import pytest

from tests.syntax.helpers import frames, modes, scanned, show
from xoxo.syntax.tokens import Mode, Tok

S = "STMT_U"
P = "STMT_P"

# --- xoxo forms in Python text ------------------------------------------------------

P_FORMS = [
    ("x = $HOME", f"{P} PY[x] PY[=] VAR[$HOME]"),
    ("$EDITOR = 'vim'", f"{P} VAR[$EDITOR] PY[=] PY_STR['vim']"),
    ("$PATH += ['/x']",
     f"{P} VAR[$PATH] PY[+=] PY_OPEN[[] PY_STR['/x'] PY_CLOSE[]]"),
    ("x = $? + 1", f"{P} PY[x] PY[=] STATUS[$?] PY[+] PY[1]"),
    ("if $?: pass",
     f"{P} PY[if] STATUS[$?] HEADER_COLON[:] {P} PY[pass]"),
    ("x = $(ls)", f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] CLOSE[)]"),
    ("x = ![make -j8]",
     f"{P} PY[x] PY[=] RESULT_OPEN[![] {S} W_TEXT[make] W_TEXT[-j8] CLOSE[]]"),
    ("x = ![make -j8 |-oe]",
     f"{P} PY[x] PY[=] RESULT_OPEN[![] {S} W_TEXT[make] W_TEXT[-j8] CAPTURE_FLAGS[|-oe] CLOSE[]]"),
    ("x = ![a; b |-oe]",
     f"{P} PY[x] PY[=] RESULT_OPEN[![] {S} W_TEXT[a] SEMI[;] {S} W_TEXT[b] CAPTURE_FLAGS[|-oe] CLOSE[]]"),
    ("j = !(pytest |-o)",
     f"{P} PY[j] PY[=] JOB_OPEN[!(] W_TEXT[pytest] CAPTURE_FLAGS[|-o] CLOSE[)]"),
    ("x = $(make |-eO)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[make] CAPTURE_FLAGS[|-eO] CLOSE[)]"),
    ("x = $(ls | -eO )",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] CAPTURE_FLAGS[| -eO] CLOSE[)]"),
    ("x = $(ls |-e\n)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] CAPTURE_FLAGS[|-e] NEWLINE[\\n] CLOSE[)]"),
    ("x = $(ls |\n-e)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] PIPE[|] CONT[\\n] W_TEXT[-e] CLOSE[)]"),
    ("x = $(ls |$ cat |-e)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] UPIPE[|$] W_TEXT[cat] CAPTURE_FLAGS[|-e] CLOSE[)]"),
    ("x = $(ls |'-e')",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] PIPE[|] W_SQ['-e'] CLOSE[)]"),
    ("x = $(ls |-1)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] PIPE[|] W_TEXT[-1] CLOSE[)]"),
    ("x = $(ls |-e.x)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] PIPE[|] W_TEXT[-e.x] CLOSE[)]"),
    ("x = $(ls |&-e)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] PIPE_AMP[|&] W_TEXT[-e] CLOSE[)]"),
    ("x = $(ls || -e)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] OR_OR[||] W_TEXT[-e] CLOSE[)]"),
    ("x = ![[ -f x ]]",
     f"{P} PY[x] PY[=] RESULT_OPEN[![] {S} W_TEXT[[] W_TEXT[-f] W_TEXT[x] W_TEXT[]] CLOSE[]]"),
    ("x = ![ls *.[ch]]",
     f"{P} PY[x] PY[=] RESULT_OPEN[![] {S} W_TEXT[ls] W_TEXT[*.[ch]] CLOSE[]]"),
    ("![ls].err", f"{P} RESULT_OPEN[![] {S} W_TEXT[ls] CLOSE[]] PY[.] PY[err]"),
    # the first word of the body ends at its `]`, and not at one of its own
    ("![ls].f()",
     f"{P} RESULT_OPEN[![] {S} W_TEXT[ls] CLOSE[]] PY[.] PY[f] PY_OPEN[(] PY_CLOSE[)]"),
    ("![x[0].f()]",
     f"{P} RESULT_OPEN[![] {P} PY[x] PY_OPEN[[] PY[0] PY_CLOSE[]] PY[.] PY[f]"
     " PY_OPEN[(] PY_CLOSE[)] CLOSE[]]"),
    ("x = $[ls]",
     f"{P} PY[x] PY[=] UNCAPTURED_OPEN[$[] {S} W_TEXT[ls] CLOSE[]]"),
    ("$[ls]", f"{P} UNCAPTURED_OPEN[$[] {S} W_TEXT[ls] CLOSE[]]"),
    ("x = $[a; b]",
     f"{P} PY[x] PY[=] UNCAPTURED_OPEN[$[] {S} W_TEXT[a] SEMI[;] {S} W_TEXT[b] CLOSE[]]"),
    ("x = $[[ -f x ]]",
     f"{P} PY[x] PY[=] UNCAPTURED_OPEN[$[] {S} W_TEXT[[] W_TEXT[-f] W_TEXT[x] W_TEXT[]] CLOSE[]]"),
    ("x = $[ls *.[ch]]",
     f"{P} PY[x] PY[=] UNCAPTURED_OPEN[$[] {S} W_TEXT[ls] W_TEXT[*.[ch]] CLOSE[]]"),
    ("x = $[ls |-o]",
     f"{P} PY[x] PY[=] UNCAPTURED_OPEN[$[] {S} W_TEXT[ls] CAPTURE_FLAGS[|-o] CLOSE[]]"),
    ("x = $(-) $(-1)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[-] CLOSE[)] SUBST_OPEN[$(] {S} W_TEXT[-1] CLOSE[)]"),
    ("x = $( -e ls)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[-e] W_TEXT[ls] CLOSE[)]"),
    ("x = $(ls -e)", f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] W_TEXT[-e] CLOSE[)]"),
    ("x = $(ls |-e)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[ls] CAPTURE_FLAGS[|-e] CLOSE[)]"),
    ("echo $(make |-e)", f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[make] CAPTURE_FLAGS[|-e] CLOSE[)]"),
    ('echo "$(ls |-e)"',
     f"{S} W_TEXT[echo] DQ_OPEN[\"] SUBST_OPEN[$(] {S} W_TEXT[ls] CAPTURE_FLAGS[|-e] CLOSE[)] DQ_CLOSE[\"]"),
    ("x = f($(ls), 1)",
     f"{P} PY[x] PY[=] PY[f] PY_OPEN[(] SUBST_OPEN[$(] {S} W_TEXT[ls] CLOSE[)] PY[,] PY[1] PY_CLOSE[)]"),
    ("n = $(git rev-list --count HEAD |> int)",
     f"{P} PY[n] PY[=] SUBST_OPEN[$(] {S} W_TEXT[git] W_TEXT[rev-list] W_TEXT[--count] "
     "W_TEXT[HEAD] VPIPE[|>] PY[int] CLOSE[)]"),
    ("x = a @ b @= c", f"{P} PY[x] PY[=] PY[a] PY[@] PY[b] PY[@=] PY[c]"),
    ("x = $(a) $(b)",
     f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[a] CLOSE[)] SUBST_OPEN[$(] {S} W_TEXT[b] CLOSE[)]"),
    ("x = a ? b", f"{P} PY[x] PY[=] PY[a] PY[?] PY[b]"),
    ("x = a < b | c", f"{P} PY[x] PY[=] PY[a] PY[<] PY[b] PY[|] PY[c]"),
    ("x |= 1", f"{P} PY[x] PY[|=] PY[1]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), P_FORMS)
def test_forms_in_python_text(text: str, expected: str) -> None:
    assert show(text) == expected


BAD_DOLLAR_IN_P = [
    ("x = $", f"{P} PY[x] PY[=] ERROR[$]"),
    ("x = $1", f"{P} PY[x] PY[=] ERROR[$] PY[1]"),
    ("x = ${a}", f"{P} PY[x] PY[=] ERROR[$] PY_OPEN[{{] PY[a] PY_CLOSE[}}]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), BAD_DOLLAR_IN_P)
def test_dollar_followed_by_anything_else_is_an_error(text: str, expected: str) -> None:
    assert show(text) == expected


def test_a_prefix_may_still_become_a_variable() -> None:
    assert show("x = $", stop=5) == f"{P} PY[x] PY[=] VAR[$]"
    assert show("x = $HO", stop=7) == f"{P} PY[x] PY[=] VAR[$HO]"


# The open form `$ L`: where an expression starts, and nowhere else.
OPEN_FORMS_ALLOWED = [
    "$ make",  # a statement
    "if $ test -d x: y",
    "elif $ a: b",
    "while $ a: b",
    "with $ a: b",
    "return $ make",
    "if not $ a: b",
    "while not $ ping -c1 host: x",
    "if a and $ b: c",
    "if a or $ b: c",
    "if a == $ b: c",
    "if a != $ b: c",
    "if a < $ b: c",
    "if a >= $ b: c",
    "if a is $ b: c",
    "for x in $ ls: y",
    "async for x in $ ls: y",
    "return not $ a",
]


@pytest.mark.parametrize("text", OPEN_FORMS_ALLOWED)
def test_open_form_allowed(text: str) -> None:
    assert not scanned(text).diagnostics
    assert Tok.OPEN_U in {t.kind for t in scanned(text).tokens}


OPEN_FORMS_REJECTED = [
    "x = $ make",
    "x += $ make",
    "  x: int = $ make",
    "x = print($ ls)",
    "x = [$ ls]",
    "x = ($ ls)",
    "x = f(1, $ ls)",
    "a |> $ ls",
    "@ x = $ y",
    "f = lambda: $ x",
    "if x in $ ls: y",
    "while x in $ ls: y",
    "x = 1 if $ a else 2",
    'x = f"{$ ls}"',
    "return x, $ ls",
    "assert $ x",
]


@pytest.mark.parametrize("text", OPEN_FORMS_REJECTED)
def test_open_form_rejected(text: str) -> None:
    result = scanned(text, default=Mode.P if text.startswith("  ") else Mode.U)
    errors = [d for d in result.diagnostics if "`$ ` is not allowed here" in d.message]
    assert errors
    assert errors[0].hint == "use `![…]` for a Result or `$(…)` for the output"


def test_open_form_inside_at_paren_is_an_error() -> None:
    assert show("echo @($ ls)") == (
        f"{S} W_TEXT[echo] PSUBST_OPEN[@(] ERROR[$] PY[ls] CLOSE[)]"
    )


def test_open_form_after_a_value_pipe_is_an_error() -> None:
    assert show("$ a |> $ b") == f"{S} OPEN_U[$] W_TEXT[a] VPIPE[|>] ERROR[$] PY[b]"


def test_open_form_tokens() -> None:
    assert show("return $ make") == f"{P} PY[return] OPEN_U[$] W_TEXT[make]"
    assert frames("return $ make") == ["MODULE", "P_REGION", "U_LIST"]


# --- list operators and `&` in Python text -----------------------------------------

DECLARED = [
    ("export A B=1", f"{S} EXPORT[export] W_TEXT[A] ENV_ASSIGN[B=] W_TEXT[1]"),
    ("local -x X", f"{S} EXPORT[local -x] W_TEXT[X]"),
    ("export X = [1]", f"{P} EXPORT[export] PY[X] PY[=] PY_OPEN[[] PY[1] PY_CLOSE[]]"),
    ("local -x X = v", f"{P} EXPORT[local -x] PY[X] PY[=] PY[v]"),
    ("export X; ls", f"{S} EXPORT[export] W_TEXT[X] SEMI[;] {S} W_TEXT[ls]"),
    ("export X=1; ls", f"{S} EXPORT[export] ENV_ASSIGN[X=] W_TEXT[1] SEMI[;] {S} W_TEXT[ls]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), DECLARED)
def test_export_and_local_x(text: str, expected: str) -> None:
    assert show(text) == expected


LIST_OPERATORS = [
    # a stage of a U list ends at `&&` and `||`
    ("ls |> f && x", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] AND_AND[&&] W_TEXT[x]"),
    ("ls |> f || x", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] OR_OR[||] W_TEXT[x]"),
    ("make && @ x && y", f"{S} W_TEXT[make] AND_AND[&&] OPEN_P[@] PY[x] AND_AND[&&] W_TEXT[y]"),
    ("make && @ x || @ y",
     f"{S} W_TEXT[make] AND_AND[&&] OPEN_P[@] PY[x] OR_OR[||] OPEN_P[@] PY[y]"),
    ("echo $(a |> f && b)",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[a] VPIPE[|>] PY[f] AND_AND[&&] W_TEXT[b] "
     "CLOSE[)]"),
    ("if $ a |> f && b: c",
     f"{P} PY[if] OPEN_U[$] W_TEXT[a] VPIPE[|>] PY[f] AND_AND[&&] W_TEXT[b] "
     f"HEADER_COLON[:] {P} PY[c]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), LIST_OPERATORS)
def test_list_operators_end_a_python_stage(text: str, expected: str) -> None:
    assert show(text) == expected


NOT_A_LIST = [
    ("if found && size > limit: x", "&&", "and"),
    ("x = 5 && y", "&&", "and"),
    ("@ a || b", "||", "or"),
    ("x = (a && b)", "&&", "and"),
    ("x = [a || b]", "||", "or"),
    ("echo @(a && b)", "&&", "and"),
    ("@ a |> f && b", "&&", "and"),
    ("@ x |> f |$ g && h", "&&", "and"),
]


@pytest.mark.parametrize(("text", "operator", "word"), NOT_A_LIST)
def test_list_operators_outside_a_list_are_errors(
    text: str, operator: str, word: str
) -> None:
    result = scanned(text)
    (diagnostic,) = [d for d in result.diagnostics if operator in d.message]
    assert diagnostic.message == f"`{operator}` is only valid in a Unix list"
    assert diagnostic.hint == f"in Python text, use `{word}`"
    assert text[diagnostic.span.start : diagnostic.span.end] == operator


AMPERSAND = [
    ("@ a & b", f"{P} OPEN_P[@] PY[a] PY[&] PY[b]"),
    ("@ a &", f"{P} OPEN_P[@] PY[a] AMP[&]"),
    ("@ a & # c", f"{P} OPEN_P[@] PY[a] AMP[&] COMMENT[# c]"),
    ("@ a &; b", f"{P} OPEN_P[@] PY[a] AMP[&] SEMI[;] {P} PY[b]"),
    ("@ a &\nb", f"{P} OPEN_P[@] PY[a] AMP[&] NEWLINE[\\n] {S} W_TEXT[b]"),
    ("x = a &= b", f"{P} PY[x] PY[=] PY[a] PY[&=] PY[b]"),
    ("x = (a &)", f"{P} PY[x] PY[=] PY_OPEN[(] PY[a] PY[&] PY_CLOSE[)]"),
    ("x = [a & b]", f"{P} PY[x] PY[=] PY_OPEN[[] PY[a] PY[&] PY[b] PY_CLOSE[]]"),
    ("ls |> f &", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] AMP[&]"),
    ("ls |> f & g", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] PY[&] PY[g]"),
    ("ls |> f & ; g", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] AMP[&] SEMI[;] {S} W_TEXT[g]"),
    ("echo @(a & b)", f"{S} W_TEXT[echo] PSUBST_OPEN[@(] PY[a] PY[&] PY[b] CLOSE[)]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), AMPERSAND)
def test_ampersand_in_python_text(text: str, expected: str) -> None:
    assert show(text) == expected


def test_ampersand_at_the_end_of_a_prefix_wants_an_operand() -> None:
    """Rows 61 and 62: `&` ends a Unix statement; after Python text it may be `&`."""
    assert show("@ a &", stop=5) == f"{P} OPEN_P[@] PY[a] PY[&]"
    assert show("make &", stop=6) == f"{S} W_TEXT[make] AMP[&]"


# --- value pipes ------------------------------------------------------------------

VALUE_PIPES = [
    ("@ rows |> json.dumps |$ jq .",
     f"{P} OPEN_P[@] PY[rows] VPIPE[|>] PY[json] PY[.] PY[dumps] UPIPE[|$] W_TEXT[jq] "
     "W_TEXT[.]"),
    ("@ f <| x", f"{P} OPEN_P[@] PY[f] LPIPE[<|] PY[x]"),
    ("x = (y |$ cat)",
     f"{P} PY[x] PY[=] PY_OPEN[(] PY[y] UPIPE[|$] W_TEXT[cat] PY_CLOSE[)]"),
    ("x = y |$PAGER", f"{P} PY[x] PY[=] PY[y] PY[|] VAR[$PAGER]"),
    ("@ x |$ a | b", f"{P} OPEN_P[@] PY[x] UPIPE[|$] W_TEXT[a] PIPE[|] W_TEXT[b]"),
    ("@ x |>\n f", f"{P} OPEN_P[@] PY[x] VPIPE[|>] CONT[\\n] PY[f]"),
    ("@ x |$\n cat", f"{P} OPEN_P[@] PY[x] UPIPE[|$] CONT[\\n] W_TEXT[cat]"),
    ("x = f => 1", f"{P} PY[x] PY[=] PY[f] ARROW[=>] PY[1]"),
    ("ls |> (x => x)",
     f"{S} W_TEXT[ls] VPIPE[|>] PY_OPEN[(] PY[x] ARROW[=>] PY[x] PY_CLOSE[)]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), VALUE_PIPES)
def test_value_pipes(text: str, expected: str) -> None:
    assert show(text) == expected


ARROWS = [
    ("f(x=>1)",
     f"{P} PY[f] PY_OPEN[(] PY[x] ARROW[=>] PY[1] PY_CLOSE[)]"),
    ("x = a == b >= c",
     f"{P} PY[x] PY[=] PY[a] PY[==] PY[b] PY[>=] PY[c]"),
    ("x = x => @.env",
     f"{P} PY[x] PY[=] PY[x] ARROW[=>] SESSION[@] PY[.] PY[env]"),
    ('x = f"{3:=>10}"', f'{P} PY[x] PY[=] PY_STR[f"{{3:=>10}}"]'),
    ('x = f"{$HOME:=>40}"',
     f'{P} PY[x] PY[=] PY_STR[f"{{] VAR[$HOME] PY_STR[:=>40}}"]'),
    ('x = f"{y => y}"',
     f'{P} PY[x] PY[=] PY_STR[f"{{] PY[y] ARROW[=>] PY[y] PY_STR[}}"]'),
    ('x = f"{y |> z:|>9}"',
     f'{P} PY[x] PY[=] PY_STR[f"{{] PY[y] VPIPE[|>] PY[z] PY_STR[:|>9}}"]'),
    ("x = y =>\nz", f"{P} PY[x] PY[=] PY[y] ARROW[=>] NEWLINE[\\n] {S} W_TEXT[z]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ARROWS)
def test_arrows(text: str, expected: str) -> None:
    assert show(text) == expected


def test_an_arrow_is_no_assignment() -> None:
    assert not scanned("if f => not $ x", stop=5).diagnostics
    assert show("x => 1", Mode.P) == f"{P} PY[x] ARROW[=>] PY[1]"


@pytest.mark.parametrize(
    "text",
    [
        "@ x => $ ls",
        "if xs |> x => $ ls: pass",
        "if xs |> x => not $ ls: pass",
        "while x => a and $ ls: pass",
    ],
)
def test_no_open_form_in_the_body_of_an_arrow(text: str) -> None:
    (diagnostic, *_) = scanned(text).diagnostics
    assert diagnostic.message == "`$ ` is not allowed here"


@pytest.mark.parametrize(
    "text",
    [
        "if xs |> x => x |> bool and $ ls: pass",
        "if any(x => x) and not $ ls: pass",
        "x => 1; y = 2\nif $ ls: pass",
    ],
)
def test_an_open_form_after_the_body_of_an_arrow(text: str) -> None:
    assert not scanned(text).diagnostics


# `x >= y` and `x == y` contain `=` and `>`, but no arrow.
@pytest.mark.parametrize(
    "text", ["x = a >= b", "x = a == b", "x = a <= b", "x = a != b"]
)
def test_comparisons_are_not_arrows(text: str) -> None:
    assert not scanned(text).diagnostics


# --- stages end where the frames say ---------------------------------------------------

STAGE_ENDS = [
    ("ls |> f; g", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] SEMI[;] {S} W_TEXT[g]"),
    ("ls |> f\ng", f"{S} W_TEXT[ls] VPIPE[|>] PY[f] NEWLINE[\\n] {S} W_TEXT[g]"),
    ("echo $(ls |> len) x",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[ls] VPIPE[|>] PY[len] CLOSE[)] W_TEXT[x]"),
    ("echo $(ls |> len\nls)",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[ls] VPIPE[|>] PY[len] NEWLINE[\\n] {S} W_TEXT[ls] "
     "CLOSE[)]"),
    ("(ls |> len)", f"{S} SUBSHELL_OPEN[(] {S} W_TEXT[ls] VPIPE[|>] PY[len] CLOSE[)]"),
    ("echo $(a |$ b |> f)",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[a] UPIPE[|$] W_TEXT[b] VPIPE[|>] PY[f] "
     "CLOSE[)]"),
    ("echo $(a |> f |$ b)",
     f"{S} W_TEXT[echo] SUBST_OPEN[$(] {S} W_TEXT[a] VPIPE[|>] PY[f] UPIPE[|$] W_TEXT[b] "
     "CLOSE[)]"),
    ("if $ ls |> len: x",
     f"{P} PY[if] OPEN_U[$] W_TEXT[ls] VPIPE[|>] PY[len] HEADER_COLON[:] {P} PY[x]"),
    ("if $ ls |> f |$ g: x",
     f"{P} PY[if] OPEN_U[$] W_TEXT[ls] VPIPE[|>] PY[f] UPIPE[|$] W_TEXT[g] "
     f"HEADER_COLON[:] {P} PY[x]"),
    ("if $ ls |> (lambda x: x): y",
     f"{P} PY[if] OPEN_U[$] W_TEXT[ls] VPIPE[|>] PY_OPEN[(] PY[lambda] PY[x] PY[:] PY[x] "
     f"PY_CLOSE[)] HEADER_COLON[:] {P} PY[y]"),
    ("ls |> lambda x: x", f"{S} W_TEXT[ls] VPIPE[|>] PY[lambda] PY[x] PY[:] PY[x]"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), STAGE_ENDS)
def test_where_stages_end(text: str, expected: str) -> None:
    assert show(text) == expected


def test_a_stray_paren_after_a_stage_is_an_error() -> None:
    assert show("ls |> f)") == f"{S} W_TEXT[ls] VPIPE[|>] PY[f] ERROR[)]"


# --- f-string fields ----------------------------------------------------------------

FSTRINGS = [
    ('x = f"{$HOME}"', f'{P} PY[x] PY[=] PY_STR[f"{{] VAR[$HOME] PY_STR[}}"]'),
    ('x = f"a{$A}b{$B!r}c"',
     f'{P} PY[x] PY[=] PY_STR[f"a{{] VAR[$A] PY_STR[}}b{{] VAR[$B] PY_STR[!r}}c"]'),
    ('x = f"{a} {$B:>5}"',
     f'{P} PY[x] PY[=] PY_STR[f"{{] PY[a] PY_STR[}} {{] VAR[$B] PY_STR[:>5}}"]'),
    ('x = f"{$(ls)}"',
     f'{P} PY[x] PY[=] PY_STR[f"{{] ERROR[$(] {S} W_TEXT[ls] CLOSE[)] PY_STR[}}"]'),
    ('x = f"{$ ls}"', f'{P} PY[x] PY[=] PY_STR[f"{{] ERROR[$] PY[ls] PY_STR[}}"]'),
    ('x = f"{$?}"', f'{P} PY[x] PY[=] PY_STR[f"{{] STATUS[$?] PY_STR[}}"]'),
    ('x = f"{x["$"]}"', f'{P} PY[x] PY[=] PY_STR[f"{{] PY[x] PY_OPEN[[] PY_STR["$"] PY_CLOSE[]] PY_STR[}}"]'),
    ('x = f"{{$HOME}}"', f'{P} PY[x] PY[=] PY_STR[f"{{{{$HOME}}}}"]'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), FSTRINGS)
def test_fstring_fields(text: str, expected: str) -> None:
    assert show(text) == expected


def test_fstring_field_errors_say_not_implemented() -> None:
    (diagnostic,) = scanned('x = f"{$(ls)}"').diagnostics
    assert diagnostic.message == "`$(…)` in an f-string: not implemented yet"
    (diagnostic,) = scanned('x = f"{$[ls]}"').diagnostics
    assert diagnostic.message == "`$[…]` in an f-string: not implemented yet"


@pytest.mark.parametrize(
    ("text", "hint"),
    [
        ("x = ![ls []a]]", "write the command in a group: `![{ ls []a] }]`"),
        ("x = $[ls []a]]", "write the command in a group: `$[{ ls []a] }]`"),
    ],
)
def test_glob_class_hint_names_the_form(text: str, hint: str) -> None:
    errors = [d for d in scanned(text).diagnostics if "starts with `]`" in d.message]
    assert [d.hint for d in errors] == [hint]


def test_a_string_holds_dollar_bracket_as_text() -> None:
    assert not scanned('echo "$[ls]"').diagnostics


# --- p-strings (T25.3): PATH_OPEN (the prefix), the literal, PATH_CLOSE (zero width) --

PSTRINGS = [
    ('x = p"/tmp"', f'{P} PY[x] PY[=] PATH_OPEN[p] PY_STR["/tmp"] PATH_CLOSE'),
    ("x = pr'a'", f"{P} PY[x] PY[=] PATH_OPEN[pr] PY_STR['a'] PATH_CLOSE"),
    ('x = Rp"a"', f'{P} PY[x] PY[=] PATH_OPEN[Rp] PY_STR["a"] PATH_CLOSE'),
    ('x = pf"{y}/a"', f'{P} PY[x] PY[=] PATH_OPEN[pf] PY_STR["{{y}}/a"] PATH_CLOSE'),
    ('x = pf"{$HOME}/a"',
     f'{P} PY[x] PY[=] PATH_OPEN[pf] PY_STR["{{] VAR[$HOME] PY_STR[}}/a"] PATH_CLOSE'),
    ('y = p"""a\nb""".x', f'{P} PY[y] PY[=] PATH_OPEN[p] PY_STR["""a\\nb"""] PATH_CLOSE PY[.] PY[x]'),
    ('f(p"a", "b")',
     f'{P} PY[f] PY_OPEN[(] PATH_OPEN[p] PY_STR["a"] PATH_CLOSE PY[,] PY_STR["b"] PY_CLOSE[)]'),
    ('x = f"{p\'~\'}"',
     f'{P} PY[x] PY[=] PY_STR[f"{{] PATH_OPEN[p] PY_STR[\'~\'] PATH_CLOSE PY_STR[}}"]'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), PSTRINGS)
def test_p_strings(text: str, expected: str) -> None:
    assert show(text) == expected


@pytest.mark.parametrize("text", ['x = P"a"', 'x = pb"a"', 'x = pp"a"', 'x = xp"a"'])
def test_not_a_path_prefix_is_a_name_then_a_string(text: str) -> None:
    kinds = [t.kind for t in scanned(text, Mode.P).tokens]
    assert Tok.PATH_OPEN not in kinds
    assert kinds.count(Tok.PY_STR) == 1


def test_an_unclosed_p_string_goes_on_to_the_next_line() -> None:
    result = scanned('x = p"""a\nb', Mode.P)
    assert [f.kind.name for f in result.stack] == ["MODULE", "P_REGION", "P_STR"]
    assert Tok.PATH_CLOSE not in [t.kind for t in result.tokens]


JOINED = [
    'x = p"a" "b"', 'x = "a" p"b"', 'x = p"a" p"b"', "x = pf'a' f'b'", 'x = p"a"p"b"',
    'x = ("a" p"b")', 'x = p"""a""" "b"',
]  # fmt: skip


@pytest.mark.parametrize("text", JOINED)
def test_a_p_string_joined_to_another_string_is_an_error(text: str) -> None:
    (diagnostic,) = scanned(text, Mode.P).diagnostics
    assert diagnostic.message == "a p-string cannot be joined to another string"
    assert diagnostic.hint == "write one p-string, or join paths with `/`"


NOT_JOINED = ['x = ("a"\n p"b")', 'x = ["a", p"b"]', 'x = p"a" + "b"', 'x = "a" "b"',
              'x = f"{p\'a\'}"', 'x = f"{p\'a\'}" if c else "b"']  # fmt: skip


@pytest.mark.parametrize("text", NOT_JOINED)
def test_strings_that_are_not_joined_are_fine(text: str) -> None:
    assert not scanned(text, Mode.P).diagnostics


# --- nested forms and the frames they leave open (completion study, §3.2) -----------

NESTED_FRAMES = [
    # row 16 and 17
    ("echo @(os.pa", ["MODULE", "U_LIST", "P_REGION"]),
    ('echo "n=@(len(to', ["MODULE", "U_LIST", "U_DQ", "P_REGION", "P_BRACKET"]),
    # row 34
    ("x = ![git st", ["MODULE", "P_REGION", "BODY", "U_LIST"]),
    ("x = !(git st", ["MODULE", "P_REGION", "U_LIST"]),
    ("x = print($(ls |> .sp",
     ["MODULE", "P_REGION", "P_BRACKET", "BODY", "U_LIST", "P_REGION"]),
    # row 33, 39, 40, 42, 46
    ("@ rows |> json.dumps |$ jq |", ["MODULE", "P_REGION", "U_LIST"]),
    ("for f in files: $ wc -l @(f", ["MODULE", "U_LIST", "P_REGION"]),
    ("make && @ noti", ["MODULE", "U_LIST", "P_REGION"]),
    ("def f(): $ make && git pu", ["MODULE", "U_LIST"]),
    # row 63, bare and in double quotes
    ('echo @(f"{$(ls |> .sp',
     ["MODULE", "U_LIST", "P_REGION", "P_STR", "P_FFIELD", "BODY", "U_LIST",
      "P_REGION"]),
    ('echo "@(f"{$(ls |> .sp',
     ["MODULE", "U_LIST", "U_DQ", "P_REGION", "P_STR", "P_FFIELD", "BODY", "U_LIST",
      "P_REGION"]),
    ('echo @(f"{$(ls)}', ["MODULE", "U_LIST", "P_REGION", "P_STR"]),
    ('echo @(f"{$(ls)}")', ["MODULE", "U_LIST"]),
    # a quote inside `$(` inside a quote
    ('echo "$(echo "$(ls |> f', ["MODULE", "U_LIST", "U_DQ", "BODY", "U_LIST", "U_DQ", "BODY", "U_LIST",
      "P_REGION"]),
    ("x = (a, $(ls |> .sp",
     ["MODULE", "P_REGION", "P_BRACKET", "BODY", "U_LIST", "P_REGION"]),
    ("x = $(a (b", ["MODULE", "P_REGION", "BODY", "U_LIST"]),
    ("x = (a, [b", ["MODULE", "P_REGION", "P_BRACKET", "P_BRACKET"]),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), NESTED_FRAMES)
def test_nested_frames(text: str, expected: list[str]) -> None:
    assert frames(text) == expected


def test_nested_forms_close_in_order() -> None:
    text = 'echo "n=@(len($(ls |> f)))" x'
    assert frames(text) == ["MODULE", "U_LIST"]
    assert not scanned(text).diagnostics


# --- modes -------------------------------------------------------------------------

MODES = [
    # an opener and its closer belong to the text that holds them
    ("echo $(ls)", "UUUUUU"),
    ("x = $(ls)", "PPPPUUP"),
    ("x = $HOME", "PPPP"),
    ("echo @(x)", "UUUPU"),
    ("ls |> len", "UUUP"),
    ("@ x |$ ls", "PPPPU"),
    ("if $ a: b", "PPUUPPP"),
]


@pytest.mark.parametrize(("text", "expected"), MODES)
def test_modes_of_tokens(text: str, expected: str) -> None:
    assert modes(text) == expected


def test_error_tokens_take_the_mode_of_their_text() -> None:
    result = scanned("x = $ ls\necho 'a")
    assert [(t.kind, t.mode) for t in result.tokens if t.kind is Tok.ERROR] == [
        (Tok.ERROR, Mode.P)
    ]
    assert [t.kind for t in scanned("a $ b").tokens if t.kind is Tok.ERROR] == [
        Tok.ERROR
    ]
    assert [t.mode for t in scanned("a $ b").tokens if t.kind is Tok.ERROR] == [Mode.U]


def test_the_text_of_every_flag_opener_is_known() -> None:
    """The completion's capture-flag context names its opener by this table."""
    from xoxo.syntax.tokens import FLAG_OPENER_TEXT, FLAG_OPENERS

    assert set(FLAG_OPENER_TEXT) == FLAG_OPENERS


# --- Python statements in a body (decision 208) ---------------------------

# (opener, closer, the tokens before the body, the closer's token)
BODIES = [
    ("(", ")", f"{S} SUBSHELL_OPEN[(]", "CLOSE[)]"),
    ("{", "}", f"{S} BRACE_OPEN[{{]", "CLOSE[}]"),
    ("echo $(", ")", f"{S} W_TEXT[echo] SUBST_OPEN[$(]", "CLOSE[)]"),
    ("echo ${", "}", f"{S} W_TEXT[echo] CSUBST_OPEN[${{]", "CLOSE[}]"),
    ("diff <(", ")", f"{S} W_TEXT[diff] PROC_OPEN[<(]", "CLOSE[)]"),
    ("![", "]", f"{P} RESULT_OPEN[![]", "CLOSE[]]"),
    ("$[", "]", f"{P} UNCAPTURED_OPEN[$[]", "CLOSE[]]"),
]
STATEMENTS = [
    ("x = 2", f"{P} PY[x] PY[=] PY[2]"),
    ("f(x)", f"{P} PY[f] PY_OPEN[(] PY[x] PY_CLOSE[)]"),
    (
        "for i in r: $ echo @(i)",
        f"{P} PY[for] PY[i] PY[in] PY[r] HEADER_COLON[:] "
        f"{S} OPEN_U[$] W_TEXT[echo] PSUBST_OPEN[@(] PY[i] CLOSE[)]",
    ),
    ("x = 2; echo a", f"{P} PY[x] PY[=] PY[2] SEMI[;] {S} W_TEXT[echo] W_TEXT[a]"),
    ("pass; ls", f"{P} PY[pass] SEMI[;] {S} W_TEXT[ls]"),
    ("x = 2 # c\n", f"{P} PY[x] PY[=] PY[2] COMMENT[# c] NEWLINE[\\n]"),
    (
        "d = {1: (2, [3])}",
        f"{P} PY[d] PY[=] PY_OPEN[{{] PY[1] PY[:] PY_OPEN[(] PY[2] PY[,] PY_OPEN[[] "
        "PY[3] PY_CLOSE[]] PY_CLOSE[)] PY_CLOSE[}]",
    ),
]


@pytest.mark.parametrize(("body", "tokens"), STATEMENTS)
@pytest.mark.parametrize(("opener", "closer", "before", "close"), BODIES)
def test_statements_in_a_body(
    opener: str, closer: str, before: str, close: str, body: str, tokens: str
) -> None:
    text = f"{opener} {body} {closer}"
    assert show(text) == f"{before} {tokens} {close}"
    assert not scanned(text).diagnostics
    assert frames(text)[2:] == []


BODY_TEXTS = [
    # a block: the base is U, a deeper line is Python by default
    (
        "(\n  for f in x:\n      f.go\n  ls\n)",
        f"{S} SUBSHELL_OPEN[(] NEWLINE[\\n] INDENT[  ] {P} PY[for] PY[f] PY[in] PY[x] "
        f"HEADER_COLON[:] NEWLINE[\\n] INDENT[      ] {P} PY[f] PY[.] PY[go] "
        f"NEWLINE[\\n] INDENT[  ] {S} W_TEXT[ls] NEWLINE[\\n] CLOSE[)]",
    ),
    # an opener's line that opens a block: its first statement gives the base
    (
        "( if a:\n      b\n  c )",
        f"{S} SUBSHELL_OPEN[(] {P} PY[if] PY[a] HEADER_COLON[:] NEWLINE[\\n] "
        f"INDENT[      ] {P} PY[b] NEWLINE[\\n] INDENT[  ] {S} W_TEXT[c] CLOSE[)]",
    ),
    # a body in a body: its lines are its own
    (
        "{\n  x = $(\n    y = 1\n  )\n  ls\n}",
        f"{S} BRACE_OPEN[{{] NEWLINE[\\n] INDENT[  ] {P} PY[x] PY[=] SUBST_OPEN[$(] "
        f"NEWLINE[\\n] INDENT[    ] {P} PY[y] PY[=] PY[1] NEWLINE[\\n] "
        f"CLOSE[)] NEWLINE[\\n] INDENT[  ] {S} W_TEXT[ls] NEWLINE[\\n] CLOSE[}}]",
    ),
    # `$ ` keeps a command named like a keyword one
    (
        "($ type ls; type x)",
        f"{S} SUBSHELL_OPEN[(] {S} OPEN_U[$] W_TEXT[type] W_TEXT[ls] SEMI[;] "
        f"{P} PY[type] PY[x] CLOSE[)]",
    ),
    # flags on a line of their own are no statement
    (
        "x = $(a\n|-e)",
        f"{P} PY[x] PY[=] SUBST_OPEN[$(] {S} W_TEXT[a] NEWLINE[\\n] "
        "CAPTURE_FLAGS[|-e] CLOSE[)]",
    ),
    # the closer of the form, not of the statement: a P statement ends at it
    (
        "f($(x = 1), 2)",
        f"{P} PY[f] PY_OPEN[(] SUBST_OPEN[$(] {P} PY[x] PY[=] PY[1] CLOSE[)] PY[,] "
        "PY[2] PY_CLOSE[)]",
    ),
    # a body's statements are U by default in a file whose default is P
    (
        "@@\nx = $( ls )",
        f"FILE_DEFAULT_P[@@] NEWLINE[\\n] {P} PY[x] PY[=] SUBST_OPEN[$(] {S} "
        "W_TEXT[ls] CLOSE[)]",
    ),
]


@pytest.mark.parametrize(("text", "expected"), BODY_TEXTS)
def test_the_lines_of_a_body(text: str, expected: str) -> None:
    assert show(text) == expected
    assert not scanned(text).diagnostics


# (the body, the modes of its statements in order): what each statement starts in
BODY_MODES = [
    # after `;`, Python without `@ ` ends at its `;`
    ("x = 2; locale", "P U"),
    ("pass; ls", "P U"),
    ("f(x); ls", "P U"),
    ("@x.y; ls", "P U"),
    # `@ ` carries over, to the next `$ ` or the end of the line
    ('echo a; @ x = "bc"; y, z = x; print(z)', "U P P P"),
    ("@ x = 1; pass; ls", "P P P"),
    ("@ x = 1; $ echo a; echo b", "P U U"),
    ("$ echo a; x = 1; ls", "U P U"),
    ("@ x = 1; y\nls", "P P U"),
    # `&` is as `;`
    ("a() &; b", "P U"),
    ("@ a &; b", "P P"),
    ("@ x = 1; $ a &; b", "P U U"),
    # after a header's colon the block is P, `;` included
    ('for f in g"*.py": $ wc -l @(f); echo done', "P U U"),
    ('for f in g"*.py": print(f); echo done', "P P P"),
    ("$ echo a; for f in fs: g(f); h(f)", "U P P P"),
    ("if a: b\n", "P P"),
    ("\n  if a:\n      b; c\n  d(); e\n", "P P P P U"),
    # a body in a body starts in U, and gives the line around its mode back
    ("\n  for f in x:\n      $ ( ls; y = 1; z )\n      g; h\n", "P U U P U P P"),
    ("@ a; x = $( ls; y = 1; z ); b", "P P U P U P"),
    ("for f in x: $( g(f); ls )", "P P P U"),
]


@pytest.mark.parametrize(("body", "expected"), BODY_MODES)
@pytest.mark.parametrize(("opener", "closer", "before", "close"), BODIES)
def test_the_modes_of_a_body(
    opener: str, closer: str, before: str, close: str, body: str, expected: str
) -> None:
    result = scanned(f"{opener} {body} {closer}")
    modes = [t.mode.name for t in result.tokens if t.kind in (Tok.STMT_U, Tok.STMT_P)]
    assert " ".join(modes[1:]) == expected
    assert not result.diagnostics


# (text, the word the error covers, the base)
LEFT_OF_BASE = [
    ("( a\n  b\nc )", "c", 2),
    ("{\n    x = 1\n  y = 2\n}", "y", 4),
    ("x = $( if a:\n  b() )", "b", 7),
    ("![\n    a\n  b\n    c\n]", "b", 4),
    ("(\n  (\n    a\n  b\n  )\n)", "b", 4),
]


@pytest.mark.parametrize(("text", "word", "base"), LEFT_OF_BASE)
def test_a_line_left_of_the_base_is_an_error(text: str, word: str, base: int) -> None:
    (diagnostic,) = scanned(text).diagnostics
    assert text[diagnostic.span.start : diagnostic.span.end] == word
    assert diagnostic.message == "this line is left of the first line of the body"
    assert diagnostic.hint == (
        f"the body's lines start at column {base}; a block's go past it"
    )


@pytest.mark.parametrize(
    "text",
    [
        "(\n    a\n)",  # the closer
        "(\n    a\n  # c\n\n    b\n)",  # a comment, a blank line
        "$(\n    a\n|-e)",  # capture flags
        "(\n\ta\n        b\n)",  # tabs to the next multiple of 8
        "( x = 1 +\\\n2\n)",  # a continuation is not a line of the body
        "( x = f(a,\nb)\n)",  # nor what is in brackets
        "( echo a |\ncat\n)",
    ],
)
def test_what_may_stand_left_of_the_base(text: str) -> None:
    assert not scanned(text).diagnostics


def test_the_closer_restores_the_mode_around_the_body() -> None:
    # after `;` a Python statement keeps the mode, whatever the body held
    assert show("x = $(ls; ls); y").endswith(f"SEMI[;] {P} PY[y]")
    assert show("ls $( x = 1 ); y").endswith(f"SEMI[;] {S} W_TEXT[y]")
    assert show("if a: ( ls ); y").endswith(f"SEMI[;] {P} PY[y]")

"""Highlighting classes: tokens to styled spans, a pure function."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.programs import ALL, EXAMPLES, mixed_text
from tests.syntax.test_rule1 import FRAGMENTS
from xoxo.syntax import Mode, SourceFile, scan
from xoxo.syntax.highlight import Styled, spans, window
from xoxo.syntax.tokens import Tok


def render(text: str, default: Mode = Mode.U) -> str:
    """`cls[text]` per span, space separated; the text between spans is left out."""
    result = scan(SourceFile("t", text), default=default)
    return " ".join(f"{s.cls}[{text[s.start : s.end]}]" for s in spans(text, result))


# (text, rendering): one row per class and per command-position rule
ROWS = [
    # command position: the first word, after `|`, `&&`, `||`, `;`, `&`
    ("ls -la | grep py", "u.command[ls] u.word[-la] u.operator[|] u.command[grep] u.word[py]"),
    ("a && b || c; d &", "u.command[a] u.operator[&&] u.command[b] u.operator[||] u.command[c] u.operator[;] u.command[d] u.operator[&]"),
    ("a & b", "u.command[a] u.operator[&] u.command[b]"),
    ("diff <(sort a) b", "u.command[diff] form[<(] u.command[sort] u.word[a] form[)] u.word[b]"),
    ("a |& b", "u.command[a] u.operator[|&] u.command[b]"),
    # `NAME=value` prefixes are skipped
    ("FOO=1 make -j4", "u.assign[FOO=] u.word[1] u.command[make] u.word[-j4]"),
    ("FOO=$(x) cmd", "u.assign[FOO=] form[$(] u.command[x] form[)] u.command[cmd]"),
    ("A=1 B= \\\ncmd", "u.assign[A=] u.word[1] u.assign[B=] u.command[cmd]"),
    ("> f A=1 c", "u.redirect[>] u.word[f] u.assign[A=] u.word[1] u.command[c]"),
    # with no command, an assignment (decision 209)
    ("x=1", "u.variable[x] u.operator[=] u.word[1]"),
    ("x=$(y)", "u.variable[x] u.operator[=] form[$(] u.command[y] form[)]"),
    ("x=a FOO=1 && b", "u.variable[x] u.operator[=] u.word[a] u.variable[FOO] u.operator[=] u.word[1] u.operator[&&] u.command[b]"),
    ("a && x=; B=1 b", "u.command[a] u.operator[&&] u.variable[x] u.operator[=] u.operator[;] u.assign[B=] u.word[1] u.command[b]"),
    ("(x=1; a)", "u.operator[(] u.variable[x] u.operator[=] u.word[1] u.operator[;] u.command[a] u.operator[)]"),
    ("x=1\nls", "u.variable[x] u.operator[=] u.word[1] u.command[ls]"),
    # `export` and `local -x`: a keyword, then variables
    ("export A B=1", "u.keyword[export] u.variable[A] u.variable[B] u.operator[=] u.word[1]"),
    ("export X=$(y)\nls", "u.keyword[export] u.variable[X] u.operator[=] form[$(] u.command[y] form[)] u.command[ls]"),
    ("local -x X; ls x", "u.keyword[local -x] u.variable[X] u.operator[;] u.command[ls] u.word[x]"),
    ("export X = f(1)", "p.keyword[export] p.variable[X] p.operator[=] p.name[f] p.operator[(] p.number[1] p.operator[)]"),
    ("local -x X = v", "p.keyword[local -x] p.variable[X] p.operator[=] p.name[v]"),
    ("$ export A", "sigil[$] u.command[export] u.word[A]"),
    # redirections and their targets are not the command
    ("cat < f.txt | wc -l", "u.command[cat] u.redirect[<] u.word[f.txt] u.operator[|] u.command[wc] u.word[-l]"),
    ("ls > out 2> err", "u.command[ls] u.redirect[>] u.word[out] u.redirect[2>] u.word[err]"),
    ("ls 2>&1 | cat", "u.command[ls] u.redirect[2>&1] u.operator[|] u.command[cat]"),
    ("> f cat", "u.redirect[>] u.word[f] u.command[cat]"),
    # `!`, subshells, groups, substitutions
    ("! grep x f", "u.operator[!] u.command[grep] u.word[x] u.word[f]"),
    ("(cd src; ls)", "u.operator[(] u.command[cd] u.word[src] u.operator[;] u.command[ls] u.operator[)]"),
    ("(a) > f", "u.operator[(] u.command[a] u.operator[)] u.redirect[>] u.word[f]"),
    ("{ cd src; ls } > f",
     "u.operator[{] u.command[cd] u.word[src] u.operator[;] u.command[ls] u.operator[}] u.redirect[>] u.word[f]"),
    ("echo ${ pwd; }/x y", "u.command[echo] form[${] u.command[pwd] u.operator[;] form[}] u.word[/x] u.word[y]"),
    ("{ pwd; {x} }", "u.operator[{] u.command[pwd] u.operator[;] u.command[{x}] u.operator[}]"),
    ("echo $(ls | wc)", "u.command[echo] form[$(] u.command[ls] u.operator[|] u.command[wc] form[)]"),
    ("ls *(.n) x", "u.command[ls] u.word[*] u.escape[(.n)] u.word[x]"),
    ('x = g"*(N)"', 'p.name[x] p.operator[=] p.string[g"] u.word[*] u.escape[(N)] p.string["]'),
    ("ls $(echo a)b", "u.command[ls] form[$(] u.command[echo] u.word[a] form[)] u.word[b]"),
    # words of several parts: one span per part, all `u.command` in the first word
    (
        "echo \"a $HOME @(x)\" 'b' \\$",
        "u.command[echo] u.string[\"] u.string[a ] u.variable[$HOME] u.string[ ] form[@(] p.name[x] form[)] u.string[\"] u.string['b'] u.escape[\\$]",
    ),
    ("a\"b\"$X c", "u.command[a] u.command[\"] u.command[b] u.command[\"] u.command[$X] u.word[c]"),
    ("echo ~/x *.py ${A:-d} ${B} $?", "u.command[echo] u.word[~/x] u.word[*.py] u.variable[${A:-d}] u.variable[${B}] u.variable[$?]"),
    ("echo 'a b", "u.command[echo] u.string['a b]"),
    # Python after `x =`, in `@ `, after a value pipe
    ("x = $(git log -1) |> len", "p.name[x] p.operator[=] form[$(] u.command[git] u.word[log] u.word[-1] form[)] pipe[|>] p.builtin[len]"),
    ("@ print(x)", "sigil[@] p.builtin[print] p.operator[(] p.name[x] p.operator[)]"),
    ("print(1)", "p.builtin[print] p.operator[(] p.number[1] p.operator[)]"),
    ("$ type ls", "sigil[$] u.command[type] u.word[ls]"),
    ("@ x = 3.5e2 + 0x1f - 1", "sigil[@] p.name[x] p.operator[=] p.number[3.5e2] p.operator[+] p.number[0x1f] p.operator[-] p.number[1]"),
    ("x = None or True", "p.name[x] p.operator[=] p.builtin[None] p.keyword[or] p.builtin[True]"),
    ("x = a.print", "p.name[x] p.operator[=] p.name[a] p.operator[.] p.name[print]"),
    ('x = f"a{b}c" + "s"', 'p.name[x] p.operator[=] p.string[f"a{b}c"] p.operator[+] p.string["s"]'),
    ('x = p"/tmp"', 'p.name[x] p.operator[=] p.string[p] p.string["/tmp"]'),
    # g-strings (T26.3): the quotes are strings, the content is an argument word
    ('x = g"$D/*.py"', 'p.name[x] p.operator[=] p.string[g"] u.variable[$D] u.word[/*.py] p.string["]'),
    ("x = gp\"'a'*\"", "p.name[x] p.operator[=] p.string[gp\"] u.string['a'] u.word[*] p.string[\"]"),
    ('x = g"$(ls)*"', 'p.name[x] p.operator[=] p.string[g"] form[$(] u.command[ls] form[)] u.word[*] p.string["]'),
    ('x = g"a\\ b" + 1', 'p.name[x] p.operator[=] p.string[g"] u.word[a] u.escape[\\ ] u.word[b] p.string["] p.operator[+] p.number[1]'),
    ('echo @(g"*") x', 'u.command[echo] form[@(] p.string[g"] u.word[*] p.string["] form[)] u.word[x]'),
    ('x = pf"{x}/y"', 'p.name[x] p.operator[=] p.string[pf] p.string["{x}/y"]'),
    ('x = pf"{$HOME}"', 'p.name[x] p.operator[=] p.string[pf] p.string["{] p.variable[$HOME] p.string[}"]'),
    ("x = $NAME + $?", "p.name[x] p.operator[=] p.variable[$NAME] p.operator[+] p.variable[$?]"),
    # keywords, soft keywords
    ("if x: pass", "p.keyword[if] p.name[x] p.operator[:] p.keyword[pass]"),
    ("match = 3", "p.name[match] p.operator[=] p.number[3]"),
    ("match x:", "p.keyword[match] p.name[x] p.operator[:]"),
    ("case _:", "p.keyword[case] p.name[_] p.operator[:]"),
    ("type X = int", "p.keyword[type] p.name[X] p.operator[=] p.builtin[int]"),
    ("type(x)", "p.name[type] p.operator[(] p.name[x] p.operator[)]"),
    ("match.x = 1", "p.name[match] p.operator[.] p.name[x] p.operator[=] p.number[1]"),
    ("match: int = 1", "p.name[match] p.operator[:] p.builtin[int] p.operator[=] p.number[1]"),
    # after `@ `, as without it (language reference, Statements; M10 review)
    ("@ match x:", "sigil[@] p.keyword[match] p.name[x] p.operator[:]"),
    ("match x:\n    @ case 1: f()", "p.keyword[match] p.name[x] p.operator[:] sigil[@] p.keyword[case] p.number[1] p.operator[:] p.name[f] p.operator[(] p.operator[)]"),
    ("@ type X = int", "sigil[@] p.keyword[type] p.name[X] p.operator[=] p.builtin[int]"),
    ("@ match = 3", "sigil[@] p.name[match] p.operator[=] p.number[3]"),
    # a `$ ` statement inside a block is a U list
    (
        "for f in fs: $ wc -l @(f)",
        "p.keyword[for] p.name[f] p.keyword[in] p.name[fs] p.operator[:] sigil[$] u.command[wc] u.word[-l] form[@(] p.name[f] form[)]",
    ),
    (
        "for i in x:\n    $ echo @(i)\n    y = 1",
        "p.keyword[for] p.name[i] p.keyword[in] p.name[x] p.operator[:] sigil[$] u.command[echo] form[@(] p.name[i] form[)] p.name[y] p.operator[=] p.number[1]",
    ),
    ("@ if a: $ ls", "sigil[@] p.keyword[if] p.name[a] p.operator[:] sigil[$] u.command[ls]"),
    ("@deco", "sigil[@] p.name[deco]"),
    ("@@", "sigil[@@]"),
    # comments
    ("ls # c", "u.command[ls] comment[# c]"),
    ("x = 1 # c", "p.name[x] p.operator[=] p.number[1] comment[# c]"),
    # capture forms and value pipes
    ("![make |-e] |> .err", "form[![] u.command[make] form[|-e] form[]] pipe[|>] p.operator[.] p.name[err]"),
    ("$[ls]", "form[$[] u.command[ls] form[]]"),
    ("x = $[ls -l]", "p.name[x] p.operator[=] form[$[] u.command[ls] u.word[-l] form[]]"),
    ("j = !(make -j8)", "p.name[j] p.operator[=] form[!(] u.command[make] u.word[-j8] form[)]"),
    ('@ "x" |$ cat', 'sigil[@] p.string["x"] pipe[|$] u.command[cat]'),
    ("x |$ (cat; echo z)", "u.command[x] pipe[|$] u.operator[(] u.command[cat] u.operator[;] u.command[echo] u.word[z] u.operator[)]"),
    ("jq . <| data", "u.command[jq] u.word[.] pipe[<|] p.name[data]"),
    # errors: the scanner's diagnostics, over what they overlap
    ("echo e> f", "u.command[echo] error[e>] u.word[f]"),
    ("ls {a,b}", "u.command[ls] u.word[{a,b}]"),
    ("x==1", "error[x==1]"),
    (")", "error[)]"),
    # after a header colon or a `;` (M9): errors on the keyword
    ("if a: else: b()", "p.keyword[if] p.name[a] p.operator[:] error[else] p.operator[:] p.name[b] p.operator[(] p.operator[)]"),
    ("x(); if a: y()", "p.name[x] p.operator[(] p.operator[)] u.operator[;] p.keyword[if] p.name[a] p.operator[:] p.name[y] p.operator[(] p.operator[)]"),  # T43: a compound after `;`
    ("if a: case(x)", "p.keyword[if] p.name[a] p.operator[:] p.name[case] p.operator[(] p.name[x] p.operator[)]"),
    ("if a: match = {}", "p.keyword[if] p.name[a] p.operator[:] p.name[match] p.operator[=] p.operator[{] p.operator[}]"),
    # headers on one line (M9): every keyword of a header is a keyword, a soft keyword
    # after a colon is one only where Python's grammar has it
    (
        "with open(p) as fh: for line in fh: print(line)",
        "p.keyword[with] p.builtin[open] p.operator[(] p.name[p] p.operator[)] p.keyword[as] p.name[fh] p.operator[:] p.keyword[for] p.name[line] p.keyword[in] p.name[fh] p.operator[:] p.builtin[print] p.operator[(] p.name[line] p.operator[)]",
    ),
    ("for x in xs: match x:", "p.keyword[for] p.name[x] p.keyword[in] p.name[xs] p.operator[:] p.keyword[match] p.name[x] p.operator[:]"),
    ("if a: match = 3", "p.keyword[if] p.name[a] p.operator[:] p.name[match] p.operator[=] p.number[3]"),
    ("if a: $ ls -la", "p.keyword[if] p.name[a] p.operator[:] sigil[$] u.command[ls] u.word[-la]"),
    ("if $ test -d x: $ cd x; make", "p.keyword[if] sigil[$] u.command[test] u.word[-d] u.word[x] p.operator[:] sigil[$] u.command[cd] u.word[x] p.operator[;] u.command[make]"),
    # a clause after a statement is a statement of its own (T12.2); a clause word of a
    # command is an error
    ("if a: x() else: y()", "p.keyword[if] p.name[a] p.operator[:] p.name[x] p.operator[(] p.operator[)] p.keyword[else] p.operator[:] p.name[y] p.operator[(] p.operator[)]"),
    ("if a: $ make else: echo no", "p.keyword[if] p.name[a] p.operator[:] sigil[$] u.command[make] error[else:] u.word[echo] u.word[no]"),
    ("try: x() except E: y()", "p.keyword[try] p.operator[:] p.name[x] p.operator[(] p.operator[)] p.keyword[except] p.name[E] p.operator[:] p.name[y] p.operator[(] p.operator[)]"),
    ("@ if a: for f in fs: g(f)\n      else: h()", "sigil[@] p.keyword[if] p.name[a] p.operator[:] p.keyword[for] p.name[f] p.keyword[in] p.name[fs] p.operator[:] p.name[g] p.operator[(] p.name[f] p.operator[)] p.keyword[else] p.operator[:] p.name[h] p.operator[(] p.operator[)]"),
    # arrow lambdas
    ("f = x => x", "p.name[f] p.operator[=] p.name[x] p.operator[=>] p.name[x]"),
    ("match => 1", "p.name[match] p.operator[=>] p.number[1]"),
    ("x => 1", "u.command[x] u.word[=] u.redirect[>] u.word[1]"),
    # nothing to show
    ("", ""),
    ("   ", ""),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), ROWS)
def test_classes(text: str, expected: str) -> None:
    assert render(text) == expected


def test_a_file_that_starts_with_the_p_default() -> None:
    assert render("x = 1", Mode.P) == "p.name[x] p.operator[=] p.number[1]"


def test_zero_width_tokens_give_no_span() -> None:
    text = "ls\n"
    result = scan(SourceFile("t", text))
    assert any(t.start == t.end for t in result.tokens)
    assert all(s.start < s.end for s in spans(text, result))


def test_styled_is_a_small_value() -> None:
    assert Styled(0, 2, "u.command") == Styled(0, 2, "u.command")
    assert not hasattr(Styled(0, 1, "x"), "__dict__")  # slots


# --- properties -----------------------------------------------------------------


def check_spans(text: str, default: Mode) -> None:
    result = scan(SourceFile("t", text), default=default)
    found = spans(text, result)
    end = 0
    for span in found:
        assert 0 <= span.start < span.end <= len(text), (text, span)
        assert span.start >= end, (text, found)  # in order, no overlap
        end = span.end
        if span.cls == "error":
            continue
        prefix = span.cls.partition(".")[0]
        if prefix in ("u", "p"):
            owners = [
                t
                for t in result.tokens
                if t.kind is not Tok.ERROR
                and t.start <= span.start
                and span.end <= t.end
            ]
            assert any(t.mode.name.lower() == prefix for t in owners), (text, span)
    covered = [(s.start, s.end) for s in found if s.cls == "error"]
    for token in result.tokens:
        if token.kind is Tok.ERROR and token.start < token.end:
            assert any(a <= token.start and token.end <= b for a, b in covered), (
                text,
                token,
            )


@settings(max_examples=400, deadline=None)
@given(text=st.lists(st.sampled_from(FRAGMENTS), min_size=1, max_size=12).map("".join))
@pytest.mark.parametrize("default", [Mode.U, Mode.P])
def test_spans_are_ordered_in_the_text_and_cover_the_errors(
    text: str, default: Mode
) -> None:
    check_spans(text, default)


@pytest.mark.parametrize("text", [*ALL, *EXAMPLES, mixed_text(2000)])
def test_every_example_gives_spans_without_an_exception(text: str) -> None:
    check_spans(text, Mode.U)
    check_spans(text + "\n", Mode.U)


def line_windows(text: str) -> list[tuple[int, int]]:
    windows, begin = [], 0
    for line in text.split("\n"):
        windows.append((begin, begin + len(line)))
        begin += len(line) + 1
    return windows


def check_windows(text: str, default: Mode) -> None:
    """The spans of a window are those of the whole text that touch it."""
    result = scan(SourceFile("t", text), default=default)
    everything = spans(text, result)
    for start, end in line_windows(text):
        expected = [s for s in everything if s.end > start and s.start < end]
        assert spans(text, result, start, end) == expected, (text, start, end)


# atoms that cross lines (T9.0b): the window must hold whatever the scanner reports late
CROSSING = [
    *FRAGMENTS, "'''", '"""', '"', "$(", "(", "\\\n", "\n", "\n    ", "x = (",
    "d = {", "if x:\n    ", "echo 'a\n", "$(ls\n",
]  # fmt: skip


@settings(max_examples=400, deadline=None)
@given(text=st.lists(st.sampled_from(CROSSING), min_size=1, max_size=14).map("".join))
@pytest.mark.parametrize("default", [Mode.U, Mode.P])
def test_the_windows_hold_over_atoms_that_cross_lines(text: str, default: Mode) -> None:
    check_windows(text, default)


@settings(max_examples=400, deadline=None)
@given(text=st.lists(st.sampled_from(FRAGMENTS), min_size=1, max_size=12).map("".join))
@pytest.mark.parametrize("default", [Mode.U, Mode.P])
def test_the_spans_of_a_line_are_those_of_the_whole_text_that_touch_it(
    text: str, default: Mode
) -> None:
    check_windows(text, default)


@pytest.mark.parametrize("text", [*ALL, mixed_text(3000)])
def test_the_windows_of_every_example(text: str) -> None:
    check_windows(text, Mode.U)


def test_window_is_the_checkpoints_around_the_range() -> None:
    text = "ls\nd = {\n  1,\n  2}\npwd\n"
    result = scan(SourceFile("t", text), default=Mode.U)
    offsets = [c.offset for c in result.checkpoints]
    # the lines of the literal share the window of their statement
    inside = [text.index("1,"), text.index("2}")]
    windows = {window(result, o, o + 2) for o in inside}
    assert len(windows) == 1
    a, b = windows.pop()
    assert a in offsets and a <= inside[0] and b >= inside[1] + 2
    # past the ends
    assert window(result, 0, 0)[0] == 0
    assert window(result, len(text), len(text) + 5)[1] == result.tokens[-1].end


def test_window_of_an_empty_scan_is_empty() -> None:
    result = scan(SourceFile("t", ""), default=Mode.U)
    assert window(result, 0, 0) == (0, 0)


def test_an_error_on_an_earlier_line_cuts_a_span_that_crosses_into_the_window() -> None:
    """`match x: '''…`: the error covers the opening quote of a string that goes on
    over the next lines; the window of a later line sees the string cut by it."""
    text = "match x: '''if x:\n    "
    result = scan(SourceFile("t", text), default=Mode.P)
    assert spans(text, result, 18, 22) == [Styled(10, 22, "p.string")]

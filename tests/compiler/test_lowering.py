import ast
import linecache
import re
import warnings

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.fakes import FakeBackend
from tests.programs import ALL, EXAMPLES, PURE_U
from tests.syntax.test_rule1 import FRAGMENTS
from tests.xocases import Case, lowering_cases, lowering_dump
from xoxo.compiler import compile_xoxo
from xoxo.compiler.lower import lower_module
from xoxo.runtime import Session
from xoxo.runtime.types import (
    Command,
    CommandError,
    ExpansionError,
    NotCapturedError,
    Result,
)
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse
from xoxo.syntax.tokens import Tok


def lowered(text: str, *, interactive: bool = False) -> ast.Module:
    src = SourceFile("<test>", text)
    return lower_module(parse(src), src, interactive=interactive)


def unparse(text: str, *, interactive: bool = False) -> str:
    """The lowering of a script, unless ``interactive``: only that shows expressions."""
    return ast.unparse(lowered(text, interactive=interactive))


@pytest.mark.parametrize("case", lowering_cases())
def test_lowering_case(case: Case) -> None:
    """The `#=` block of a case file (`tests/xocases.py`), compared as an AST."""
    assert case.lowering is not None
    actual = lowered(case.text, interactive=case.interactive)
    expected = ast.parse(case.lowering)
    if lowering_dump(actual) != ast.dump(expected):
        shown = ast.unparse(actual).replace("__xoxo__.", "O.")
        assert shown == ast.unparse(expected), case.show()
        pytest.fail(f"same text, different trees\n{case.show()}")


# Lists (T6.1), lowered as at the interactive top level.
LISTS = [
    ("test -d build || mkdir build && cd build",
     "(O.run([O.cmd(['test', '-d', 'build'])]) or O.run([O.cmd(['mkdir', 'build'])]))"
     " and O.check(O.run([O.cmd(['cd', 'build'])]))"),
    ("make && @ notify()", "O.run([O.cmd(['make'])]) and notify()"),
    ("a && b || c && d",
     "(O.run([O.cmd(['a'])]) and O.run([O.cmd(['b'])]) or O.run([O.cmd(['c'])]))"
     " and O.check(O.run([O.cmd(['d'])]))"),
    ("a && b && c",
     "O.run([O.cmd(['a'])]) and O.run([O.cmd(['b'])]) and O.check(O.run([O.cmd(['c'])]))"),
    ("a | b || c",
     "O.run([O.cmd(['a']), O.cmd(['b'])], joins=('|',)) or O.check(O.run([O.cmd(['c'])]))"),
    ("x = $(cd /tmp && pwd)",
     "x = O.capture(lambda: O.run([O.cmd(['cd', '/tmp'])]) and O.run([O.cmd(['pwd'])]))"),
    ("r = ![a || b]",
     "r = O.result(lambda: O.run([O.cmd(['a'])]) or O.run([O.cmd(['b'])]))"),
    ("log = $(make |-e)",
     "log = O.capture(lambda: O.run([O.cmd(['make'])]), streams='both')"),
    ("log = $(make |-eO)",
     "log = O.capture(lambda: O.run([O.cmd(['make'])]), streams='err')"),
    ("echo $(make |-e)",
     "O.check(O.run([O.cmd(['echo', O.word(('value', O.capture(lambda: O.run([O.cmd(['make'])]),"
     " streams='both')))])]))"),
    ("make &", "O.start([O.cmd(['make'])], announce=True)"),
    ("make -j8 | tee log &",
     "O.start([O.cmd(['make', '-j8']), O.cmd(['tee', 'log'])], joins=('|',),"
     " announce=True)"),
    ("$ make &", "O.start([O.cmd(['make'])], announce=True)"),
    ("j = !(sleep 1)", "j = O.start([O.cmd(['sleep', '1'])], capture='both')"),
    ("j = !(make |-E)", "j = O.start([O.cmd(['make'])], capture='out')"),
    ("j = !(make |-O)", "j = O.start([O.cmd(['make'])], capture='err')"),
    ("j = !(make |-OE)", "j = O.start([O.cmd(['make'])])"),
    ("j = !(a | b > f)",
     "j = O.start([O.cmd(['a']), O.cmd(['b'], redirects=[O.redir(1, '>', 'f')])],"
     " joins=('|',), capture='both')"),
    ("!(make).wait()", "O.display(O.start([O.cmd(['make'])], capture='both').wait())"),
    ("r = ![make |-o]", "r = O.result(lambda: O.run([O.cmd(['make'])]), capture='out')"),
    ("r = ![make |-e]", "r = O.result(lambda: O.run([O.cmd(['make'])]), capture='err')"),
    ("r = ![a && b |-oe]",
     "r = O.result(lambda: O.run([O.cmd(['a'])]) and O.run([O.cmd(['b'])]), capture='both')"),
    ("if $ a && b: x()",
     "if O.run([O.cmd(['a'])]) and O.run([O.cmd(['b'])]):\n    O.display(x())"),
    ("root = $(cd @(d) && git rev-parse --show-toplevel)",
     "root = O.capture(lambda: O.run([O.cmd(['cd', O.word(('value', d))])])"
     " and O.run([O.cmd(['git', 'rev-parse', '--show-toplevel'])]))"),
    ("a || @ x if y else z", "O.run([O.cmd(['a'])]) or (x if y else z)"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), LISTS)
def test_lists(text: str, expected: str) -> None:
    assert unparse(text, interactive=True) == expected.replace("O.", "__xoxo__.")


# Groups (T6.4): (source, script, interactive top level when it differs: it displays).
# The lists of a group are checked when the statement that holds it is.
GROUPS = [
    ("(cd src && make)",
     "O.check(O.subshell(lambda: O.run([O.cmd(['cd', 'src'])])"
     " and O.check(O.run([O.cmd(['make'])]))))",
     None),
    ("(cd src; make) > log",
     "O.check(O.subshell(lambda: O.check(O.run([O.cmd(['cd', 'src'])])),"
     " lambda: O.check(O.run([O.cmd(['make'])])), redirects=[O.redir(1, '>', 'log')]))",
     None),
    ("(a; b) &> f",
     "O.check(O.subshell(lambda: O.check(O.run([O.cmd(['a'])])),"
     " lambda: O.check(O.run([O.cmd(['b'])])), redirects=[O.redir(1, '&>', 'f')]))",
     None),
    ("(false; echo x)",
     "O.check(O.subshell(lambda: O.check(O.run([O.cmd(['false'])])),"
     " lambda: O.check(O.run([O.cmd(['echo', 'x'])]))))",
     None),
    ("(a) 2>&1 > f",
     "O.check(O.subshell(lambda: O.check(O.run([O.cmd(['a'])])),"
     " redirects=[O.redir(2, 'dup', 1), O.redir(1, '>', 'f')]))",
     None),
    ("((a; b); c)",
     "O.check(O.subshell(lambda: O.check(O.subshell(lambda: O.check(O.run([O.cmd(['a'])])),"
     " lambda: O.check(O.run([O.cmd(['b'])])))), lambda: O.check(O.run([O.cmd(['c'])]))))",
     None),
    ("(a) && b",
     "O.subshell(lambda: O.run([O.cmd(['a'])])) and O.check(O.run([O.cmd(['b'])]))",
     None),
    ("(echo a; echo b) |> len",
     "len(O.text(O.subshell(lambda: O.check(O.run([O.cmd(['echo', 'a'])])),"
     " lambda: O.check(O.run([O.cmd(['echo', 'b'])])), capture='out')))",
     "O.display(len(O.text(O.subshell(lambda: O.run([O.cmd(['echo', 'a'])]),"
     " lambda: O.run([O.cmd(['echo', 'b'])]), capture='out'))))"),
    ("(cat) <| \"hi\"",
     "O.check(O.subshell(lambda: O.check(O.run([O.cmd(['cat'])])), stdin='hi'))",
     None),
    ("@ \"x\" |$ (cat; echo z)",
     "O.check(O.subshell(lambda: O.run([O.cmd(['cat'])]),"
     " lambda: O.run([O.cmd(['echo', 'z'])]), stdin='x'))",
     None),
    ("(echo a) |$ wc -l",
     "O.check(O.feed(O.text(O.subshell(lambda: O.check(O.run([O.cmd(['echo', 'a'])])),"
     " capture='out')), [O.cmd(['wc', '-l'])]))",
     None),
    ("x = $( (cd /; pwd) )",
     "x = O.capture(lambda: O.subshell(lambda: O.run([O.cmd(['cd', '/'])]),"
     " lambda: O.run([O.cmd(['pwd'])])))",
     None),
    ("if $ (cd x && make):\n    y()",
     "if O.subshell(lambda: O.run([O.cmd(['cd', 'x'])]) and O.run([O.cmd(['make'])])):\n    O.check(y())",
     "if O.subshell(lambda: O.run([O.cmd(['cd', 'x'])]) and O.run([O.cmd(['make'])])):\n    O.display(y())"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "script", "interactive"), GROUPS)
def test_groups(text: str, script: str, interactive: str | None) -> None:
    assert unparse(text) == script.replace("O.", "__xoxo__.")
    assert unparse(text, interactive=True) == (interactive or script).replace(
        "O.", "__xoxo__."
    )


# Failure rules (T6.2), as in a script: the last operand of a statement is checked.
CHECKED = [
    ("make", "O.check(O.run([O.cmd(['make'])]))"),
    ("a | b", "O.check(O.run([O.cmd(['a']), O.cmd(['b'])], joins=('|',)))"),
    ("test -d build || mkdir build && cd build",
     "(O.run([O.cmd(['test', '-d', 'build'])]) or O.run([O.cmd(['mkdir', 'build'])]))"
     " and O.check(O.run([O.cmd(['cd', 'build'])]))"),
    ("a && b", "O.run([O.cmd(['a'])]) and O.check(O.run([O.cmd(['b'])]))"),
    ("a || b", "O.run([O.cmd(['a'])]) or O.check(O.run([O.cmd(['b'])]))"),
    ("a; b", "O.check(O.run([O.cmd(['a'])]))\nO.check(O.run([O.cmd(['b'])]))"),
    # never checked: a tail, `! p`, a condition, a result, a capture
    ("make && @ notify()", "O.run([O.cmd(['make'])]) and notify()"),
    ("! true", "O.run([O.cmd(['true'])], bang=True)"),
    ("a && ! b", "O.run([O.cmd(['a'])]) and O.run([O.cmd(['b'])], bang=True)"),
    ("if $ make:\n    pass", "if O.run([O.cmd(['make'])]):\n    pass"),
    ("x = ![make]", "x = O.result(lambda: O.run([O.cmd(['make'])]))"),
    ("x = $[make]", "x = O.uncaptured(lambda: O.run([O.cmd(['make'])]))"),
    ("x = $(a && b)",
     "x = O.capture(lambda: O.run([O.cmd(['a'])]) and O.run([O.cmd(['b'])]))"),
    # a body and a function are not the top level, even when it is interactive
    ("def build():\n    $ make", "def build():\n    O.check(O.run([O.cmd(['make'])]))"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), CHECKED)
def test_failure_rules_in_a_script(text: str, expected: str) -> None:
    assert unparse(text) == expected.replace("O.", "__xoxo__.")


def test_a_def_body_is_checked_when_interactive() -> None:
    expected = (
        "def build():\n    __xoxo__.check(__xoxo__.run([__xoxo__.cmd(['make'])]))"
    )
    assert unparse("def build():\n    $ make", interactive=True) == expected


def test_the_interactive_top_level_checks_as_a_script_does() -> None:
    expected = (
        "__xoxo__.run([__xoxo__.cmd(['a'])]) "
        "and __xoxo__.check(__xoxo__.run([__xoxo__.cmd(['b'])]))"
    )
    assert unparse("a && b", interactive=True) == expected


# The effect rule and the display rule (T5.9): (source, script, interactive)
EFFECTS = [
    ("@ 1 + 1", None, "O.display(1 + 1)"),
    ("@ None", None, "O.display(None)"),
    ("@ x", None, "O.display(x)"),
    ("@ f()", "O.check(f())", "O.display(f())"),
    ("@ True and $ true", None,
     "O.display(True and O.check(O.run([O.cmd(['true'])])), raises=False)"),
    ("@ $HOME", None, "O.display(O.env['HOME'])"),
    # `p &` is never checked or displayed; `!(p)` is a P value (shown at the prompt)
    ("make &", "O.start([O.cmd(['make'])], announce=True)",
     "O.start([O.cmd(['make'])], announce=True)"),
    ("!(make)", "O.check(O.start([O.cmd(['make'])], capture='both'))", "O.display(O.start([O.cmd(['make'])], capture='both'))"),
    ("@ ![ls]", "O.check(O.result(lambda: O.run([O.cmd(['ls'])])))",
     "O.display(O.result(lambda: O.run([O.cmd(['ls'])])))"),
    ("@ 'doc'", '"""doc"""', "O.display('doc')"),
    ("@ ...", "...", "O.display(...)"),
    ("@ await f()", "O.check(await f())", "O.display(await f())"),
    # a U statement: checked at the interactive top level too
    ("make", "O.check(O.run([O.cmd(['make'])]))", "O.check(O.run([O.cmd(['make'])]))"),
    ("$ make", "O.check(O.run([O.cmd(['make'])]))", "O.check(O.run([O.cmd(['make'])]))"),
    ("x = 1\n@ x + 1", None, "x = 1\nO.display(x + 1)"),
    # blocks display at the prompt, and must have an effect in a script;
    # a `def` or `class` body must have one at the prompt too
    ("if a:\n    f()", "if a:\n    O.check(f())", "if a:\n    O.display(f())"),
    ("if a:\n    ![ls]", "if a:\n    O.check(O.result(lambda: O.run([O.cmd(['ls'])])))",
     "if a:\n    O.display(O.result(lambda: O.run([O.cmd(['ls'])])))"),
    ("if a:\n    $ make", "if a:\n    O.check(O.run([O.cmd(['make'])]))",
     "if a:\n    O.check(O.run([O.cmd(['make'])]))"),
    ("if a:\n    make", None, "if a:\n    O.display(make)"),
    ("if a:\n    ls -la", None, "if a:\n    O.display(ls - la)"),
    ("def f():\n    g()\n    'text'\n    ...", "def f():\n    O.check(g())\n    'text'\n    ...", "def f():\n    O.check(g())\n    'text'\n    ..."),
    ("if a: x", None, "if a:\n    O.display(x)"),
    ("for f in xs: x + 1", None, "for f in xs:\n    O.display(x + 1)"),
    ("def f():\n    x", None, None),
    ("class A:\n    x", None, None),
    ("if a:\n    wc -l @(f)", None, "if a:\n    O.display(wc - l @ f)"),
    ("if a:\n    $X", None, "if a:\n    O.display(O.env['X'])"),
    ("if a:\n    $?", None, "if a:\n    O.display(O.last())"),
    ("if a:\n    1 + 1", None, "if a:\n    O.display(1 + 1)"),
    ("@ x = $(ls)\nwith a:\n    ls -la", None,
     "x = O.capture(lambda: O.run([O.cmd(['ls'])]))\nwith a:\n    O.display(ls - la)"),
    ("if True: 1", None, "if True:\n    O.display(1)"),
    ("for i in range(2): i", None, "for i in range(2):\n    O.display(i)"),
    ("try: 1\nexcept E: 2", None,
     "try:\n    O.display(1)\nexcept E:\n    O.display(2)"),
    ("while a: 1\nelse: 2", None, "while a:\n    O.display(1)\nelse:\n    O.display(2)"),
    ("with a: 1", None, "with a:\n    O.display(1)"),
    ("match a:\n    case 1: 2", None,
     "match a:\n    case 1:\n        O.display(2)"),
    ("if a:\n    def f():\n        x", None, None),
    ("class C: 4", None, None),
    ("for c in 'ab': ![true]", "for c in 'ab':\n    O.check(O.result(lambda: O.run([O.cmd(['true'])])))",
     "for c in 'ab':\n    O.display(O.result(lambda: O.run([O.cmd(['true'])])))"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "script", "interactive"), EFFECTS, ids=[e[0] for e in EFFECTS]
)
def test_effect_and_display_rules(
    text: str, script: str | None, interactive: str | None
) -> None:
    for mode, expected in ((False, script), (True, interactive)):
        if expected is None:
            with pytest.raises(XoxoSyntaxError) as raised:
                unparse(text, interactive=mode)
            diagnostic = raised.value.diagnostic
            assert diagnostic.message == "an expression statement must be a call"
            assert diagnostic.hint == "prefix with `$ ` to run it as a command"
        else:
            assert unparse(text, interactive=mode) == expected.replace(
                "O.", "__xoxo__."
            )


# a bare `$(…)` where the effect rule applies (T11.4): its own message
BARE_CAPTURES = [
    "if True:\n    $(ls)",
    "try: $(false)\nexcept E: pass",
    "if a:\n    $(ls |-e)",
]
# refused in a script, shown at the prompt, in a block too
SCRIPT_CAPTURES = ["@ $(ls)", *BARE_CAPTURES]


@pytest.mark.parametrize("text", BARE_CAPTURES)
def test_a_bare_capture_says_its_output_is_unused(text: str) -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        unparse(text)
    diagnostic = raised.value.diagnostic
    assert diagnostic.message == "the output of `$(…)` is not used"
    assert diagnostic.hint == "run it with `$ cmd`, or keep it: `x = $(cmd)`"
    assert text[diagnostic.span.start : diagnostic.span.end].startswith("$(")


@pytest.mark.parametrize("text", SCRIPT_CAPTURES)
def test_a_capture_at_the_interactive_top_level_is_displayed(text: str) -> None:
    unparse(text, interactive=True)  # no error
    with pytest.raises(XoxoSyntaxError) as raised:
        unparse(text, interactive=False)
    assert raised.value.diagnostic.message == "the output of `$(…)` is not used"


def test_the_error_is_at_the_statement() -> None:
    text = "if a:\n    wc -l @(f)\n"
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<t>", text), interactive=False)
    span = raised.value.diagnostic.span
    assert text[span.start : span.end] == "wc -l @(f)"


def test_display_shows_what_displayhook_shows(
    capsys: pytest.CaptureFixture[str],
) -> None:
    session = Session(FakeBackend(), {})
    namespace: dict[str, object] = {"__xoxo__": session.ops}
    code = compile_xoxo(
        SourceFile("<t>", "@ 1 + 1\n@ None\n@ True and $ true"), interactive=True
    )
    exec(code, namespace)
    assert capsys.readouterr().out == "2\n<returncode=0>\n"


def test_locations_follow_the_source() -> None:
    tree = lowered("ls\né | grep é", interactive=True)
    ast.fix_missing_locations(tree)
    first, second = tree.body
    assert (first.lineno, first.col_offset, first.end_col_offset) == (1, 0, 2)
    assert (second.lineno, second.col_offset, second.end_col_offset) == (2, 0, 12)
    run = second.value.args[0]  # type: ignore[attr-defined]  # under `check`
    cmd1, cmd2 = run.args[0].elts
    assert (cmd1.col_offset, cmd1.end_col_offset) == (0, 2)  # "é": 2 UTF-8 bytes
    assert (cmd2.col_offset, cmd2.end_col_offset) == (5, 12)  # "grep é" in bytes
    word = cmd2.args[0].elts[1]
    assert (word.lineno, word.col_offset, word.end_col_offset) == (2, 10, 12)


def test_exec_against_ops_over_fake_backend() -> None:
    backend = FakeBackend([(0, 0), (0,)])
    session = Session(backend, {})
    namespace = {"__xoxo__": session.ops}
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "ls -la | grep py; echo done"), interactive=True
    )
    exec(code, namespace)
    assert backend.started == [
        (Command(("ls", "-la")), Command(("grep", "py"))),
        (Command(("echo", "done")),),
    ]
    assert session.last_result.returncode == 0


def run(
    text: str, backend: FakeBackend | None = None
) -> tuple[FakeBackend, dict[str, object]]:
    """Compile ``text`` (a script) and run it over a fake backend."""
    backend = backend or FakeBackend()
    session = Session(backend, {})
    namespace: dict[str, object] = {"__xoxo__": session.ops}
    exec(compile_xoxo(SourceFile("<xoxo-1>", text), interactive=False), namespace)
    return backend, namespace


def test_python_assignments_run() -> None:
    _, namespace = run("@ x = 1\nx += 1\nls")
    assert namespace["x"] == 2


def test_env_assignments_reach_the_commands() -> None:
    backend, _ = run("$X = 'a'\necho $X")
    assert backend.started == [(Command(("echo", "a")),)]
    assert backend.env["X"] == "a"


def test_env_augmented_assignment_and_del() -> None:
    backend = FakeBackend()
    backend.env["X"] = "a"
    run("$X += 'b'\n$Y = $X\ndel $X", backend)
    assert {k: v for k, v in backend.env.items() if k != "PWD"} == {
        "LAST_RETURN_CODE": 0,
        "Y": "ab",
    }


def test_status_is_the_last_result() -> None:
    _, namespace = run(
        "@ rc, ok = [(![false], $?.returncode, bool($?))][0][1:]", FakeBackend([(1,)])
    )
    assert (namespace["rc"], namespace["ok"]) == (1, False)


def test_reading_an_unset_variable_raises_what_the_environment_raises() -> None:
    with pytest.raises(KeyError, match="NOPE"):
        run("@ x = $NOPE")


def test_a_failed_command_in_a_condition_takes_the_else() -> None:
    _, namespace = run(
        "if $ false:\n    which = 'then'\nelse:\n    which = 'else'",
        FakeBackend([(1,)]),
    )
    assert namespace["which"] == "else"


def test_a_succeeding_command_in_a_condition_takes_the_then() -> None:
    _, namespace = run("if $ true: which = 'then'\nelse: which = 'else'")
    assert namespace["which"] == "then"


def test_a_result_form_holds_the_result_and_never_raises() -> None:
    backend, namespace = run("r = ![ls]\nbad = ![false]", FakeBackend([(0,), (3,)]))
    assert (namespace["r"].returncode, namespace["bad"].returncode) == (0, 3)  # type: ignore[attr-defined]
    assert backend.started == [(Command(("ls",)),), (Command(("false",)),)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('f"{$HOME=}"', "$HOME='/h'"),
        ('f"{$? = }"', "$? = <returncode=0>"),
        ('f"x {y}"', "x 5"),
        ('f"a {y=} b {$HOME}"', "a y=5 b /h"),
        ('f"{y=:>3}"', "y=  5"),
    ],
)
def test_a_debug_fstring_shows_the_source_not_the_placeholder(
    text: str, expected: str
) -> None:
    """Python copies the text of `{x=}` into the string: it must be the user's."""
    backend = FakeBackend()
    backend.env["HOME"] = "/h"
    _, namespace = run(f"y = 5\nout = {text}", backend)
    assert namespace["out"] == expected


def test_a_failed_first_operand_skips_the_rest_of_an_and() -> None:
    backend, _ = run("false && echo x", FakeBackend([(1,)]))
    assert backend.started == [(Command(("false",)),)]


def test_exit_in_a_group_sets_the_status_and_the_script_goes_on() -> None:
    backend = FakeBackend([(3,)])
    backend.exit_status = 3
    session = Session(backend, {})
    namespace: dict[str, object] = {"__xoxo__": session.ops}
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "r = ![(exit 3)]\nx = r.returncode"), interactive=True
    )
    exec(code, namespace)
    assert namespace["x"] == 3


def test_a_failing_command_in_a_group_stops_a_script() -> None:
    with pytest.raises(CommandError, match="false: exit status 1"):
        run("(false; echo x)", FakeBackend([(1,)]))


def test_a_group_runs_its_commands_in_turn() -> None:
    backend, _ = run("(a; b && c)")
    assert backend.started == [
        (Command(("a",)),),
        (Command(("b",)),),
        (Command(("c",)),),
    ]


def test_a_failed_first_operand_runs_the_rest_of_an_or() -> None:
    backend, _ = run("false || echo x", FakeBackend([(1,)]))
    assert backend.started == [(Command(("false",)),), (Command(("echo", "x")),)]


def test_status_after_a_skipped_operand_is_the_one_that_ran() -> None:
    _, namespace = run("false && b\nrc = $?.returncode", FakeBackend([(1,)]))
    assert namespace["rc"] == 1


def test_a_list_keeps_the_operand_that_decided() -> None:
    _, namespace = run(
        "a = ![true && false]\nb = ![false || false]",
        FakeBackend([(0,), (1,), (2,), (3,)]),
    )
    assert namespace["a"].returncode == 1  # the second operand decided
    assert (
        namespace["b"].returncode == 3
    )  # the second, which is the last operand evaluated


def test_a_failed_statement_of_a_script_raises_and_stops_it() -> None:
    backend = FakeBackend([(0,), (2,)])
    with pytest.raises(CommandError) as raised:
        run("echo a\nmake -j8\necho after", backend)
    assert raised.value.result.returncode == 2
    assert backend.started == [(Command(("echo", "a")),), (Command(("make", "-j8")),)]


def test_a_failure_that_is_not_the_last_operand_does_not_raise() -> None:
    backend, _ = run(
        "false || true\nfalse && x\necho end", FakeBackend([(1,), (0,), (1,)])
    )
    assert [c[0].argv[0] for c in backend.started] == ["false", "true", "false", "echo"]


def test_an_inverted_result_is_never_raised() -> None:
    run("! true\ntrue && ! true", FakeBackend([(0,), (0,), (0,)]))


def test_the_interactive_top_level_raises_and_sets_the_status() -> None:
    backend = FakeBackend([(1,), (0,)])
    session = Session(backend, {})
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "false\n@ rc = $?.returncode"), interactive=True
    )
    namespace: dict[str, object] = {"__xoxo__": session.ops}
    with pytest.raises(CommandError):
        exec(code, namespace)
    assert "rc" not in namespace  # the rest of the input is skipped
    assert session.last_result.returncode == 1


def test_the_chain_of_bash_is_left_associative() -> None:
    """`true || a && b` runs `b`: it is `(true || a) && b`, unlike Python's."""
    backend, _ = run("true || a && b")
    assert backend.started == [(Command(("true",)),), (Command(("b",)),)]


def test_a_condition_in_a_function_returns_the_result() -> None:
    _, namespace = run("def f():\n    return $ make\nr = f()", FakeBackend([(2,)]))
    assert namespace["r"].pipestatus == (2,)  # type: ignore[attr-defined]


def test_a_list_multiplies_the_word() -> None:
    backend, _ = run("names = ['a', 'b']\necho @(names).txt x@(names)")
    assert backend.started == [(Command(("echo", "a.txt", "b.txt", "xa", "xb")),)]


def test_a_list_in_double_quotes_is_an_error() -> None:
    with pytest.raises(ExpansionError, match="cannot use a list"):
        run('names = ["a", "b"]\necho "@(names)"')


def test_an_empty_list_alone_is_no_command() -> None:
    with pytest.raises(ExpansionError, match="the command expands to no word"):
        run("$ @([])")


def test_a_list_in_command_position_is_the_command() -> None:
    backend, _ = run("cmd = ['git', 'status']\n$ @(cmd) -s")
    assert backend.started == [(Command(("git", "status", "-s")),)]


def test_a_path_and_an_int_become_strings() -> None:
    backend, _ = run(
        "import pathlib\nn = 3\necho @(pathlib.Path('p/q')) @(n) \"x@(n)\""
    )
    assert backend.started == [(Command(("echo", "p/q", "3", "x3")),)]


def test_values_are_evaluated_when_the_word_is() -> None:
    backend, namespace = run("n = 0\necho @(n := n + 1) @(n := n + 1) @(n)")
    assert backend.started == [(Command(("echo", "1", "2", "2")),)]
    assert namespace["n"] == 2  # `:=` binds in the module


def test_a_capture_runs_and_gives_its_text() -> None:
    backend, namespace = run(
        'n = $(printf 3)\nr = $(a; b)\necho $(echo x y) "$(echo z)"',
        FakeBackend(stdout=[b"3\n\n", b"a\n", b"b\n", b"x y\n", b"z\n"]),
    )
    assert (namespace["n"], namespace["r"]) == ("3", "a\nb")
    assert backend.started[-1] == (Command(("echo", "x y", "z")),)


def test_a_failed_capture_raises_the_result() -> None:
    with pytest.raises(CommandError) as info:
        run("@ x = $(false)", FakeBackend([(1,)]))
    assert info.value.result.returncode == 1


def test_a_lambda_of_the_users_is_not_looked_into() -> None:
    backend, _ = run("echo $(echo @((lambda: (y := 1))()))")
    assert len(backend.started) == 2


def test_a_capture_in_a_class_body_does_not_see_the_class_names() -> None:
    """The body is a lambda, and a lambda in a class does not see its names."""
    with pytest.raises(NameError, match="'x'"):
        run("class A:\n    x = 1\n    y = $(echo @(x))")


def test_a_block_with_a_command_runs_it_each_time() -> None:
    backend, _ = run("for f in ['a', 'b']:\n    $ echo a\n    pass")
    assert backend.started == [(Command(("echo", "a")),)] * 2


# (source, message, the source text under the error)
ERRORS = [
    ("@(x)", "`@(…)` alone is not a statement", "@(x)"),
    ("echo ok\n@(x)", "`@(…)` alone is not a statement", "@(x)"),
    (
        "echo @(x = 1)",
        "invalid syntax. Maybe you meant '==' or ':=' instead of '='?",
        "x = 1",
    ),
    ("echo @(1 +)", "invalid syntax", ")"),
    ("echo $(echo @(x := 1))", "`:=` is not supported inside `$(…)` yet", "x := 1"),
    (
        "echo $(echo @(await x))",
        "`await` is not supported inside `$(…)` yet",
        "await x",
    ),
    (
        "def f():\n    @ x = $(echo @(yield 1))",
        "`yield` is not supported inside `$(…)` yet",
        "yield 1",
    ),
    (
        "def f():\n    @ x = $(echo @(yield from y))",
        "`yield from` is not supported inside `$(…)` yet",
        "yield from y",
    ),
    (
        "@ x = $(echo $(echo @(é := 1)))",
        "`:=` is not supported inside `$(…)` yet",
        "é := 1",
    ),
    (
        "@ x = $(echo @([y := 1 for z in q]))",
        "`:=` is not supported inside `$(…)` yet",
        "y := 1",
    ),
    ("echo @(é é)", "invalid syntax. Perhaps you forgot a comma?", "é é"),
    ("$? = 1", "cannot assign to `$?`", "$?"),
    ("@ x = ($? := 1)", "cannot assign to `$?`", "$?"),
    ("@ del $?", "cannot delete `$?`", "$?"),
    ("$? += 1", "cannot assign to `$?`", "$?"),
    ("@ f($X=1)", "a xoxo form cannot be used here", "$X"),
    ("@ def f($X): pass", "a xoxo form cannot be used here", "$X"),
    ("def f($X): pass", "a xoxo form cannot be used here", "$X"),
    ("@ x.$Y", "a xoxo form cannot be used here", "$Y"),
    ("@ import $X", "a xoxo form cannot be used here", "$X"),
    ("@ from m import $X", "a xoxo form cannot be used here", "$X"),
    ("@ lambda $X: 1", "a xoxo form cannot be used here", "$X"),
    ("@ x = (1 +", "'(' was never closed", "("),
    ("@ x = 1 +", "invalid syntax", ""),
    ("é = 1 +\nx = 2", "invalid syntax", ""),
    ("@ x = 1 +  $X é", "invalid syntax", "é"),
    ("@ f(a b)", "invalid syntax. Perhaps you forgot a comma?", "a b"),
    ("@ x = )", "unmatched `)`", ")"),  # the scanner's, not Python's
    ("@ x = 1\n  y = 2", "unexpected indent", " "),
    ("return 1", "'return' outside function", "return 1"),
    ("é = 1; return 1", "'return' outside function", "return 1"),
    ("nonlocal x", "nonlocal declaration not allowed at module level", "nonlocal x"),
]


@pytest.mark.parametrize(
    ("text", "message", "covered"), ERRORS, ids=[e[0] for e in ERRORS]
)
def test_errors(text: str, message: str, covered: str) -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<test>", text), interactive=True)
    span = raised.value.diagnostic.span
    assert (raised.value.diagnostic.message, text[span.start : span.end]) == (
        message,
        covered,
    )


def test_compile_registers_the_source_in_linecache() -> None:
    src = SourceFile("<xoxo-7>", "ls\nls -la")
    code = compile_xoxo(src, interactive=True)
    assert code.co_filename == "<xoxo-7>"
    assert linecache.getline("<xoxo-7>", 2) == "ls -la\n"
    linecache.checkcache("<xoxo-7>")
    assert linecache.getline("<xoxo-7>", 1) == "ls\n"
    compile_xoxo(SourceFile("<xoxo-8>", "ls\n"), interactive=True)
    assert linecache.getline("<xoxo-8>", 2) == ""
    compile_xoxo(SourceFile("<xoxo-9>", ""), interactive=True)
    assert linecache.getline("<xoxo-9>", 1) == ""


def test_syntax_errors_propagate() -> None:
    with pytest.raises(XoxoSyntaxError, match="not implemented yet"):
        compile_xoxo(SourceFile("<xoxo-1>", "echo >(a)"), interactive=True)


@pytest.mark.parametrize(
    "text",
    [
        "( x = 1 )",
        "{ x = 1 }",
        "x = $( y = 1 )",
        "![ y = 1 ]",
        "$[ y = 1 ]",
        "cat <( y = 1 )",
        "a | ( y = 1 )",
    ],
)
def test_python_in_a_body_has_no_meaning_yet(text: str) -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        compile_xoxo(SourceFile("<xoxo-1>", text), interactive=False)
    message = "Python statements in a group: not implemented yet"
    assert raised.value.diagnostic.message == message


# the lines that are pure Unix text (M3 exit): source -> lowering.
EXAMPLE_LINES = {
    "ls -la | grep py": (
        "O.check(O.run([O.cmd(['ls', '-la']), O.cmd(['grep', 'py'])], joins=('|',)))"
    ),
    "EDITOR=vim git rebase -i HEAD~3": (
        "O.check(O.run([O.cmd(['git', 'rebase', '-i', 'HEAD~3'], env=[('EDITOR', "
        "'vim')])]))"
    ),
    "find . -name '*.orig' -exec rm {} \\;": (
        "O.check(O.run([O.cmd(['find', '.', '-name', '*.orig', '-exec', 'rm', "
        "'{}', ';'])]))"
    ),
    "rg '\\bfoo\\b' src": "O.check(O.run([O.cmd(['rg', '\\\\bfoo\\\\b', 'src'])]))",
    "ssh user@host uptime": "O.check(O.run([O.cmd(['ssh', 'user@host', 'uptime'])]))",
    'echo "exit status: $?"': (
        "O.check(O.run([O.cmd(['echo', O.word(('lit', 'exit status: '), "
        "('status',))])]))"
    ),
}


def test_spec_lines_are_all_covered() -> None:
    assert set(EXAMPLE_LINES) == set(PURE_U)


@pytest.mark.parametrize(("text", "expected"), EXAMPLE_LINES.items())
def test_spec_line_lowering(text: str, expected: str) -> None:
    assert unparse(text, interactive=True) == expected.replace("O.", "__xoxo__.")


# EXAMPLES lines that M5 lowers as it goes (T5.11 pins them all).
LOWERED_IN_M5 = {
    "$ type ls": "O.check(O.run([O.cmd(['type', 'ls'])]))",
    "if not r: print(r.err)": "if not r:\n    O.display(print(r.err))",
    'echo "Hello $USER, you have @(len(todo)) items"': (
        "O.check(O.run([O.cmd(['echo', O.word(('lit', 'Hello '), ('env', "
        "'USER'), ('lit', ', you have '), ('scalar', len(todo)), ('lit', ' "
        "items'))])]))"
    ),
    'git commit -m @(f"wip {n}")': (
        "O.check(O.run([O.cmd(['git', 'commit', '-m', O.word(('value', f'wip "
        "{n}'))])]))"
    ),
    'for f in Path("src").rglob("*.py"): $ wc -l @(f)': (
        "for f in Path('src').rglob('*.py'):\n"
        "    O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))"
    ),
    "while not $ ping -c1 -W1 @(host) > /dev/null: time.sleep(1)": (
        "while not O.run([O.cmd(['ping', '-c1', '-W1', O.word(('value', host))], "
        "redirects=[O.redir(1, '>', '/dev/null')])]):\n    "
        "O.display(time.sleep(1))"
    ),
    'if $ git diff --quiet: print("clean")': (
        "if O.run([O.cmd(['git', 'diff', '--quiet'])]):\n    O.display(print('clean'))"
    ),
}


@pytest.mark.parametrize(("text", "expected"), LOWERED_IN_M5.items())
def test_spec_lines_of_m5(text: str, expected: str) -> None:
    assert unparse(text, interactive=True) == expected.replace("O.", "__xoxo__.")


# EXAMPLES lines that M6 lowers, as at the interactive top level (T6.10 pins them all).
LOWERED_IN_M6 = {
    "test -d build || mkdir build && cd build": (
        "(O.run([O.cmd(['test', '-d', 'build'])]) or O.run([O.cmd(['mkdir', "
        "'build'])])) and O.check(O.run([O.cmd(['cd', 'build'])]))"
    ),
    "ls -la |> .splitlines() |> len": (
        "O.display(len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines()))"
    ),
    "n = $(git rev-list --count HEAD) |> int": (
        "n = int(O.capture(lambda: O.run([O.cmd(['git', 'rev-list', '--count', 'HEAD'])])))"
    ),
    "rm @($(fd -e pyc).splitlines())": (
        "O.check(O.run([O.cmd(['rm', O.word(('value', O.capture(lambda: "
        "O.run([O.cmd(['fd', '-e', 'pyc'])])).splitlines()))])]))"
    ),
    "jq '.[] | .name' <| json.dumps(rows)": (
        "O.check(O.run([O.cmd(['jq', '.[] | .name'])], stdin=json.dumps(rows)))"
    ),
    "@ rows |> json.dumps |$ jq '.[] | .name'": (
        "O.check(O.feed(json.dumps(rows), [O.cmd(['jq', '.[] | .name'])]))"
    ),
    "r = ![make -j8 |-oe]": (
        "r = O.result(lambda: O.run([O.cmd(['make', '-j8'])]), capture='both')"
    ),
    "![make -j8 |-e].err.splitlines() |> len": (
        "O.display(len(O.result(lambda: O.run([O.cmd(['make', '-j8'])]),"
        " capture='err').err.splitlines()))"
    ),
    "j = !(make -j8)": "j = O.start([O.cmd(['make', '-j8'])], capture='both')",
    "(cd src && make)": (
        "O.check(O.subshell(lambda: O.run([O.cmd(['cd', 'src'])]) and "
        "O.check(O.run([O.cmd(['make'])]))))"
    ),
    "root = $(cd @(d) && git rev-parse --show-toplevel)": (
        "root = O.capture(lambda: O.run([O.cmd(['cd', O.word(('value', d))])])"
        " and O.run([O.cmd(['git', 'rev-parse', '--show-toplevel'])]))"
    ),
}


# One-line nested blocks (T9.5): script lowering, `ast.unparse`.
LOWERED_IN_M9 = {
    "with open(p) as fh: for line in fh: print(line.rstrip())": (
        "with open(p) as fh:\n    for line in fh:\n        O.check(print(line.rstrip()))"
    ),
    'for f in Path("src").rglob("*.py"): if f.stat().st_size > 100_000: $ wc -l @(f)': (
        "for f in Path('src').rglob('*.py'):\n    if f.stat().st_size > 100000:\n"
        "        O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))"
    ),
    "if $ test -d .git: for f in $(git ls-files) |> .splitlines(): $ wc -l @(f)": (
        "if O.run([O.cmd(['test', '-d', '.git'])]):\n"
        "    for f in O.capture(lambda: O.run([O.cmd(['git', 'ls-files'])])).splitlines():\n"
        "        O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))"
    ),
}  # fmt: skip

NESTED_GOLDEN = [
    (
        "@ with open(p) as fh: for line in fh: print(line)",
        "with open(p) as fh:\n    for line in fh:\n        O.check(print(line))",
    ),
    (
        "@ if a: $ ls",
        "if a:\n    O.check(O.run([O.cmd(['ls'])]))",
    ),
    ("if a: if b: x()\nelse: y()", "if a:\n    if b:\n        O.check(x())\nelse:\n    O.check(y())"),
    (  # a clause on the same line: the innermost header that takes it
        "if a: if b: x() else: y()",
        "if a:\n    if b:\n        O.check(x())\n    else:\n        O.check(y())",
    ),
    (
        "if a: for f in fs: g(f)\nelse: y()",
        "if a:\n    for f in fs:\n        O.check(g(f))\nelse:\n    O.check(y())",
    ),
    (
        "if a: for f in fs: g(f)\n      else: y()",
        "if a:\n    for f in fs:\n        O.check(g(f))\n    else:\n        O.check(y())",
    ),
    (
        "@ if a: x()\n  else: y()",
        "if a:\n    O.check(x())\nelse:\n    O.check(y())",
    ),
    (
        "try: x() except OSError: y()",
        "try:\n    O.check(x())\nexcept OSError:\n    O.check(y())",
    ),
    (
        "if $ test -d build: for f in $(ls build) |> .split(): $ rm build/@(f)",
        "if O.run([O.cmd(['test', '-d', 'build'])]):\n"
        "    for f in O.capture(lambda: O.run([O.cmd(['ls', 'build'])])).split():\n"
        "        O.check(O.run([O.cmd(['rm', O.word(('bare', 'build/'), ('value', f))])]))",
    ),
    (
        "def f(x): if x: return $ make",
        "def f(x):\n    if x:\n        return O.run([O.cmd(['make'])])",
    ),
    (
        "try: for h in hosts: $ ssh @(h) uptime\nexcept Exception as e: print(e)",
        "try:\n    for h in hosts:\n"
        "        O.check(O.run([O.cmd(['ssh', O.word(('value', h)), 'uptime'])]))\n"
        "except Exception as e:\n    O.check(print(e))",
    ),
    (  # a block after a nested line, then a clause after that block
        "if a: for x in y:\n          f(x)\n          g(x)\nelif c: h()\nz()",
        "if a:\n    for x in y:\n        O.check(f(x))\n        O.check(g(x))\nelif c:\n    O.check(h())\nO.check(z())",
    ),
    (  # in a def body; a nest point after tabs
        "def f():\n    if a: if b: x()\n          else: y()",
        "def f():\n    if a:\n        if b:\n            O.check(x())\n        else:\n            O.check(y())",
    ),
    (
        "if a:\n\tif b: for x in y: f(x)\n\tz()",
        "if a:\n    if b:\n        for x in y:\n            O.check(f(x))\n    O.check(z())",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), [*LOWERED_IN_M9.items(), *NESTED_GOLDEN])
def test_nested_lines_lowered(text: str, expected: str) -> None:
    assert unparse(text) == expected.replace("O.", "__xoxo__.")


@pytest.mark.parametrize(("text", "expected"), LOWERED_IN_M6.items())
def test_spec_lines_of_m6(text: str, expected: str) -> None:
    assert unparse(text, interactive=True) == expected.replace("O.", "__xoxo__.")


def test_every_spec_line_is_lowered() -> None:
    """M6 is complete: no line of EXAMPLES is left "not implemented yet" (T6.11)."""
    known = PURE_U | LOWERED_IN_M5.keys() | LOWERED_IN_M6.keys() | LOWERED_IN_M9.keys()
    assert [line for line in EXAMPLES if line not in known] == []
    for line in EXAMPLES:
        compile_xoxo(SourceFile("<spec>", line), interactive=True)


# The first examples of the lowering, as at the prompt unless the source says `(script)`.
A96 = [
    ("ls -la | grep py",
     (
        "O.check(O.run([O.cmd(['ls', '-la']), O.cmd(['grep', 'py'])], "
        "joins=('|',)))"
    ), True),
    ("test -d build || mkdir build && cd build",
     "(O.run([O.cmd(['test', '-d', 'build'])]) or O.run([O.cmd(['mkdir', 'build'])]))"
     " and O.check(O.run([O.cmd(['cd', 'build'])]))", False),
    ('echo "Hello $USER, you have @(len(todo)) items"',
     (
        "O.check(O.run([O.cmd(['echo', O.word(('lit', 'Hello '), ('env', "
        "'USER'), ('lit', ', you have '), ('scalar', len(todo)), ('lit', ' "
        "items'))])]))"
    ), True),
    ("n = $(git rev-list --count HEAD) |> int",
     "n = int(O.capture(lambda: O.run([O.cmd(['git', 'rev-list', '--count', 'HEAD'])])))",
     True),
    ('for f in Path("src").rglob("*.py"): $ wc -l @(f)',
     "for f in Path('src').rglob('*.py'):\n"
     "    O.check(O.run([O.cmd(['wc', '-l', O.word(('value', f))])]))", True),
    ('if $ git diff --quiet: print("clean")',
     (
        "if O.run([O.cmd(['git', 'diff', '--quiet'])]):\n    "
        "O.display(print('clean'))"
    ), True),
    ("r = ![make -j8 |-oe]",
     "r = O.result(lambda: O.run([O.cmd(['make', '-j8'])]), capture='both')", True),
    ("j = !(make -j8)", "j = O.start([O.cmd(['make', '-j8'])], capture='both')", True),
    ("ls -la |> .splitlines() |> len",
     "O.display(len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines()))",
     True),
    ("@ rows |> json.dumps |$ jq '.[] | .name'",
     "O.check(O.feed(json.dumps(rows), [O.cmd(['jq', '.[] | .name'])]))", True),
    ("(cd src && make)",
     (
        "O.check(O.subshell(lambda: O.run([O.cmd(['cd', 'src'])]) and "
        "O.check(O.run([O.cmd(['make'])]))))"
    ),
     True),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected", "interactive"), A96)
def test_the_examples_of_the_architecture(
    text: str, expected: str, *, interactive: bool
) -> None:
    got = unparse(text, interactive=interactive)
    assert got.replace("__xoxo__", "O") == expected


def run_as(
    text: str, statuses: list[tuple[int, ...]], *, interactive: bool
) -> FakeBackend:
    backend = FakeBackend(statuses)
    session = Session(backend, {"__xoxo__": None})
    namespace: dict[str, object] = {"__xoxo__": session.ops}
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=interactive)
    exec(code, namespace)
    return backend


# Failure rules: (source, statuses, raises at the prompt, in a script): the same.
# `$?` is set either way; only a statement that must not fail raises.
FAILURES = [
    ("false", [(1,)], True, True),  # U statement
    ("true && false", [(0,), (1,)], True, True),  # last operand
    ("false && true", [(1,)], False, False),  # not the last operand
    ("false || @ 1", [(1,)], False, False),  # a tail
    ("! true", [(0,)], False, False),  # `! p`
    ("x = ![false]", [(1,)], False, False),  # a Result never raises
    ("x = ![false |-e]", [(1,)], False, False),
    ("x = $[false]", [(1,)], False, False),  # nor an uncaptured one
    ("$[false]", [(1,)], True, True),  # dropped
    ("j = !(false)\n@ j.wait()", [(1,)], True, True),  # dropped
    ("x = $(false)", [(1,)], True, True),  # a value that failed
    ("x = $(false |-e)", [(1,)], True, True),
    ("if $ false: pass", [(1,)], False, False),  # `$ L` as a value
    ("(false; true)", [(1,), (0,)], True, True),  # the lists of a group
    ("(true; false)", [(0,), (1,)], True, True),
    ("false |> len", [(1,)], True, True),  # a chain ending in P
    ("@ x = $(echo) |> len", [(1,)], True, True),
    ("cat <| 'x'", [(1,)], True, True),  # `p <| x`
    ("@ 'x' |$ cat", [(1,)], True, True),  # `|$` as a P statement
    ("@ str(1) |$ cat", [(1,)], True, True),
    ("(false; echo in) || echo x", [(1,), (0,)], False, False),  # group lists: last operand only
    ("(false; echo in) && echo x", [(1,), (0,), (0,)], False, False),
    ("echo a && (false; echo b)", [(0,), (1,)], True, True),
    ("x |$ cat", [(0,), (1,)], True, True),  # `|$` as a U statement
    ("false &", [(1,)], False, False),  # background
    ('if True: for f in ["a"]: $ false', [(1,)], True, True),  # a nested body (T9.5)
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "statuses", "at_prompt", "in_script"),
    FAILURES,
    ids=[f[0] for f in FAILURES],
)
def test_failure_rules(
    text: str, statuses: list[tuple[int, ...]], *, at_prompt: bool, in_script: bool
) -> None:
    for interactive, raises in ((True, at_prompt), (False, in_script)):
        if raises:
            with pytest.raises(CommandError):
                run_as(text, statuses, interactive=interactive)
        else:
            run_as(text, statuses, interactive=interactive)


# Display, at the prompt: (source, statuses, stdout, what is printed)
DISPLAYS = [
    ("@ 1 + 1", [], b"", "2\n"),  # a P expression
    ("@ None", [], b"", ""),
    ("@ 'a'", [], b"", "'a'\n"),
    ("echo hi |> len", [(0,)], b"hi\n", "2\n"),  # a chain ending in P
    ("ls", [], b"", ""),  # a pipeline
    ("(ls)", [], b"", ""),  # a group
    ("a && b", [], b"", ""),
    ("a || b", [(1,), (0,)], b"", ""),
    ("x |$ cat", [], b"", ""),
    ("cat <| 'x'", [], b"", ""),
    ("@ ![true]", [], b"", "<returncode=0>\n"),  # a Result is a P value
    ("make &", [], b"", ""),
    ("!(make)", [], b"", "<job 'make' done>\n"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "statuses", "stdout", "shown"), DISPLAYS, ids=[d[0] for d in DISPLAYS]
)
def test_display_rules(
    text: str,
    statuses: list[tuple[int, ...]],
    stdout: bytes,
    shown: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend(statuses, stdout=[stdout] if stdout else [])
    session = Session(backend, {})
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=True)
    exec(code, {"__xoxo__": session.ops})
    assert capsys.readouterr().out == shown


# Fragments that start and end redirections, pipes and prefixes.
REDIRECTION_FRAGMENTS = [
    "> f",
    "2>&1",
    "<<< x",
    "|&",
    "! ",
    "FOO=1 ",
    "< f",
    "&> f",
    "(a; b)",
    "(",
    ")",
    "echo >(a)",
    "|>",
    "<|",
    "|$ ",
    "x |> .a",
    "(x |> f)",
    "![",
    "!(",
    "]",
    " |-e",
    " |-o",
]


@settings(max_examples=500, deadline=None)
@given(
    text=st.lists(
        st.sampled_from([*FRAGMENTS, *ALL, *REDIRECTION_FRAGMENTS]),
        min_size=1,
        max_size=8,
    ).map(" ".join)
)
def test_compiling_raises_nothing_but_syntax_errors(text: str) -> None:
    """Found by fuzzing: `> f` alone crashed the parser with an AssertionError."""
    try:
        with warnings.catch_warnings():  # Python warns about `x is 1` and the like
            warnings.simplefilter("ignore", SyntaxWarning)
            compile_xoxo(SourceFile("<fuzz>", text), interactive=True)
    except XoxoSyntaxError as error:  # no message names a token kind
        words = set(
            re.findall(r"\w+", re.sub(r"`[^`]*`", "", error.diagnostic.message))
        )
        assert not words & {kind.name for kind in Tok}


def test_a_result_form_holds_the_streams_that_the_flags_ask_for() -> None:
    backend = FakeBackend([(0,), (0,), (0,)], stdout=[b"hi\n", b"a\n", b"b\n"])
    _, namespace = run(
        "r = ![echo hi |-o]\nboth = ![a && b |-o]\nplain = ![c]",
        backend,
    )
    assert namespace["r"].out == "hi\n"  # type: ignore[attr-defined]
    assert namespace["both"].out == "a\nb\n"  # type: ignore[attr-defined]


def test_a_result_form_without_the_flag_says_so() -> None:
    _, namespace = run("r = ![echo hi]", FakeBackend([(0,)], stdout=[b"hi\n"]))
    with pytest.raises(NotCapturedError, match=r"!\[… \|-o\]"):
        namespace["r"].out  # type: ignore[attr-defined]  # noqa: B018


def test_a_failed_result_form_does_not_raise_and_sets_the_status() -> None:
    _, namespace = run("rc = (![false |-e], $?.returncode)[1]", FakeBackend([(1,)]))
    assert namespace["rc"] == 1
    _, namespace = run("r = ![false |-e]", FakeBackend([(1,)]))
    assert namespace["r"].returncode == 1  # type: ignore[attr-defined]


def test_a_failed_capture_with_flags_raises() -> None:
    with pytest.raises(CommandError):
        run("x = $(false |-e)", FakeBackend([(1,)]))


def test_a_background_statement_starts_a_job_and_goes_on() -> None:
    backend, _ = run("make &\necho after", FakeBackend([(2,), (0,)]))
    assert backend.started == [(Command(("make",)),), (Command(("echo", "after")),)]
    assert backend.background == [True, False]


def test_a_background_statement_is_not_checked() -> None:
    """A failing job does not stop a script: nothing waits for it."""
    backend, _ = run("make &\necho after", FakeBackend([(2,), (0,)]))
    assert len(backend.started) == 2


def test_a_job_value_waits_when_asked_to() -> None:
    _, namespace = run(
        "j = !(make |-E)\nbefore = $?.returncode\nr = j.wait()\nafter = $?.returncode",
        FakeBackend([(3,)], stdout=[b"out\n"]),
    )
    assert namespace["before"] == 0  # `$?` is set by wait
    assert (namespace["r"].returncode, namespace["r"].out) == (3, "out\n")  # type: ignore[attr-defined]
    assert namespace["after"] == 0  # `r = …` is a P statement: it reset `$?` (T21.11)


def test_a_job_is_not_a_truth_value_nor_a_result() -> None:
    _, namespace = run("j = !(make)")
    job = namespace["j"]
    with pytest.raises(TypeError, match=r"\.wait\(\)"):
        bool(job)
    with pytest.raises(AttributeError, match=r"\.wait\(\)\.out"):
        job.out  # type: ignore[attr-defined]  # noqa: B018


def test_a_job_at_the_prompt_is_displayed(capsys: pytest.CaptureFixture[str]) -> None:
    session = Session(FakeBackend(), {})
    code = compile_xoxo(SourceFile("<xoxo-1>", "!(make)\nmake &"), interactive=True)
    exec(code, {"__xoxo__": session.ops})
    assert capsys.readouterr().out == "<job 'make' done>\n"  # `make &` shows nothing


def test_a_group_as_a_chain_stage_gives_the_output_of_every_list(
    capsys: pytest.CaptureFixture[str],
) -> None:
    backend = FakeBackend([(0,), (0,)], stdout=[b"a\n", b"b\n"])
    session = Session(backend, {})
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "(echo a; echo b) |> len"), interactive=True
    )
    exec(code, {"__xoxo__": session.ops})
    assert capsys.readouterr().out == "3\n"  # "a\nb"


def test_a_group_after_a_value_pipe_runs_both_lists() -> None:
    backend, namespace = run('@ r = "hi" |$ (cat; echo z)', FakeBackend([(0,), (0,)]))
    assert [cmds[0].argv for cmds in backend.started] == [("cat",), ("echo", "z")]
    assert isinstance(namespace["r"], Result)


def test_a_guard_after_a_job_form_closes_with_its_own_paren() -> None:
    _, namespace = run("@ x = (!(true) |> (lambda j: 1)) | 2", FakeBackend([(0,)]))
    assert namespace["x"] == 3

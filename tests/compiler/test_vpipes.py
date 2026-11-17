"""Value pipe chains lowered to calls (T6.6, A§9.3)."""

import ast

import pytest

from tests.fakes import FakeBackend
from xoxo.compiler import compile_xoxo
from xoxo.compiler.lower import lower_module
from xoxo.runtime import Session
from xoxo.runtime.types import CommandError
from xoxo.syntax import SourceFile, XoxoSyntaxError, parse


def unparse(text: str, *, interactive: bool = False) -> str:
    src = SourceFile("<test>", text)
    tree = lower_module(parse(src), src, interactive=interactive)
    return ast.unparse(tree).replace("__xoxo__", "O")


# (source, lowering of the statement); `@` statements are P, the others U
CHAINS = [
    ("@ y = x |> f", "y = f(x)"),
    ("@ y = x |> g |> f", "y = f(g(x))"),
    ("@ y = x |> f(it, 1)", "y = (lambda it: f(it, 1))(x)"),
    ("@ y = x |> (lambda v: v)", "y = (lambda v: v)(x)"),
    ("@ y = x |> len > 3", "y = len(x) > 3"),
    ("@ y = not x |> f", "y = not f(x)"),
    ("@ y = x |> f if c else g", "y = f(x) if c else g"),
    ("@ y = x |> [i for i in it]", "y = (lambda it: [i for i in it])(x)"),
    ("@ y = x |> [it for it in it]", "y = (lambda it: [it for it in it])(x)"),
    ("@ y = x |> [it for it in z]", "y = [it for it in z](x)"),  # no free `it`: a call
    ("@ y = x |> (lambda it: it)", "y = (lambda it: it)(x)"),
    ("@ y = x |> .strip()", "y = x.strip()"),
    ("@ y = x |> .a.b(1)[0]", "y = x.a.b(1)[0]"),
    ("@ y = x |> .strip().split() |> len", "y = len(x.strip().split())"),
    ("@ y = x |> .5 * it", "y = (lambda it: 0.5 * it)(x)"),
    ("@ y = x |> f | g", "y = (f | g)(x)"),  # the stage is `f | g`
    ("@ y = x |> (f | g)", "y = (f | g)(x)"),
    ("@ y = (x |> f) | z", "y = f(x) | z"),  # a guard keeps the pipe out of the stage
    ("@ y = (a |> f) |> g", "y = g(f(a))"),
    ("@ y = h(x |> f, 2)", "y = h(f(x), 2)"),
    ("@ y = x |> g(it |> f)", "y = (lambda it: g(f(it)))(x)"),
    ("@ y = x |> f(it |> g, it)", "y = (lambda it: f(g(it), it))(x)"),
    ("@ y = a | b", "y = a | b"),
    ("@ y = a | b | c", "y = a | b | c"),
    ("@ y = (a | b) | (c | d)", "y = a | b | (c | d)"),
    ("@ y = $(git log) |> len", "y = len(O.capture(lambda: O.run([O.cmd(['git', 'log'])])))"),
    # a U first stage: its text, which raises when the pipeline fails
    ("n = $(git rev-list --count HEAD) |> int",
     "n = int(O.capture(lambda: O.run([O.cmd(['git', 'rev-list', '--count', 'HEAD'])])))"),
    ("ls |> len", "len(O.text(O.run([O.cmd(['ls'])], capture='out')))"),
    ("! ls |> len", "len(O.text(O.run([O.cmd(['ls'])], capture='out', bang=True)))"),
    ("ls | wc |> int",
     "int(O.text(O.run([O.cmd(['ls']), O.cmd(['wc'])], joins=('|',), capture='out')))"),
    ("a && b |> f",
     "O.run([O.cmd(['a'])]) and f(O.text(O.run([O.cmd(['b'])], capture='out')))"),
    ("make && @ g(x |> f)", "O.run([O.cmd(['make'])]) and g(f(x))"),
    ("if $ ls |> len:\n    pass",
     "if len(O.text(O.run([O.cmd(['ls'])], capture='out'))):\n    pass"),
    ("echo @(x |> f)", "O.check(O.run([O.cmd(['echo', O.word(('value', f(x)))])]))"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), CHAINS)
def test_chains(text: str, expected: str) -> None:
    assert unparse(text) == expected


def test_a_chain_never_leaves_a_sentinel_behind() -> None:
    for text, _ in CHAINS:
        try:
            lowered = unparse(text)
        except XoxoSyntaxError:
            continue
        assert "__xoxo_vp__" not in lowered
        assert "__xoxo_it__" not in lowered
        assert "__xoxo_paren__" not in lowered


# The statement rules (A§9.5): (source, interactive top level, script)
STATEMENTS = [
    ("ls -la |> .splitlines() |> len",
     "O.display(len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines()))",
     "len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines())"),
    ("@ x |> f", "O.display(f(x))", "f(x)"),
    ("@ x |> .name", "O.display(x.name)", "x.name"),  # a value pipe has an effect
    ("a; ls |> len",
     "O.run([O.cmd(['a'])])\nO.display(len(O.text(O.run([O.cmd(['ls'])], capture='out'))))",
     "O.check(O.run([O.cmd(['a'])]))\nlen(O.text(O.run([O.cmd(['ls'])], capture='out')))"),
    # a list is not displayed, whatever it holds
    ("a && b |> f",
     "O.run([O.cmd(['a'])]) and f(O.text(O.run([O.cmd(['b'])], capture='out')))",
     "O.run([O.cmd(['a'])]) and f(O.text(O.run([O.cmd(['b'])], capture='out')))"),
    ("a || @ x |> f", "O.run([O.cmd(['a'])]) or f(x)", "O.run([O.cmd(['a'])]) or f(x)"),
    # a block is not the top level
    ("if x:\n    $ ls |> len",
     "if x:\n    len(O.text(O.run([O.cmd(['ls'])], capture='out')))",
     "if x:\n    len(O.text(O.run([O.cmd(['ls'])], capture='out')))"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "interactive", "script"), STATEMENTS)
def test_statement_rules(text: str, interactive: str, script: str) -> None:
    assert unparse(text, interactive=True) == interactive
    assert unparse(text) == script


def shown(
    text: str, backend: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> list[object]:
    """Run ``text`` as at the prompt; the values it displays."""
    values: list[object] = []
    monkeypatch.setattr("sys.displayhook", values.append)
    session = Session(backend, {})
    code = compile_xoxo(SourceFile("<xoxo-1>", text), interactive=True)
    exec(code, {"__xoxo__": session.ops})
    return values


def test_the_output_of_the_first_stage_is_the_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = FakeBackend(stdout=[b"a b\n"])
    assert shown("echo a b |> .split()", backend, monkeypatch) == [["a", "b"]]
    assert backend.started[0][0].argv == ("echo", "a", "b")


def test_a_captured_first_stage_is_text_without_trailing_newlines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = FakeBackend(stdout=[b"3\n\n"])
    assert shown("echo 3 |> int", backend, monkeypatch) == [3]


def test_a_capture_then_a_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    backend = FakeBackend(stdout=[b"3\n"])
    assert shown("@ $(echo 3) |> int", backend, monkeypatch) == [3]


def test_a_failed_first_stage_raises_and_the_function_is_not_called() -> None:
    called: list[object] = []
    backend = FakeBackend([(1,)])
    session = Session(backend, {})
    namespace = {"__xoxo__": session.ops, "f": called.append}
    code = compile_xoxo(SourceFile("<xoxo-1>", "false |> f"), interactive=True)
    with pytest.raises(CommandError):
        exec(code, namespace)
    assert called == []


def test_the_function_is_evaluated_before_the_value() -> None:
    """Decision 25: `F(V)` evaluates `f` first, as Python does."""
    seen: list[str] = []

    def f() -> object:
        seen.append("f")
        return lambda v: v

    def v() -> int:
        seen.append("v")
        return 1

    session = Session(FakeBackend(), {})
    namespace = {"__xoxo__": session.ops, "f": f, "v": v}
    code = compile_xoxo(SourceFile("<xoxo-1>", "@ y = v() |> f()"), interactive=False)
    exec(code, namespace)
    assert seen == ["f", "v"]


def test_a_sentinel_stays_out_of_error_messages() -> None:
    with pytest.raises(XoxoSyntaxError) as raised:
        unparse("@ y = x |> f(")
    assert "__xoxo" not in raised.value.diagnostic.message


def test_await_and_yield_are_refused_in_a_stage_that_becomes_a_lambda() -> None:
    with pytest.raises(
        XoxoSyntaxError, match="`await` is not supported inside a value pipe"
    ):
        unparse("@ y = x |> f(it, await g())")

"""Value pipe chains lowered to calls (T6.6)."""

import ast

import pytest

from tests.fakes import FakeBackend, namespace_for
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
    ("@ y = a |> x => x + 1 |> f", "y = f((lambda x: x + 1)(a))"),
    ("@ y = a |> x => x > 3 |> f", "y = f((lambda x: x > 3)(a))"),
    ("@ y = a |> => _ + 1", "y = (lambda _=None: _ + 1)(a)"),
    ("@ f = x => x |> g", "f = lambda x: g(x)"),
    ("@ y = a |> (x => x |> g) |> h", "y = h((lambda x: g(x))(a))"),
    ("@ y = a |> x => y => x + y", "y = (lambda x: lambda y: x + y)(a)"),
    ("@ y = a |> x => x | 1 |> g", "y = g((lambda x: x | 1)(a))"),
    ("@ y = f <| x => x", "y = f(lambda x: x)"),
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
    # `<|` and `|$` (T6.7)
    ("p <| x", "O.check(O.run([O.cmd(['p'])], stdin=x))"),
    ("jq . <| json.dumps(rows)", "O.check(O.run([O.cmd(['jq', '.'])], stdin=json.dumps(rows)))"),
    ("p | q <| x", "O.check(O.run([O.cmd(['p']), O.cmd(['q'])], joins=('|',), stdin=x))"),
    ("! p <| x", "O.run([O.cmd(['p'])], stdin=x, bang=True)"),
    ("cat <| x |> len", "len(O.text(O.run([O.cmd(['cat'])], capture='out', stdin=x)))"),
    ("@ y = f <| g(x)", "y = f(g(x))"),
    ("@ y = f <| g(x) |> h", "y = h(f(g(x)))"),
    ("@ y = x |> f <| z", "y = f(x)(z)"),  # left associative: `(x |> f) <| z`
    ("@ y = f(it) <| z", "y = (lambda it: f(it))(z)"),
    ("@ y = f <| (g <| x)", "y = f(g(x))"),
    ("@ x |$ p", "O.check(O.feed(x, [O.cmd(['p'])]))"),
    ("@ rows |> json.dumps |$ jq .", "O.check(O.feed(json.dumps(rows), [O.cmd(['jq', '.'])]))"),
    ("@ x |$ p | q", "O.check(O.feed(x, [O.cmd(['p']), O.cmd(['q'])], joins=('|',)))"),
    ("@ x |$ ! p", "O.feed(x, [O.cmd(['p'])], bang=True)"),
    ("x |$ ! p",
     "O.feed(O.text(O.run([O.cmd(['x'])], capture='out')), [O.cmd(['p'])], bang=True)"),
    ("ls |$ wc -l",
     "O.check(O.feed(O.text(O.run([O.cmd(['ls'])], capture='out')), [O.cmd(['wc', '-l'])]))"),
    ("ls |> it.upper() |$ wc -l",
     "O.check(O.feed((lambda it: it.upper())(O.text(O.run([O.cmd(['ls'])], capture='out'))),"
     " [O.cmd(['wc', '-l'])]))"),
    ("ls |> x => x.upper() |$ wc -l",
     "O.check(O.feed((lambda x: x.upper())(O.text(O.run([O.cmd(['ls'])], capture='out'))),"
     " [O.cmd(['wc', '-l'])]))"),
    ("p <| x |$ q",
     "O.check(O.feed(O.text(O.run([O.cmd(['p'])], capture='out', stdin=x)), [O.cmd(['q'])]))"),
    ("@ x |$ a |> f",  # the output of `x |$ a` is the value
     "O.check(f(O.text(O.feed(x, [O.cmd(['a'])], capture='out'))))"),
    ("@ x |$ a |$ b",
     "O.check(O.feed(O.text(O.feed(x, [O.cmd(['a'])], capture='out')), [O.cmd(['b'])]))"),
    ("make && x |$ p",
     "O.run([O.cmd(['make'])]) and O.check(O.feed(O.text(O.run([O.cmd(['x'])], capture='out')), [O.cmd(['p'])]))"),
    ("a <| x && b", "O.run([O.cmd(['a'])], stdin=x) and O.check(O.run([O.cmd(['b'])]))"),
    ("a |$ b || c",
     "O.feed(O.text(O.run([O.cmd(['a'])], capture='out')), [O.cmd(['b'])])"
     " or O.check(O.run([O.cmd(['c'])]))"),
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


# The statement rules: (source, interactive top level, script)
STATEMENTS = [
    ("ls -la |> .splitlines() |> len",
     "O.display(len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines()))",
     "len(O.text(O.run([O.cmd(['ls', '-la'])], capture='out')).splitlines())"),
    ("@ x |> f", "O.display(f(x))", "O.check(f(x))"),
    ("@ x |> .name", "O.display(x.name)", "O.check(x.name)"),  # a value pipe has an effect
    ("ls |> x => x.upper() |$ wc -l",  # it ends in a command: nothing is displayed
     "O.check(O.feed((lambda x: x.upper())(O.text(O.run([O.cmd(['ls'])], capture='out'))), [O.cmd(['wc', '-l'])]))",
     "O.check(O.feed((lambda x: x.upper())(O.text(O.run([O.cmd(['ls'])], capture='out'))), [O.cmd(['wc', '-l'])]))"),
    ("a; ls |> len",
     "O.check(O.run([O.cmd(['a'])]))\nO.display(len(O.text(O.run([O.cmd(['ls'])], capture='out'))))",
     "O.check(O.run([O.cmd(['a'])]))\nlen(O.text(O.run([O.cmd(['ls'])], capture='out')))"),
    # a list is not displayed, whatever it holds
    ("a && b |> f",
     "O.run([O.cmd(['a'])]) and f(O.text(O.run([O.cmd(['b'])], capture='out')))",
     "O.run([O.cmd(['a'])]) and f(O.text(O.run([O.cmd(['b'])], capture='out')))"),
    ("a || @ x |> f", "O.run([O.cmd(['a'])]) or f(x)", "O.run([O.cmd(['a'])]) or f(x)"),
    # `|$` and `p <| x` show nothing, at the prompt or as a P statement
    ("p <| x", "O.check(O.run([O.cmd(['p'])], stdin=x))", "O.check(O.run([O.cmd(['p'])], stdin=x))"),
    ("x |$ p",
     "O.check(O.feed(O.text(O.run([O.cmd(['x'])], capture='out')), [O.cmd(['p'])]))",
     "O.check(O.feed(O.text(O.run([O.cmd(['x'])], capture='out')), [O.cmd(['p'])]))"),
    ("@ x |$ p", "O.check(O.feed(x, [O.cmd(['p'])]))", "O.check(O.feed(x, [O.cmd(['p'])]))"),
    ("@ x |$ ! p", "O.feed(x, [O.cmd(['p'])], bang=True)",
     "O.feed(x, [O.cmd(['p'])], bang=True)"),  # `! p` is never checked
    ("@ f <| x", "O.display(f(x))", "O.check(f(x))"),
    # a block displays too
    ("if x:\n    $ ls |> len",
     "if x:\n    O.display(len(O.text(O.run([O.cmd(['ls'])], capture='out'))))",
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
    exec(code, namespace_for(session))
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
    namespace = namespace_for(session, f=called.append)
    code = compile_xoxo(SourceFile("<xoxo-1>", "false |> f"), interactive=True)
    with pytest.raises(CommandError):
        exec(code, namespace)
    assert called == []


def test_the_function_is_evaluated_before_the_value() -> None:
    """`F(V)` evaluates `f` first, as Python does."""
    seen: list[str] = []

    def f() -> object:
        seen.append("f")
        return lambda v: v

    def v() -> int:
        seen.append("v")
        return 1

    session = Session(FakeBackend(), {})
    namespace = namespace_for(session, f=f, v=v)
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


def test_a_stdin_value_is_written_as_spec_8_3_says(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for text, expected in [
        ("@ 'ab' |$ cat", b"ab\n"),
        ("@ 'ab\\n' |$ cat", b"ab\n"),
        ("@ b'ab' |$ cat", b"ab"),
        ("@ ['a', 'b'] |$ cat", b"a\nb\n"),
        ("cat <| ['a', 'b']", b"a\nb\n"),
        ("cat <| 'x'", b"x\n"),
    ]:
        backend = FakeBackend()
        shown(text, backend, monkeypatch)
        assert backend.stdin_seen == [expected], text


def test_p_left_of_a_value_pipe_into_a_command_gets_its_stdin_from_the_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = FakeBackend(stdout=[b"3\n"])
    assert shown("cat <| 'x' |> int", backend, monkeypatch) == [3]
    assert backend.stdin_seen == [b"x\n"]


def test_the_value_comes_before_the_words_of_a_feed() -> None:
    seen: list[str] = []

    def value() -> str:
        seen.append("value")
        return "v"

    def word() -> str:
        seen.append("word")
        return "w"

    session = Session(FakeBackend(), {})
    namespace = namespace_for(session, value=value, word=word)
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "@ value() |$ echo @(word())"), interactive=False
    )
    exec(code, namespace)
    assert seen == ["value", "word"]


def test_the_words_come_before_the_stdin_of_a_run() -> None:
    """`p <| x` is written p first: its words are evaluated first."""
    seen: list[str] = []

    def value() -> str:
        seen.append("value")
        return "v"

    def word() -> str:
        seen.append("word")
        return "w"

    session = Session(FakeBackend(), {})
    namespace = namespace_for(session, value=value, word=word)
    code = compile_xoxo(
        SourceFile("<xoxo-1>", "echo @(word()) <| value()"), interactive=False
    )
    exec(code, namespace)
    assert seen == ["word", "value"]


def test_status_is_set_by_a_stdin_pipe(monkeypatch: pytest.MonkeyPatch) -> None:
    backend = FakeBackend([(4,)])
    session = Session(backend, {})
    monkeypatch.setattr("sys.displayhook", lambda value: None)
    code = compile_xoxo(SourceFile("<xoxo-1>", "@ 'x' |$ cat"), interactive=True)
    with pytest.raises(CommandError):
        exec(code, namespace_for(session))
    assert session.last_result.returncode == 4


def test_a_failed_stage_before_a_feed_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    backend = FakeBackend([(1,)])
    with pytest.raises(CommandError):
        shown("false |$ cat", backend, monkeypatch)
    assert len(backend.started) == 1  # `cat` never ran

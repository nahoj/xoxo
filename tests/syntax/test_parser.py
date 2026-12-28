import ast
import dataclasses
import itertools

import pytest

from xoxo.compiler.prewrite import rewrite
from xoxo.syntax import Mode, SourceFile, Span, XoxoSyntaxError, nodes, parse
from xoxo.syntax import parser as parser_module
from xoxo.syntax.nodes import Hole, Lit, Word, regions_in
from xoxo.syntax.scanner import scan
from xoxo.syntax.sexpr import sexpr
from xoxo.syntax.tokens import Mode as TokMode
from xoxo.syntax.tokens import ScanResult, Tok, Token


def p(text: str) -> str:
    return sexpr(parse(SourceFile("t", text)))


def ls(*words: str) -> str:
    return f"(ulist (pipe (cmd {' '.join(words)})))"


PARSE_TABLE = [
    # glob qualifiers: the last part of a word, braces give each alternative one
    ("echo *(.)", f"(module {ls('echo', '(word * (qual .))')})"),
    ("echo a(N) b", f"(module {ls('echo', '(word a (qual N))', 'b')})"),
    ('echo "a"$X(N)', f"(module {ls('echo', '(word \"a\" $X (qual N))')})"),
    (
        "echo *.{py,md}(N)",
        "(module (ulist (pipe (cmd echo (word (brace (word *.py (qual N))"
        " (word *.md (qual N))))))))",
    ),
    ("ls > a(N)", "(module (ulist (pipe (cmd ls (redir 1 > (word a (qual N)))))))"),
    ('x = g"*(.n)"', '(module "x = " (GlobString word=(word * (qual .n)) paths=False))'),
    ("", "(module)"),
    ("ls -la", f"(module {ls('ls', '-la')})"),
    (
        "ls -la | grep py",
        "(module (ulist (pipe (cmd ls -la) (cmd grep py))))",
    ),
    ("a|b|c", "(module (ulist (pipe (cmd a) (cmd b) (cmd c))))"),
    ("a; b", f'(module {ls("a")} "; " {ls("b")})'),
    ("a;", f'(module {ls("a")} ";")'),
    ("a;b", f'(module {ls("a")} ";" {ls("b")})'),
    # a backslash-newline after a `;` is skipped (T9.2); it was a "missing command"
    ("a;\\\n", f'(module {ls("a")} ' + r'";\\\n")'),
    ("a\nb", f'(module {ls("a")} "\\n" {ls("b")})'),
    ("a\n\n  \nb\n", f'(module {ls("a")} "\\n\\n  \\n" {ls("b")} "\\n")'),
    ("ls # list", f'(module {ls("ls")} " # list")'),
    ("# c\nls", f'(module "# c\\n" {ls("ls")})'),
    # `NAME=value` with no command (decision 209)
    ("x=3", "(module (ulist (pipe (assigns (set x 3)))))"),
    ("A=1 B=$A", "(module (ulist (pipe (assigns (set A 1) (set B (word $A))))))"),
    ("a && x= || b",
     "(module (ulist (or (and (pipe (cmd a)) (pipe (assigns (set x (word)))))"
     " (pipe (cmd b)))))"),
    # `export` after `&&` or `||` assigns as the statement does
    ("a || export X=1 Y",
     "(module (ulist (or (pipe (cmd a)) (pipe (export (set X 1) Y)))))"),
    ('a && export A="x y"$B C= && b',
     '(module (ulist (and (and (pipe (cmd a)) (pipe (export (set A (word "x y" $B))'
     " (set C (word))))) (pipe (cmd b)))))"),
    ("a &&\n export X=1",
     "(module (ulist (and (pipe (cmd a)) (pipe (export (set X 1))))))"),
    # not `export`: not after `&&` or `||`, or not the plain word
    ("a | export X", "(module (ulist (pipe (cmd a) (cmd export X))))"),
    ("a # x\n# y\nb", f'(module {ls("a")} " # x\\n# y\\n" {ls("b")})'),
    ("  \n\t\nls | wc", '(module "  \\n\\t\\n" (ulist (pipe (cmd ls) (cmd wc))))'),
]  # fmt: skip


EXPORT_OPERAND_ERRORS = [
    ("f && export", "`export` alone: not implemented yet", None),
    ("f && export -p", "`export` options: not implemented yet", None),
    ("f && export -n X", "`export -n` is not in the language", "`del $X`"),
    ("f && export X = v", "`export` takes `X` or `X=word` here", "`export X=v`"),
    ('f && export "X"=1', "`export` takes `X` or `X=word` here", None),
    ("f && export X+=1", "`export` takes `X` or `X=word` here", None),
    ("f && export X | cat", "`|` after `export`: not implemented yet", None),
    ("f && export X=1 |& cat", "`|&` after `export`: not implemented yet", None),
    ("f && export X |> len", "`|>` after `export`: not implemented yet", None),
    ("f && export X &", "`&` after `export`: not implemented yet", None),
    ("f && ! export X", "`!` before `export`: not implemented yet", None),
    ("f && export X > o", "a redirection of `export`: not implemented yet", None),
    (
        "f && export for=1",
        "`for` is a Python keyword: it cannot be assigned",
        "`$for = …` sets the environment variable",
    ),
    (
        "f && export X=*(.)",
        "the value of `NAME=value` is not globbed",
        "quote the parentheses",
    ),
]


@pytest.mark.parametrize(("text", "message", "hint"), EXPORT_OPERAND_ERRORS)
def test_export_operand_errors(text: str, message: str, hint: str | None) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    assert (info.value.diagnostic.message, info.value.diagnostic.hint) == (
        message,
        hint,
    )


@pytest.mark.parametrize(("text", "expected"), PARSE_TABLE)
def test_parse(text: str, expected: str) -> None:
    assert p(text) == expected


def test_structure_of_a_statement() -> None:
    module = parse(SourceFile("t", "ls -la | wc"))
    assert module.default is Mode.U
    assert module.body.kind == "module"
    (hole,) = module.body.pieces
    ulist = hole.node  # type: ignore[union-attr]
    assert (ulist.context, ulist.ops, ulist.tail, ulist.background) == (
        "stmt",
        (),
        None,
        False,
    )
    (operand,) = ulist.operands
    assert operand.kind == "expr"
    pipeline = operand.pieces[0].node
    assert pipeline.joins == ("|",)
    assert pipeline.bang is False
    assert [w.parts[0].text for w in pipeline.elements[0].words] == ["ls", "-la"]
    assert pipeline.elements[0].words[1].parts[0].quoted is False
    spans = [pipeline.span, pipeline.elements[0].span, hole.span]
    assert [(s.start, s.end) for s in spans] == [(0, 11), (0, 6), (0, 11)]


# (text, message, span of the error)
ERRORS = [
    ("{ a", "unclosed `{`", (0, 1)),
    ("{ a; b", "unclosed `{`", (0, 1)),
    ("{ a; }}", "unmatched `}`", (6, 7)),
    ("echo $( { a ) }", "unexpected `)`", (12, 13)),  # not the `)` of `$(`
    ("x = f(${ a | b ) })", "unexpected `)`", (15, 16)),
    ("x = f(${ a ) })", "unexpected `)`", (11, 12)),
    ("{ }", "missing command", (0, 3)),
    ("{;}", "unclosed `{`", (0, 1)),  # a group needs a space after `{`
    ("{a; }", "unclosed `{`", (0, 1)),
    ("{ echo }; }", "unmatched `}`", (10, 11)),
    ("echo }", "unmatched `}`", (5, 6)),
    ("echo a]", "unmatched `]`", (6, 7)),
    ("tr { [", "unclosed `{`", (3, 4)),
    ("echo [a; b]", "unclosed `[`", (5, 6)),  # brackets close in their command
    ("echo $(echo [)", "unclosed `[`", (12, 13)),
    ("echo [a}", "unexpected `}`", (7, 8)),
    ("x = ![ls []a]]", "a glob class that starts with `]` is ambiguous here", (9, 13)),
    ("echo [ x []] ]", "a glob class that starts with `]` is ambiguous here", (9, 12)),
    ("x = ![ls [^]a]]", "a glob class that starts with `]` is ambiguous here", (9, 14)),
    ("x = $[ls []a]]", "a glob class that starts with `]` is ambiguous here", (9, 13)),
    ("{ a & }", "`&` is not allowed inside `{ … }`", (4, 5)),
    ("{ a } b", "a group takes redirections, not arguments", (6, 7)),
    ("x = ${ ls |> len }", "`${ … }` must end in a command, not Python code", (7, 17)),
    ("x = ${ }", "missing command", (4, 8)),
    ("echo ${ a", "unclosed `${`", (5, 7)),
    ("j = !({ a; })", "`!(…)` holds one pipeline of commands", (6, 12)),
    ("ls 'x", "unclosed quote", (3, 4)),
    ("ls 'a\nb", "unclosed quote", (3, 4)),
    ("ls '''x'", "unclosed quote", (3, 6)),
    ('echo "x $A', "unclosed quote", (5, 6)),
    ('echo """x', "unclosed quote", (5, 8)),
    ("echo a'b\n$?\n\"c", "unclosed quote", (6, 7)),
    ("*.py", "a glob cannot be a command name", (0, 4)),
    ("ls | a?", "a glob cannot be a command name", (5, 7)),
    ("[ab] x", "a glob cannot be a command name", (0, 4)),
    ("A=1 ./x/*", "a glob cannot be a command name", (4, 9)),
    ("'a'*", "a glob cannot be a command name", (3, 4)),
    ("ls |", "missing command after `|`", (3, 4)),
    ("ls | | wc", "missing command after `|`", (3, 4)),
    ("| ls", "missing command before `|`", (0, 1)),
    ("; ls", "empty statement", (0, 1)),
    ("a ;; b", "empty statement", (3, 4)),
    ("@(x)", "`@(…)` alone is not a statement", (0, 4)),
    ("echo a\n@(x)", "`@(…)` alone is not a statement", (7, 11)),
    ("echo @(x", "unclosed `@(`", (5, 7)),
    ("echo $(ls", "unclosed `$(`", (5, 7)),
    ("echo $()", "missing command", (5, 8)),
    ("x = $(a ;; b)", "empty statement", (9, 10)),
    ("x = $(; a)", "empty statement", (6, 7)),
    ("x = $(a &&", "missing command after `&&`", (8, 10)),
    ("x = ![a ;; b]", "empty statement", (9, 10)),
    ("echo @()", "empty `@()`", (5, 8)),
    ("echo @( )", "empty `@()`", (5, 9)),
    ("echo @(\n)", "empty `@()`", (5, 9)),
    ("echo @(# c\n)", "empty `@()`", (5, 12)),
    ("x = ![]", "missing command", (4, 7)),
    ("x = ![ls", "unclosed `![`", (4, 6)),
    ("return $ \n", "missing command", (7, 8)),
    ("a &&", "missing command after `&&`", (2, 4)),
    ("a ||\n", "missing command after `||`", (2, 4)),
    (
        "&& a",
        "missing command before `&&`",
        (0, 2),
    ),  # the scanner starts no U statement
    ("@( |$  a ; it $( ]", "unmatched `]`", (17, 18)),  # the scanner's error first
    ("a && && b", "missing command after `&&`", (2, 4)),
    ("a && @ x && b", "`@ X` must be the last operand", (9, 11)),
    ("a && @ x || b", "`@ X` must be the last operand", (9, 11)),
    ("a && @", "`@` needs an expression", (5, 6)),
    ("a && @ # c", "`@` needs an expression", (5, 6)),
    ("x = ![a 2>]", "`2>` needs a target", (8, 10)),
    ("a )", "unexpected `)`", (2, 3)),
    ("()", "missing command", (0, 2)),
    ("(\n)", "missing command", (0, 3)),
    ("(a", "unclosed `(`", (0, 1)),
    ("(a) x", "a subshell takes redirections, not arguments", (4, 5)),
    ("(a) > f x", "a subshell takes redirections, not arguments", (8, 9)),
    (
        "(a) | b &",
        "`&` can only follow one pipeline of commands, a subshell or a group",
        (8, 9),
    ),
    ("j = !( (a) )", "`!(…)` holds one pipeline of commands", (7, 10)),
    ("j = !(a | (b))", "`!(…)` holds one pipeline of commands", (6, 13)),
    ("(a &)", "`&` is not allowed inside `(…)`", (3, 4)),
    ("(a) &>", "`&>` needs a target", (4, 6)),
    # `L1 & L2` (T36.9): the typo, a second `&`, a list before `&`, a form
    ("make 2> &1", "`2>` needs a target", (5, 7)),
    ("echo a >& f", "`>` needs a target", (7, 8)),
    ("echo a 2>& 1", "`2>` needs a target", (7, 9)),
    ("echo a & & echo b", "`&` can only end a Unix pipeline", (9, 10)),
    (
        "echo a && sleep 1 & echo b",
        "`&` can only follow one pipeline of commands, a subshell or a group",
        (18, 19),
    ),
    ("$(sleep 1 & echo b)", "`&` must end the command", (10, 11)),
    # `<(L)` (T36.10): the rules of `$(`
    ("echo <(a & b)", "`&` must end the command", (9, 10)),
    ("echo <()", "missing command", (5, 8)),
    ("echo <(a", "unclosed `<(`", (5, 7)),
    ("echo <(a |-e)", "capture flags only end `$(…)`, `![…]` or `!(…)`", (9, 12)),
    ("echo a &&& echo b", "missing command after `&&`", (7, 9)),
    ("(a;; b)", "empty statement", (3, 4)),
    ("(; a)", "empty statement", (1, 2)),
    # a redirection alone has nothing to apply to
    ("> f", "missing command", (0, 3)),
    ("< f", "missing command", (0, 3)),
    ("2>&1", "missing command", (0, 4)),
    ("> f; ls", "missing command", (0, 3)),
    ("a | 2> f", "missing command", (4, 8)),
    ("\\", "missing command", (0, 1)),
    # what xonsh refuses at run time
    (
        "echo o 1>&2 | cat",
        "redirecting stdout before a pipe: not implemented yet",
        (7, 11),
    ),
    ("a > f | b", "redirecting stdout before a pipe: not implemented yet", (2, 5)),
    ("a &> f |& b", "redirecting stdout before a pipe: not implemented yet", (2, 6)),
    (
        "a 2>&1 >/dev/null | b",
        "redirecting stdout before a pipe: not implemented yet",
        (7, 17),
    ),
    ("a | b < f", "redirecting stdin after a pipe: not implemented yet", (6, 9)),
    (
        "echo x | cat <<< y",
        "redirecting stdin after a pipe: not implemented yet",
        (13, 18),
    ),
    ("cat < f <<< x", "redirecting stdin twice: not implemented yet", (8, 13)),
    ("a 2> f 2> g", "redirecting stderr twice: not implemented yet", (7, 11)),
    ("a &> f 2>&1", "redirecting stderr twice: not implemented yet", (7, 11)),
    ("a > f 1>&2", "redirecting stdout twice: not implemented yet", (6, 10)),
    ("$ A=a(N) env", "the value of `NAME=value` is not globbed", (5, 8)),
    ("cat <<< a(N)", "a `<<<` string is not globbed", (9, 12)),
    ("$ *(.)", "a glob cannot be a command name", (2, 3)),
    # the earliest error in the text, though the other is found first
    ("FOO=$(x $) | a", "`NAME=value` alone has no effect here", (0, 10)),
]


@pytest.mark.parametrize(("text", "message", "span"), ERRORS)
def test_errors(text: str, message: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert diagnostic.message == message
    assert (diagnostic.span.start, diagnostic.span.end) == span


# Words that may be commands: no glob, whatever else they hold.
@pytest.mark.parametrize(
    "text",
    ["a 2>&1 | b", "a < f | b > g", "a > f 2>&1", "a 2>&1 > f", "a 2> f |& b",
     "a 2> f 1>&2", "[ -f x ]", "[[ x ]]", "ls a~b", "echo a[ b]", "echo \\]", "echo []", "~/bin/x",
     "'*' a", "\\* a", '"?" a', "ls *.py", "A=*.py ls", "./a\\[b"],
)  # fmt: skip
def test_text_that_can_be_a_command(text: str) -> None:
    assert parse(SourceFile("t", text))


def test_the_parser_and_the_runtime_agree_on_what_a_glob_is() -> None:
    from xoxo.runtime import expand

    assert nodes.GLOB.pattern == expand._GLOB.pattern


# Continuations join lines; they are not tokens of the language.
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ls |\n  grep py", "(module (ulist (pipe (cmd ls) (cmd grep py))))"),
        ("ls \\\n  -la", "(module (ulist (pipe (cmd ls -la))))"),
        ("ls a\\\nb", "(module (ulist (pipe (cmd ls ab))))"),
    ],
)
def test_continuations(text: str, expected: str) -> None:
    assert p(text) == expected


# Python text (T5.2): exact source slices, with a hole for each xoxo form. A text piece
# is a JSON string; `$NAME` and `$?` are holes; `@ ` and `@@` are dropped.
PYTHON_TABLE = [
    ("x = 5", '(module "x = 5")'),
    ("@ x = 1", '(module "x = 1")'),
    ("import json", '(module "import json")'),
    ('$EDITOR = "vim"', '(module $EDITOR " = \\"vim\\"")'),
    ("$X += 'a'", "(module $X \" += 'a'\")"),
    ("del $X", '(module "del " $X)'),
    ("@ print($HOME, $?)", '(module "print(" $HOME ", " $? ")")'),
    ('@ y = f"{$HOME}/x"', '(module "y = f\\"{" $HOME "}/x\\"")'),
    ("x = $?.returncode", '(module "x = " $? ".returncode")'),
    ("@ x = $?  # c", '(module "x = " $? "  # c")'),
    ("@@\nx = ls", '(module "\\nx = ls")'),
    ("$ type ls", f"(module {ls('type', 'ls')})"),
    # blocks: a U statement on an indented line, after a header, a one-line body
    ("for f in xs:\n    $ echo a\n    x = 1",
     f'(module "for f in xs:\\n    " {ls("echo", "a")} "\\n    x = 1")'),
    ("for f in xs: $ echo a", f'(module "for f in xs: " {ls("echo", "a")})'),
    ("if x:\n    pass\nelse: $ ls", f'(module "if x:\\n    pass\\nelse: " {ls("ls")})'),
    ("if x:\n    @ print(1)\n    $ ls | wc\n",
     '(module "if x:\\n    " "print(1)\\n    " (ulist (pipe (cmd ls) (cmd wc))) "\\n")'),
    ("@dec\ndef f(): pass", '(module "@dec\\ndef f(): pass")'),
    ("if x:\n    # c\n\n    y = 1\n", '(module "if x:\\n    # c\\n\\n    y = 1\\n")'),
    ("x = (1,\n  2)", '(module "x = (1,\\n  2)")'),
    ("x = 1 \\\n  + 2", '(module "x = 1 \\\\\\n  + 2")'),
    ("x = 5; ls -la", '(module "x = 5; ls -la")'),  # after `;`, the mode of the statement before (53)
    ("ls -la; cd src", f'(module {ls("ls", "-la")} "; " {ls("cd", "src")})'),
    ("ls; x = 5", f'(module {ls("ls")} "; x = 5")'),
    ("    $ ls", f'(module "    " {ls("ls")})'),
]  # fmt: skip


# `$ L` and `![L]` in Python text (T5.5); `:open` and `:result` name the list's context.
OPEN_TABLE = [
    ('if $ git diff --quiet: print("clean")',
     '(module "if " (ulist:open (pipe (cmd git diff --quiet))) ": print(\\"clean\\")")'),
    ("while not $ ping -c1 -W1 h > /dev/null: time.sleep(1)",
     '(module "while not " (ulist:open (pipe (cmd ping -c1 -W1 h (redir 1 > /dev/null)))) ": time.sleep(1)")'),
    ("def f():\n    return $ make\n",
     '(module "def f():\\n    return " (ulist:open (pipe (cmd make))) "\\n")'),
    ("if $ grep -q x f: y()",
     '(module "if " (ulist:open (pipe (cmd grep -q x f))) ": y()")'),
    ("@ True and $ true", '(module "True and " (ulist:open (pipe (cmd true))))'),
    ("if $ ls # c\n    x", '(module "if " (ulist:open (pipe (cmd ls))) " # c\\n    x")'),
    ("if $ a:\n  pass\nelif $ b: 1",
     '(module "if " (ulist:open (pipe (cmd a))) ":\\n  pass\\nelif " (ulist:open (pipe (cmd b))) ": 1")'),
    ("ok = ![git diff --quiet]",
     '(module "ok = " (result (ulist:result (pipe (cmd git diff --quiet)))))'),
    ("x = $[ls]", '(module "x = " (uncaptured (ulist:uncaptured (pipe (cmd ls)))))'),
    ("$[a && b]",
     '(module (uncaptured (ulist:uncaptured (and (pipe (cmd a)) (pipe (cmd b))))))'),
    ("$[a; b]",
     '(module (uncaptured (ulist:uncaptured (pipe (cmd a))) (ulist:uncaptured (pipe (cmd b)))))'),
    ("x = f(![ls], 2)", '(module "x = f(" (result (ulist:result (pipe (cmd ls)))) ", 2)")'),
    ("@ x = ![a] + ![b]",
     '(module "x = " (result (ulist:result (pipe (cmd a)))) " + " (result (ulist:result (pipe (cmd b)))))'),
    ("x = ![a | b > f]",
     '(module "x = " (result (ulist:result (pipe (cmd a) (cmd b (redir 1 > f))))))'),
    ("x = ![a\n]", '(module "x = " (result (ulist:result (pipe (cmd a)))))'),
    ("x = ![ls # c\n]", '(module "x = " (result (ulist:result (pipe (cmd ls)))))'),
    ("x = ![ls\n# c\n]", '(module "x = " (result (ulist:result (pipe (cmd ls)))))'),
    ("x = ![\nls\n]", '(module "x = " (result (ulist:result (pipe (cmd ls)))))'),
    ("x = ![a; b]",
     '(module "x = " (result (ulist:result (pipe (cmd a))) (ulist:result (pipe (cmd b)))))'),
    ("x = ![a\n# c\nb;]",
     '(module "x = " (result (ulist:result (pipe (cmd a))) (ulist:result (pipe (cmd b)))))'),
    ("x = ![a\n  b && c |-o]",
     '(module "x = " (result out (ulist:result (pipe (cmd a))) (ulist:result (and (pipe (cmd b)) (pipe (cmd c))))))'),
    ("x = $(ls\n# c\nb)",
     '(module "x = " (capture (ulist:capture (pipe (cmd ls))) (ulist:capture (pipe (cmd b)))))'),
    ("x = $(# c\nls)", '(module "x = " (capture (ulist:capture (pipe (cmd ls)))))'),
    ("x = $(a; # c\n b;)",
     '(module "x = " (capture (ulist:capture (pipe (cmd a))) (ulist:capture (pipe (cmd b)))))'),
    ("x = ![a |\n  b]", '(module "x = " (result (ulist:result (pipe (cmd a) (cmd b)))))'),
]  # fmt: skip


# Lists (T6.1): `(and A B)` and `(or A B)` are folded left; a tail is its region.
LIST_TABLE = [
    ("a && b", "(module (ulist (and (pipe (cmd a)) (pipe (cmd b)))))"),
    ("a || b", "(module (ulist (or (pipe (cmd a)) (pipe (cmd b)))))"),
    ("a && b || c && d",
     "(module (ulist (and (or (and (pipe (cmd a)) (pipe (cmd b))) (pipe (cmd c))) (pipe (cmd d)))))"),
    ("a | b && c | d",
     "(module (ulist (and (pipe (cmd a) (cmd b)) (pipe (cmd c) (cmd d)))))"),
    ("a &&\n  b", "(module (ulist (and (pipe (cmd a)) (pipe (cmd b)))))"),
    ("make && @ notify()",
     '(module (ulist (and (pipe (cmd make)) (pregion expr "notify()"))))'),
    ("a || @ f(1, 2)  # c",
     '(module (ulist (or (pipe (cmd a)) (pregion expr "f(1, 2)  "))) "# c")'),
    ("a && b || @ x if y else z",
     '(module (ulist (or (and (pipe (cmd a)) (pipe (cmd b))) (pregion expr "x if y else z"))))'),
    ("a && @ {1: 2}[1]; b",
     '(module (ulist (and (pipe (cmd a)) (pregion expr "{1: 2}[1]"))) "; " (ulist (pipe (cmd b))))'),
    ("@(x) && b",
     '(module (ulist (and (pipe (cmd (word (py "x")))) (pipe (cmd b)))))'),
    ("$ a && b", "(module (ulist (and (pipe (cmd a)) (pipe (cmd b)))))"),
    ("x = $(cd /tmp && pwd)",
     '(module "x = " (capture (ulist:capture (and (pipe (cmd cd /tmp)) (pipe (cmd pwd))))))'),
    ("r = ![a || b]", '(module "r = " (result (ulist:result (or (pipe (cmd a)) (pipe (cmd b))))))'),
    ("x = $(a && b; c)",
     '(module "x = " (capture (ulist:capture (and (pipe (cmd a)) (pipe (cmd b)))) (ulist:capture (pipe (cmd c)))))'),
    ("if $ a && b: x()",
     '(module "if " (ulist:open (and (pipe (cmd a)) (pipe (cmd b)))) ": x()")'),
    ("if $ a && @ f(): x",
     '(module "if " (ulist:open (and (pipe (cmd a)) (pregion expr "f()"))) ": x")'),
    ("root = $(cd @(d) && git rev-parse --show-toplevel)",
     '(module "root = " (capture (ulist:capture (and (pipe (cmd cd (word (py "d")))) (pipe (cmd git rev-parse --show-toplevel))))))'),
]  # fmt: skip


# Subshells and groups (T6.4): `(subshell LISTS… REDIRECTS…)` or `(block …)`, one list
# per `;` or newline.
COMPOUND_TABLE = [
    ("(cd src && make)",
     "(module (ulist (pipe (subshell (ulist:compound (and (pipe (cmd cd src)) (pipe (cmd make))))))))"),
    ("(cd src; make) > log",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd cd src))) (ulist:compound (pipe (cmd make))) (redir 1 > log)))))"),
    ("(a; b) &> f",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b))) (redir 1 &> f)))))"),
    ("(a\nb)",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))))"),
    ("(a;\n b;)",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))))"),
    ("(a # c\n b)",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))))"),
    ("(a) 2>&1 > f",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (redir 2 dup 1) (redir 1 > f)))))"),
    ("(a) < in 2> err",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (redir 0 < in) (redir 2 > err)))))"),
    ("((a; b); c)",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (subshell (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))) (ulist:compound (pipe (cmd c)))))))"),
    ("(a) && (b) || c",
     "(module (ulist (or (and (pipe (subshell (ulist:compound (pipe (cmd a))))) (pipe (subshell (ulist:compound (pipe (cmd b)))))) (pipe (cmd c)))))"),
    ("(a | b)",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a) (cmd b)))))))"),
    ("(a); b",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a)))))) \"; \" (ulist (pipe (cmd b))))"),
    ("x = $( (cd /; pwd) )",
     '(module "x = " (capture (ulist:capture (pipe (subshell (ulist:compound (pipe (cmd cd /))) (ulist:compound (pipe (cmd pwd))))))))'),
    ("if $ (cd x && make): y()",
     '(module "if " (ulist:open (pipe (subshell (ulist:compound (and (pipe (cmd cd x)) (pipe (cmd make))))))) ": y()")'),
    ("(a) > f 2> g",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a))) (redir 1 > f) (redir 2 > g)))))"),
    # `{ L }` (2026-11-22): a group in the current context, closed by a word `}`
    ("{ cd src; make; } > log",
     "(module (ulist (pipe (block (ulist:compound (pipe (cmd cd src))) (ulist:compound (pipe (cmd make))) (redir 1 > log)))))"),
    ("{ a\nb }", "(module (ulist (pipe (block (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))))"),
    ("{ a; b;}", "(module (ulist (pipe (block (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))))"),
    ("{ echo a}", "(module (ulist (pipe (block (ulist:compound (pipe (cmd echo a)))))))"),
    ("{ ls |> f}", '(module (ulist (pipe (block (ulist:compound (pregion expr (pipe (cmd ls)) " " |> " f"))))))'),
    ("{ echo [ a ] {x} }", "(module (ulist (pipe (block (ulist:compound (pipe (cmd echo [ a ] {x})))))))"),
    ("x = $[{ ls []a] }]", '(module "x = " (uncaptured (ulist:uncaptured (pipe (block (ulist:compound (pipe (cmd ls []a]))))))))'),
    ("x = ![{ ls []a] }]", '(module "x = " (result (ulist:result (pipe (block (ulist:compound (pipe (cmd ls []a]))))))))'),
    ("x = ![ls *.[ch] [(] [{]]",
     '(module "x = " (result (ulist:result (pipe (cmd ls *.[ch] [(] [{])))))'),  # a glob class escapes its content
    ("![ls [[:alpha:]]]", "(module (result (ulist:result (pipe (cmd ls [[:alpha:]])))))"),
    ("![ls [^a]* [[:alpha:][:digit:]]]",
     "(module (result (ulist:result (pipe (cmd ls [^a]* [[:alpha:][:digit:]])))))"),
    ("echo [ -f x # c\n  ]", "(module (ulist (pipe (cmd echo [ -f x ]))))"),  # a newline in brackets goes on
    ("ls | # c\nwc", "(module (ulist (pipe (cmd ls) (cmd wc))))"),
    ("echo ${X:-a]}", "(module (ulist (pipe (cmd echo (word ${X:-a]})))))"),  # the default is not matched
    ("{}", "(module (ulist (pipe (cmd {}))))"),  # a command name like any word
    ("{ { a; }; b }",
     "(module (ulist (pipe (block (ulist:compound (pipe (block (ulist:compound (pipe (cmd a)))))) (ulist:compound (pipe (cmd b)))))))"),
    ("{ a; } && { b; }",
     "(module (ulist (and (pipe (block (ulist:compound (pipe (cmd a))))) (pipe (block (ulist:compound (pipe (cmd b))))))))"),
    ("x |$ { cat; echo z }",
     '(module (ulist (pregion expr (pipe (cmd x)) " " |$ (rhs (pipe (block (ulist:compound (pipe (cmd cat))) (ulist:compound (pipe (cmd echo z)))))))))'),
    ("{ a | b } |> f", '(module (ulist (pregion expr (pipe (block (ulist:compound (pipe (cmd a) (cmd b))))) " " |> " f")))'),
    ("r = ![{ a; b }]",
     '(module "r = " (result (ulist:result (pipe (block (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b))))))))'),
    ("x = $( { a; } )", '(module "x = " (capture (ulist:capture (pipe (block (ulist:compound (pipe (cmd a))))))))'),
    ("echo { b }", "(module (ulist (pipe (cmd echo { b }))))"),  # not at command position
    ("{x}", "(module (ulist (pipe (cmd {x}))))"),
    # a subshell or a group in a pipeline, `! ( L )` (decision 203)
    ("(a) | b",
     "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd a)))) (cmd b))))"),
    ("a |& { b; } > f",
     "(module (ulist (pipe (cmd a) |& (block (ulist:compound (pipe (cmd b))) (redir 1 > f)))))"),
    ("! (a)",
     "(module (ulist (pipe ! (subshell (ulist:compound (pipe (cmd a)))))))"),
    # `${ L }` (2026-11-22): `$(L)` in the current context
    ("x = ${ cd /; pwd; }",
     '(module "x = " (capture-here (ulist:capture (pipe (cmd cd /))) (ulist:capture (pipe (cmd pwd)))))'),
    ("echo ${ a; }", "(module (ulist (pipe (cmd echo (word (capture-here (ulist:capture (pipe (cmd a)))))))))"),
    ('echo "<${ a; b }>"',
     '(module (ulist (pipe (cmd echo (word "<" dq(capture-here (ulist:capture (pipe (cmd a))) (ulist:capture (pipe (cmd b)))) ">")))))'),
    ("echo x${ a; }", "(module (ulist (pipe (cmd echo (word x (capture-here (ulist:capture (pipe (cmd a)))))))))"),
    ("x = f(${ a })", '(module "x = f(" (capture-here (ulist:capture (pipe (cmd a)))) ")")'),
    ("echo ${HOME}", "(module (ulist (pipe (cmd echo (word $HOME)))))"),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), COMPOUND_TABLE)
def test_subshells_and_groups(text: str, expected: str) -> None:
    assert sexpr(parse(SourceFile("t", text))) == expected


def test_a_subshell_may_redirect_what_a_command_may_not() -> None:
    """The rule on redirected pipeline stages is about xonsh's commands: xoxo swaps the
    fds of a subshell or a group itself."""
    parse(SourceFile("t", "(a) > f 2> g 2>&1"))


def test_spans_of_a_subshell() -> None:
    module = parse(SourceFile("t", "(a; b) > f"))
    node = module.body.pieces[0].node.operands[0].pieces[0].node.elements[0]  # type: ignore[union-attr]
    assert (node.span.start, node.span.end) == (0, 10)


# Value pipes (T6.5): `|>`, `<|`, `|$` are pieces of their own, `(rhs P)` is the U side
# of a `|$`, `(guard)` a P bracket that holds a pipe, and the text pieces are exact.
CHAIN_TABLE = [
    ("ls -la |> .splitlines() |> len",
     '(module (ulist (pregion expr (pipe (cmd ls -la)) " " |> " .splitlines() " |> " len")))'),
    ("@ rows |> json.dumps |$ jq .",
     '(module "rows " |> " json.dumps " |$ (rhs (pipe (cmd jq .))))'),
    ("p <| x", '(module (ulist (pregion expr (pipe (cmd p)) " " <| " x")))'),
    ("@ f <| g(x)", '(module "f " <| " g(x)")'),
    ("@ (x |> f) | y", '(module (guard) "x " |> " f) | y")'),
    ("@ x |> (f | y)", '(module "x " |> " (f | y)")'),
    ("@ f(x |> g) | y", '(module "f(x " |> " g) | y")'),
    ("@ x |> f(it) <| (g <| y)", '(module "x " |> " f(it) " <| " " (guard) "g " <| " y)")'),
    ("@ [x |> f for x in y]", '(module "[x " |> " f for x in y]")'),
    ("ls |>\n    len", '(module (ulist (pregion expr (pipe (cmd ls)) " " |> "len")))'),
    ("@ x |>\n    len", '(module "x " |> "len")'),
    ("x = $(git log) |> len",
     '(module "x = " (capture (ulist:capture (pipe (cmd git log)))) " " |> " len")'),
    ("make && x |$ p",
     '(module (ulist (and (pipe (cmd make)) (pregion expr (pipe (cmd x)) " " |$ (rhs (pipe (cmd p)))))))'),
    ("a <| x && b",
     '(module (ulist (and (pregion expr (pipe (cmd a)) " " <| " x ") (pipe (cmd b)))))'),
    ("jq . <| json.dumps(rows) || b",
     '(module (ulist (or (pregion expr (pipe (cmd jq .)) " " <| " json.dumps(rows) ") (pipe (cmd b)))))'),
    ("a |$ b && c",
     '(module (ulist (and (pregion expr (pipe (cmd a)) " " |$ (rhs (pipe (cmd b))) " ") (pipe (cmd c)))))'),
    ("x |$ a |> f", '(module (ulist (pregion expr (pipe (cmd x)) " " |$ (rhs (pipe (cmd a))) " " |> " f")))'),
    ("a && b |> f; c",
     '(module (ulist (and (pipe (cmd a)) (pregion expr (pipe (cmd b)) " " |> " f"))) "; " (ulist (pipe (cmd c))))'),
    ("if $ a |> f: pass",
     '(module "if " (ulist:open (pregion expr (pipe (cmd a)) " " |> " f")) ": pass")'),
    ("@ y = x |> len > 3", '(module "y = x " |> " len > 3")'),
    ("@ x |> f  # c", '(module "x " |> " f  # c")'),
    ('@ s = "a |> b"', '(module "s = \\"a |> b\\"")'),
    # arrow lambdas: a head, a colon, and the parentheses of those that need them
    ("@ f = x => x", '(module "f = " (lambda) "x " => " x")'),
    ("@ f = (x, y) => x", '(module "f = " (lambda) "x, y" => " x")'),
    ("@ f = => _", '(module "f = " (implicit) " _")'),
    ("@ a |> x => x |> g", '(module "a " |> " " (open) (lambda) "x " => " x" (close) " " |> " g")'),
    ("@ a |> => _", '(module "a " |> " " (open) (implicit) " _" (close))'),
    ("@ (x=a |> f) => x", '(module (lambda) "x=a " |> " f" => " x")'),
    ("@ f = (x,\n y) => x", '(module "f = " (open) (lambda) "x,\\n y" => " x" (close))'),
    ("@ (x |$ a) + 1", '(module (guard) "x " |$ (rhs (pipe (cmd a))) ") + 1")'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), CHAIN_TABLE)
def test_chains(text: str, expected: str) -> None:
    assert sexpr(parse(SourceFile("t", text))) == expected


CHAIN_ERRORS = [
    ("x = $(git log |> len)", "`$(…)` must end in a command, not Python code",
     "write `$(git log) |> len`", (6, 20)),
    ("x = ![a |> f]", "`![…]` must end in a command, not Python code",
     "write `![a] |> f`", (6, 12)),
    ("x = $(a && b |> f)", "`$(…)` must end in a command, not Python code",
     "write `$(a && b) |> f`", (11, 17)),
    ("echo $(a |> f)", "`$(…)` must end in a command, not Python code",
     "write `$(a) |> f`", (7, 13)),
    ("a |> f && b", "an operand of `&&` and `||` must end in a command",
     "use `if …:` or Python's `and`", (0, 7)),
    ("a <| x |> f || b", "an operand of `&&` and `||` must end in a command",
     "use `if …:` or Python's `and`", (0, 12)),
    ("f <| g <| x", "`<|` cannot be chained", "write `x |> g |> f`", (7, 9)),
    ("@ f <| g <| x", "`<|` cannot be chained", "write `x |> g |> f`", (9, 11)),
    ("x |$ a <| y", "stdin is given twice", None, (7, 9)),
    ("x |$ a < f", "stdin is given twice", None, (7, 10)),
    ("x |$ a <<< y", "stdin is given twice", None, (7, 12)),
    ("cat < f <| x", "stdin is given twice", None, (8, 10)),
    ("x |$ (cat) < f", "stdin is given twice", None, (11, 14)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "message", "hint", "span"), CHAIN_ERRORS)
def test_chain_errors(
    text: str, message: str, hint: str | None, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert (diagnostic.message, diagnostic.hint) == (message, hint)
    assert (diagnostic.span.start, diagnostic.span.end) == span


def test_a_pipe_that_ends_a_line_spans_the_newline_and_the_indentation() -> None:
    module = parse(SourceFile("t", "@ x |>\n    len"))
    pipe = next(p for p in module.body.pieces if isinstance(p, nodes.Pipe))
    assert (pipe.op, pipe.span.start, pipe.span.end) == ("|>", 4, 11)


def test_a_pipe_inside_a_string_is_not_one() -> None:
    module = parse(SourceFile("t", "@ s = '|>'"))
    assert not any(isinstance(p, nodes.Pipe) for p in module.body.pieces)


def test_the_region_of_a_chain_starts_at_its_pipeline() -> None:
    module = parse(SourceFile("t", "echo a |> f"))
    ulist = module.body.pieces[0].node  # type: ignore[union-attr]
    region = ulist.operands[0]
    assert (region.span.start, region.span.end) == (0, 11)
    assert isinstance(region.pieces[0], nodes.Hole)


# Capture forms (T6.8): `(result …)`, `(job …)`, `(capture …)`; the streams
# are shown when they are not the form's default (`$(`: out; `![`, `!(`: none).
FORM_TABLE = [
    ("![make]", "(module (result (ulist:result (pipe (cmd make)))))"),
    ("![make -j8 |-oe]", "(module (result err+out (ulist:result (pipe (cmd make -j8)))))"),
    ("![make |-o]", "(module (result out (ulist:result (pipe (cmd make)))))"),
    ("![make |-e]", "(module (result err (ulist:result (pipe (cmd make)))))"),
    ("x = ![[ -f x ]]",
     '(module "x = " (result (ulist:result (pipe (cmd [ -f x ])))))'),
    ("![ls *.[ch]]", "(module (result (ulist:result (pipe (cmd ls *.[ch])))))"),
    ("x = ![a && b]",
     '(module "x = " (result (ulist:result (and (pipe (cmd a)) (pipe (cmd b))))))'),
    ("!(make)", "(module (job (pipe (cmd make))))"),
    ("!(pytest |-E)", "(module (job out (pipe (cmd pytest))))"),
    ("$(echo a |-o)",
     "(module (ulist (pipe (cmd (word (capture (ulist:capture (pipe (cmd echo a)))))))))"),
    ("$(ls |-eoo)",
     "(module (ulist (pipe (cmd (word (capture err+out (ulist:capture (pipe (cmd ls)))))))))"),
    ("![true |-O]", "(module (result (ulist:result (pipe (cmd true)))))"),
    ("!(true |-oe)", "(module (job (pipe (cmd true))))"),
    ("j = !(make -j8)", '(module "j = " (job (pipe (cmd make -j8))))'),
    ("j = !(make -j8 |-OE)", '(module "j = " (job none (pipe (cmd make -j8))))'),
    ("!(a | b)", "(module (job (pipe (cmd a) (cmd b))))"),
    ("!(a > f)", "(module (job (pipe (cmd a (redir 1 > f)))))"),
    ("$(make |-e)",
     "(module (ulist (pipe (cmd (word (capture err+out (ulist:capture (pipe (cmd make)))))))))"),
    ("$(make |-eO)",
     "(module (ulist (pipe (cmd (word (capture err (ulist:capture (pipe (cmd make)))))))))"),
    ("echo $(make |-e)",
     "(module (ulist (pipe (cmd echo (word (capture err+out (ulist:capture (pipe (cmd make)))))))))"),
    ('echo "$(make |-e)"',
     '(module (ulist (pipe (cmd echo (word dq(capture err+out (ulist:capture (pipe (cmd make)))))))))'),
    ("$(ls |-eE)", "(module (ulist (pipe (cmd (word (capture (ulist:capture (pipe (cmd ls)))))))))"),
    ("![make |-e].err",
     '(module (result err (ulist:result (pipe (cmd make)))) ".err")'),
    ("x = $(\nls)", '(module "x = " (capture (ulist:capture (pipe (cmd ls)))))'),
    ("x = $(ls |-e\n)", '(module "x = " (capture err+out (ulist:capture (pipe (cmd ls)))))'),
    ("x = $(ls | -e )", '(module "x = " (capture err+out (ulist:capture (pipe (cmd ls)))))'),
    ("x = $(ls |-e # c\n)", '(module "x = " (capture err+out (ulist:capture (pipe (cmd ls)))))'),
    ("x = $(a && b |-e)",
     '(module "x = " (capture err+out (ulist:capture (and (pipe (cmd a)) (pipe (cmd b))))))'),
    ("x = $(a; b |-e)",
     '(module "x = " (capture err+out (ulist:capture (pipe (cmd a))) (ulist:capture (pipe (cmd b)))))'),
    ("![a; b |-o]",
     "(module (result out (ulist:result (pipe (cmd a))) (ulist:result (pipe (cmd b)))))"),
    ("x = $(ls |$ cat |-e)",
     '(module "x = " (capture err+out (ulist:capture (pregion expr (pipe (cmd ls)) " " |$ (rhs (pipe (cmd cat))) " "))))'),
    ("x = $(ls |'-e')", """(module "x = " (capture (ulist:capture (pipe (cmd ls) (cmd (word '-e'))))))"""),
    ("x = $(ls |-1)", '(module "x = " (capture (ulist:capture (pipe (cmd ls) (cmd -1)))))'),
    ("x = $(ls |-e.x)", '(module "x = " (capture (ulist:capture (pipe (cmd ls) (cmd -e.x)))))'),
    ("x = $(- ls)", '(module "x = " (capture (ulist:capture (pipe (cmd - ls)))))'),
    ("x = $(-1)", '(module "x = " (capture (ulist:capture (pipe (cmd -1)))))'),
    ("if $ a: ![b]", '(module "if " (ulist:open (pipe (cmd a))) ": " (result (ulist:result (pipe (cmd b)))))'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), FORM_TABLE)
def test_capture_forms(text: str, expected: str) -> None:
    assert sexpr(parse(SourceFile("t", text))) == expected


NOT_A_WORD_HINT = (
    "a Result is not an argument; run it as a statement, or `$(…)` for the output"
)
ARITH = "`$((…))` is bash's arithmetic"
ARITH_HINT = (
    "write arithmetic as `@(n + 1)`; a subshell in `$(` needs a space: `$( (…) )`"
)

QUALIFIER_HINT = (
    "the glob qualifiers are `N D . / @ * F n ^ -`; to keep the parentheses, "
    "quote them or use `$(…)` or `@(…)`"
)
FORM_ERRORS = [
    ("x = ![a && @ f()]", "`![…]` must end in a command, not Python code",
     "move the Python part out of `![…]`, or use `if …:`", (13, 16)),
    ("x = $(a && @ f(1) )", "`$(…)` must end in a command, not Python code",
     "move the Python part out of `$(…)`, or use `if …:`", (13, 18)),
    ("x = $(a || @ f())", "`$(…)` must end in a command, not Python code",
     "move the Python part out of `$(…)`, or use `if …:`", (13, 16)),
    ("$(ls |-O)", "`$(…)` would capture nothing", None, (5, 8)),
    ("$(ls |-x)", "unknown capture flag `x`",
     "flags are `o` and `e` (add a stream), `O` and `E` (remove it)", (7, 8)),
    ("![ls |-x]", "unknown capture flag `x`",
     "flags are `o` and `e` (add a stream), `O` and `E` (remove it)", (7, 8)),
    ("!(ls |-OX)", "unknown capture flag `X`",
     "flags are `o` and `e` (add a stream), `O` and `E` (remove it)", (8, 9)),
    # flags where none can be
    ("$(a |-e b)", "capture flags end the form",
     "move it before the `)`; quote a command named `-e`: `| '-e'`", (4, 7)),
    ("![a |-oe b]", "capture flags end the form",
     "move it before the `]`; quote a command named `-oe`: `| '-oe'`", (4, 8)),
    ("$(a |-e; b)", "capture flags end the form",
     "move it before the `)`; quote a command named `-e`: `| '-e'`", (4, 7)),
    ("ls |-e", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (3, 6)),
    ("$ ls |-e", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (5, 8)),
    ("( ls |-e )", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (5, 8)),
    ("${ ls |-e }", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (6, 9)),
    ("{ ls |-e }", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (5, 8)),
    ("@ x |$ cat |-e", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (11, 14)),
    ("x = $( ( ls |-e ) )", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-e`: `| '-e'`", (12, 15)),
    ("$(|-e)", "missing command", None, (0, 6)),
    ("!(a && b)", "`!(…)` holds one pipeline of commands",
     "`( a && b ) &` runs it as a job, `![…]` runs it and waits", (2, 8)),
    ("!((a; b))", "`!(…)` holds one pipeline of commands",
     "`(a; b) &` runs it as a job, `![…]` runs it and waits", (2, 8)),
    ("!(! a)", "`!(…)` holds one pipeline of commands",
     "`( ! a ) &` runs it as a job, `![…]` runs it and waits", (2, 5)),
    ("!(a; b)", "`!(…)` holds one pipeline", "use `![…]`, a subshell or a group", (5, 6)),
    ("!(ls |> len)", "`!(…)` must end in a command, not Python code",
     "write `!(ls) |> len`", (2, 11)),
    ("![ls |> len]", "`![…]` must end in a command, not Python code",
     "write `![ls] |> len`", (2, 11)),
    ("$(ls |> len)", "`$(…)` must end in a command, not Python code",
     "write `$(ls) |> len`", (2, 11)),
    ("![make &]", "`&` is not allowed inside `![…]`", "use `!(p)` for a job you keep", (7, 8)),
    ("$[sleep 1 &]", "`&` is not allowed inside `$[…]`", "use `!(p)` for a job you keep", (10, 11)),
    ("$[ls |-o]", "capture flags only end `$(…)`, `![…]` or `!(…)`",
     "quote a command named `-o`: `| '-o'`", (5, 8)),
    ("$[ls |> len]", "`$[…]` must end in a command, not Python code",
     "write `$[ls] |> len`", (2, 11)),
    ("x = $[ls", "unclosed `$[`", None, (4, 6)),
    ("x = $[]", "missing command", None, (4, 7)),
    ("!(make &)", "`&` is not allowed inside `!(…)`", "use `!(p)` for a job you keep", (7, 8)),
    ("$(make &)", "`&` is not allowed inside `$(…)`", "use `!(p)` for a job you keep", (7, 8)),
    ("echo ![ls]", "`![…]` and `!(…)` are not words",
     "a Result or a Job is not an argument; use `$(…)` for the output", (5, 7)),
    ("echo !(ls)", "`![…]` and `!(…)` are not words",
     "a Result or a Job is not an argument; use `$(…)` for the output", (5, 7)),
    ("ls >", "`>` needs a target", None, (3, 4)),
    # xonsh's forms
    ("echo $((1+2))", ARITH, ARITH_HINT, (5, 8)),
    ("echo $(( 1 + 2 ))", ARITH, ARITH_HINT, (5, 8)),
    ("echo $((cd d && ls))", ARITH, ARITH_HINT, (5, 8)),
    ('echo "$((1+2))"', ARITH, ARITH_HINT, (6, 9)),
    ("echo $[ls]", "`$[…]` is not a word", NOT_A_WORD_HINT, (5, 7)),
    ("ls && $[ls]", "`$[…]` is not a word", NOT_A_WORD_HINT, (6, 8)),
    ("echo @$(echo a b)", "`@$(…)` is xonsh's form",
     "write `@($(cmd).split())` (splitting is not in the language yet)", (5, 8)),
    ("$FOO=1 env", "`$NAME=value` before a command is xonsh's form",
     "write `FOO=value cmd`, without the `$`", (0, 5)),
    ("A=1 $FOO=1 env", "`$NAME=value` before a command is xonsh's form",
     "write `FOO=value cmd`, without the `$`", (4, 9)),
    ("echo a | $FOO=1 cat", "`$NAME=value` before a command is xonsh's form",
     "write `FOO=value cmd`, without the `$`", (9, 14)),
    ("echo e> f", "`e>` is xonsh's form", "write `2>`", (5, 7)),
    ("echo err> f", "`err>` is xonsh's form", "write `2>`", (5, 9)),
    ("echo o> f", "`o>` is xonsh's form", "write `>`", (5, 7)),
    ("echo out>f", "`out>` is xonsh's form", "write `>`", (5, 9)),
    ("echo a> f", "`a>` is xonsh's form", "write `&>`", (5, 7)),
    ("echo all> f", "`all>` is xonsh's form", "write `&>`", (5, 9)),
    ("echo e>> f", "`e>>` is xonsh's form", "write `2>>`", (5, 8)),
    ("echo o>>f", "`o>>` is xonsh's form", "write `>>`", (5, 8)),
    ("echo a>> f", "`a>>` is xonsh's form", "write `&>>`", (5, 8)),
    ("echo e>o", "`e>o` is xonsh's form", "write `2>&1`", (5, 8)),
    ("echo err>out", "`err>out` is xonsh's form", "write `2>&1`", (5, 12)),
    ("echo e>&o", "`e>&o` is xonsh's form", "write `2>&1`", (5, 9)),
    ("echo o>e", "`o>e` is xonsh's form", "write `1>&2`", (5, 8)),
    ("echo out>err", "`out>err` is xonsh's form", "write `1>&2`", (5, 12)),
    ("echo o>&e", "`o>&e` is xonsh's form", "write `1>&2`", (5, 9)),
    ("echo f(a b)", "`(` inside a word", "quote it, or use `$(…)` or `@(…)`", (6, 7)),
    ("echo (N)", "`(` inside a word", "quote it, or use `$(…)` or `@(…)`", (5, 6)),
    ("echo a(N)b", "`(` inside a word", "quote it, or use `$(…)` or `@(…)`", (6, 7)),
    ("echo *(.)(N)", "`(` inside a word", "quote it, or use `$(…)` or `@(…)`", (6, 7)),
    ("echo ?(ls)", "`l` is not a glob qualifier", QUALIFIER_HINT, (6, 10)),
    ("echo *(,)", "`,` is not a glob qualifier", QUALIFIER_HINT, (6, 9)),
    ("echo *(o)", "`o` is not a glob qualifier", QUALIFIER_HINT, (6, 9)),
    ("echo *(e:'x':)", "`(` inside a word", "quote it, or use `$(…)` or `@(…)`", (6, 7)),
    ("echo *(.|/)", "`(a|b)` in a word: not implemented yet", "for alternatives, use braces: `*.{py,md}`", (6, 11)),
    ("x = ![ls", "unclosed `![`", None, (4, 6)),
    ("x = !(ls", "unclosed `!(`", None, (4, 6)),
    ("x = !()", "missing command", None, (4, 7)),
    ("x = ![ls )", "unexpected `)`", "`![…]` ends at `]`", (9, 10)),
    ("x = f(![a )])", "unexpected `)`", "`![…]` ends at `]`", (10, 11)),
    ("x = f(![a | b )])", "unexpected `)`", "`![…]` ends at `]`", (14, 15)),
    ("x = f(![a && b )])", "unexpected `)`", "`![…]` ends at `]`", (15, 16)),
    ("x = f(![a; b )])", "unexpected `)`", "`![…]` ends at `]`", (13, 14)),
    ("x = (![a )])", "unexpected `)`", "`![…]` ends at `]`", (9, 10)),
    ("x = ![a )]", "unexpected `)`", "`![…]` ends at `]`", (8, 9)),
    ("x = [![a )]]", "unexpected `)`", "`![…]` ends at `]`", (9, 10)),
    ("x = {1: ![a )]}", "unexpected `)`", "`![…]` ends at `]`", (12, 13)),
    ("![a )]", "unexpected `)`", "`![…]` ends at `]`", (4, 5)),
    ("x = f(![a\n)])", "unexpected `)`", "`![…]` ends at `]`", (10, 11)),
]  # fmt: skip


def test_a_subshell_in_a_capture_needs_a_space() -> None:
    assert p("echo $( (echo hi) )") == (
        "(module (ulist (pipe (cmd echo (word (capture (ulist:capture "
        "(pipe (subshell (ulist:compound (pipe (cmd echo hi))))))))))))"
    )


@pytest.mark.parametrize(("text", "message", "hint", "span"), FORM_ERRORS)
def test_capture_form_errors(
    text: str, message: str, hint: str | None, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert (diagnostic.message, diagnostic.hint) == (message, hint)
    assert (diagnostic.span.start, diagnostic.span.end) == span


# Background (T6.10): `(ulist& …)` is a list that starts in the background.
BACKGROUND_TABLE = [
    ("make &", "(module (ulist& (pipe (cmd make))))"),
    ("make -j8 &  # c", '(module (ulist& (pipe (cmd make -j8))) "  # c")'),
    ("a | b &", "(module (ulist& (pipe (cmd a) (cmd b))))"),
    ("a > f 2>&1 &", "(module (ulist& (pipe (cmd a (redir 1 > f) (redir 2 dup 1)))))"),
    ("$ make &", "(module (ulist& (pipe (cmd make))))"),
    ("a &; b", '(module (ulist& (pipe (cmd a))) "; " (ulist (pipe (cmd b))))'),
    ("a &\nb", '(module (ulist& (pipe (cmd a))) "\\n" (ulist (pipe (cmd b))))'),
    ("a; b &", '(module (ulist (pipe (cmd a))) "; " (ulist& (pipe (cmd b))))'),
    ("(a; b) &",
     "(module (ulist& (pipe (subshell (ulist:compound (pipe (cmd a))) (ulist:compound (pipe (cmd b)))))))"),
    ("{ a } > f &",
     "(module (ulist& (pipe (block (ulist:compound (pipe (cmd a))) (redir 1 > f)))))"),
    ("if $ a: $ b &",
     '(module "if " (ulist:open (pipe (cmd a))) ": " (ulist& (pipe (cmd b))))'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), BACKGROUND_TABLE)
def test_background(text: str, expected: str) -> None:
    assert sexpr(parse(SourceFile("t", text))) == expected


def test_a_background_list_spans_its_ampersand() -> None:
    module = parse(SourceFile("t", "make -j8 &"))
    ulist = module.body.pieces[0].node  # type: ignore[union-attr]
    assert ulist.background is True
    assert (ulist.span.start, ulist.span.end) == (0, 10)


BACKGROUND_ERRORS = [
    ("a && b &", "`&` can only follow one pipeline of commands, a subshell or a group", (7, 8)),
    ("a || b &", "`&` can only follow one pipeline of commands, a subshell or a group", (7, 8)),
    ("(a) && b &", "`&` can only follow one pipeline of commands, a subshell or a group", (9, 10)),
    ("! (a) &", "`&` can only follow one pipeline of commands, a subshell or a group", (6, 7)),
    ("a && @ f() &", "`&` can only follow one pipeline of commands, a subshell or a group", (11, 12)),
    ("ls |> len &", "`&` can only follow one pipeline of commands, a subshell or a group", (10, 11)),
    ("ls <| x &", "`&` can only follow one pipeline of commands, a subshell or a group", (8, 9)),
    ("x |$ cat &", "`&` can only follow one pipeline of commands, a subshell or a group", (9, 10)),
    ("! a &", "`&` can only follow one pipeline of commands, a subshell or a group", (4, 5)),
    ("& a", "missing command before `&`", (0, 1)),
    ("a; & b", "missing command before `&`", (3, 4)),
    ("x = 1 &", "`&` can only end a Unix pipeline", (6, 7)),
    ("!(a) &", "`&` can only end a Unix pipeline", (5, 6)),
    ("x = $(a &)", "`&` is not allowed inside `$(…)`", (8, 9)),
    ("x = ![a &]", "`&` is not allowed inside `![…]`", (8, 9)),
    ("x = !(a &)", "`&` is not allowed inside `!(…)`", (8, 9)),
    ("(a &)", "`&` is not allowed inside `(…)`", (3, 4)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "message", "span"), BACKGROUND_ERRORS)
def test_background_errors(text: str, message: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert diagnostic.message == message
    assert (diagnostic.span.start, diagnostic.span.end) == span


# (text, the job that the hint writes)
BACKGROUND_HINTS = [
    ("a && b &", "( a && b ) &"),
    ("(a) && b &", "( (a) && b ) &"),
    ("x |> len &", "( x |> len ) &"),
    ("!(a && b)", "( a && b ) &"),
    ("!( (a) )", "(a) &"),
    ("!((a) |\n b)", "( … ) &"),
]


@pytest.mark.parametrize(("text", "job"), BACKGROUND_HINTS)
def test_background_hints(text: str, job: str) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    hint = info.value.diagnostic.hint
    assert hint is not None and hint.startswith(f"`{job}` runs ")


# `@(X)` in words (T5.6): `(py …)` is the region, `dq` marks one inside "…".
SUBST_TABLE = [
    ('git commit -m @(f"wip {n}")',
     '(module (ulist (pipe (cmd git commit -m (word (py "f\\"wip {n}\\""))))))'),
    ('echo "Hello $USER, you have @(len(todo)) items"',
     '(module (ulist (pipe (cmd echo (word "Hello " dq$USER ", you have " dq(py "len(todo)") " items")))))'),
    ("@(build) clean", '(module (ulist (pipe (cmd (word (py "build")) clean))))'),
    ("wc -l @(f)", '(module (ulist (pipe (cmd wc -l (word (py "f"))))))'),
    ("echo @(names).txt", '(module (ulist (pipe (cmd echo (word (py "names") .txt)))))'),
    ("echo @($HOME)", '(module (ulist (pipe (cmd echo (word (py $HOME))))))'),
    ("echo @(\n  x)", '(module (ulist (pipe (cmd echo (word (py "\\n  x"))))))'),
    ("echo @(f(a, (b, c)))", '(module (ulist (pipe (cmd echo (word (py "f(a, (b, c))"))))))'),
    ("echo a@(x)b", '(module (ulist (pipe (cmd echo (word a (py "x") b)))))'),
    ("$ @(x)", '(module (ulist (pipe (cmd (word (py "x"))))))'),
    ("@(x) | cat", '(module (ulist (pipe (cmd (word (py "x"))) (cmd cat))))'),
    ("@(x) -v", '(module (ulist (pipe (cmd (word (py "x")) -v))))'),
    ("@(x) > f", '(module (ulist (pipe (cmd (word (py "x")) (redir 1 > f)))))'),
    ("echo @(f'{x}') @(  y  )", '(module (ulist (pipe (cmd echo (word (py "f\'{x}\'")) (word (py "  y  "))))))'),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "expected"), PYTHON_TABLE + OPEN_TABLE + LIST_TABLE + SUBST_TABLE
)
def test_python_text(text: str, expected: str) -> None:
    assert p(text) == expected


def test_a_file_default_of_p_is_the_default_of_the_module() -> None:
    assert parse(SourceFile("t", "@@\nx = 1")).default is Mode.P
    assert parse(SourceFile("t", "x = 1")).default is Mode.U


def test_the_default_p_makes_statements_python() -> None:
    module = parse(SourceFile("t", "ls"), default=Mode.P)
    assert sexpr(module) == '(module "ls")'


def test_holes_and_text_cover_the_source() -> None:
    """Text pieces and hole spans, in order, rebuild the source but for `@ `."""
    text = "if x:\n    @ y = f($A, $?)  # c\n    $ ls | wc\n"
    module = parse(SourceFile("t", text))
    rebuilt = "".join(
        text[piece.span.start : piece.span.end] for piece in module.body.pieces
    )
    assert rebuilt == text.replace("@ ", "")
    texts = [p for p in module.body.pieces if isinstance(p, nodes.Text)]
    assert all(text[t.span.start : t.span.end] == t.text for t in texts)
    holes = [h for h in module.body.pieces if isinstance(h, nodes.Hole)]
    assert [(h.span.start, h.span.end) for h in holes] == [(18, 20), (22, 24), (35, 44)]


def test_unhandled_token_kind_is_unexpected_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = Token(Tok.FILE_DEFAULT_P, 3, 5, TokMode.U, True)
    stmt = Token(Tok.STMT_U, 0, 0, TokMode.U, True)
    word = Token(Tok.W_TEXT, 0, 2, TokMode.U, True)
    monkeypatch.setattr(
        parser_module, "scan", lambda *a, **k: ScanResult(tokens=[stmt, word, token])
    )
    with pytest.raises(XoxoSyntaxError, match=r"unexpected `\\x`"):
        parse(SourceFile("t", "ls \\x"))


def test_sexpr_falls_back_to_a_generic_rendering() -> None:

    @dataclasses.dataclass
    class Other:
        span: Span
        name: str

    assert sexpr(Other(Span(0, 2), "x")) == '(Other name="x")'
    assert sexpr(Word(Span(0, 2), (Lit(Span(0, 2), "ls", False, False),))) == "ls"


def cmd(*items: str) -> str:
    return f"(module (ulist (pipe (cmd {' '.join(items)}))))"


# Words (T3.5). Bare text is shown as is, quoted text as 'x', text inside "…" as "x",
# and `dq` marks a substitution inside "…".
WORDS = [
    ("echo 'a b' \"c $X d\" e\\ f", cmd("echo", "(word 'a b')", '(word "c " dq$X " d")', "(word e ' ' f)")),
    ("rg '\\bfoo\\b' src", cmd("rg", "(word '\\\\bfoo\\\\b')", "src")),
    ('echo "x\\"y" "a\\qb"', cmd("echo", '(word "x\\"y")', '(word "a\\\\qb")')),
    ("echo ${X:-d} $?", cmd("echo", "(word ${X:-d})", "(word $?)")),
    ("echo ${X:-} ${Y}", cmd("echo", "(word ${X:-})", "(word $Y)")),
    ("echo a\"b\"'c'", cmd("echo", "(word a \"b\" 'c')")),
    ("echo $X$Y x=$X", cmd("echo", "(word $X $Y)", "(word x= $X)")),
    ('echo "${HOME}/x $?"', cmd("echo", '(word dq$HOME "/x " dq$?)')),
    ('echo "a" "b"', cmd("echo", '(word "a")', '(word "b")')),
    ('echo "a""b"', cmd("echo", '(word "ab")')),  # alike neighbours merge
    ("echo 'a''b'", cmd("echo", "(word 'ab')")),
    ("echo a'b'c", cmd("echo", "(word a 'b' c)")),
    ('echo ""', cmd("echo", '(word "")')),  # an empty string is a word
    ("echo ''", cmd("echo", "(word '')")),
    ("echo ''''''", cmd("echo", "(word '')")),
    ("echo a''b", cmd("echo", "(word a '' b)")),
    ("echo '''a\nb'''", cmd("echo", "(word 'a\\nb')")),
    ('echo """a "b"\nc"""', cmd("echo", '(word "a \\"b\\"\\nc")')),
    ("echo 'a\nb'", cmd("echo", "(word 'a\\nb')")),
    ('echo "a\\\nb"', cmd("echo", '(word "ab")')),  # backslash-newline in "…"
    ('echo "\\$x \\@ \\\\"', cmd("echo", '(word "$x @ \\\\")')),
    ("echo \\$HOME \\* \\;", cmd("echo", "(word '$' HOME)", "(word '*')", "(word ';')")),
    ("echo a\\\\b", cmd("echo", "(word a '\\\\' b)")),
    ("echo a\\\nb", cmd("echo", "ab")),  # the M1 rule: a continuation joins the word
    ('echo a\\\n"b"', cmd("echo", '(word a "b")')),
    ("echo a \\\n b", cmd("echo", "a", "b")),
    ("echo user@host @ HEAD@{1} a@", cmd("echo", "user@host", "@", "HEAD@{1}", "a@")),
    ("echo a~ HEAD~3 x/~", cmd("echo", "a~", "HEAD~3", "x/~")),
    ("echo \"~ *\" '~ *' \\~ \\?", cmd("echo", '(word "~ *")', "(word '~ *')", "(word '~')", "(word '?')")),
    ('echo "a"~', cmd("echo", '(word "a" ~)')),
    ("EDITOR=vim git rebase", cmd("(set EDITOR vim)", "git", "rebase")),
    ('A=1 B="x y" cmd', cmd("(set A 1)", '(set B (word "x y"))', "cmd")),
    ("FOO= cmd", cmd("(set FOO (word))", "cmd")),
    ("A= B=1 cmd", cmd("(set A (word))", "(set B 1)", "cmd")),
    ("A=$X$Y cmd", cmd("(set A (word $X $Y))", "cmd")),
    ("A='' cmd", cmd("(set A (word ''))", "cmd")),
    ("A=b=c cmd", cmd("(set A b=c)", "cmd")),
    ('A="$X" cmd a=b', cmd("(set A (word dq$X))", "cmd", "a=b")),
    ("A=1 a | B=2 b", "(module (ulist (pipe (cmd (set A 1) a) (cmd (set B 2) b))))"),
    ("FOO=bar\\ baz cmd", cmd("(set FOO (word bar ' ' baz))", "cmd")),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), WORDS, ids=[w[0] for w in WORDS])
def test_words(text: str, expected: str) -> None:
    assert p(text) == expected


def only_command(text: str):  # type: ignore[no-untyped-def]
    module = parse(SourceFile("t", text))
    return module.body.pieces[0].node.operands[0].pieces[0].node.elements[0]  # type: ignore[union-attr]


def test_spans_of_words() -> None:
    command = only_command('A=b ls "a b" c\\ d')
    assert (command.span.start, command.span.end) == (0, 17)
    (assign,) = command.assigns
    assert (assign.span.start, assign.span.end, assign.value.span.end) == (0, 3, 3)
    quoted = command.words[1]
    assert (quoted.span.start, quoted.span.end) == (7, 12)
    assert (quoted.parts[0].span.start, quoted.parts[0].span.end) == (8, 11)
    escaped = command.words[2]
    assert [(q.span.start, q.span.end) for q in escaped.parts] == [
        (13, 14),
        (14, 16),
        (16, 17),
    ]
    assert [(q.quoted, q.in_dq) for q in escaped.parts] == [
        (False, False),
        (True, False),
        (False, False),
    ]


def test_an_empty_value_has_a_span_after_the_equals_sign() -> None:
    value = only_command("FOO= cmd").assigns[0].value
    assert (value.span.start, value.span.end, value.parts) == (4, 4, ())


# Redirections (T3.9): `(redir fd op target)`; a `dup` has the fd to merge into.
REDIRECTIONS = [
    ("cat < f", cmd("cat", "(redir 0 < f)")),
    ('cat <<< "a b"', cmd("cat", '(redir 0 <<< (word "a b"))')),
    ("ls > f", cmd("ls", "(redir 1 > f)")),
    ("ls >> f", cmd("ls", "(redir 1 >> f)")),
    ("ls &> f", cmd("ls", "(redir 1 &> f)")),
    ("ls &>> f", cmd("ls", "(redir 1 &>> f)")),
    ("ls 2> f", cmd("ls", "(redir 2 > f)")),
    ("ls 2>> f", cmd("ls", "(redir 2 >> f)")),
    ("ls 2>&1", cmd("ls", "(redir 2 dup 1)")),
    ("ls 1>&2", cmd("ls", "(redir 1 dup 2)")),
    ("ls >&2", cmd("ls", "(redir 1 dup 2)")),
    ("ls >f", cmd("ls", "(redir 1 > f)")),  # no space needed
    ("echo x>f", cmd("echo", "x", "(redir 1 > f)")),
    # not xonsh's named redirections: another word, quoted, spaced, an fd
    ("echo e >f", cmd("echo", "e", "(redir 1 > f)")),
    ("echo 'e'>f", cmd("echo", "(word 'e')", "(redir 1 > f)")),
    ("echo x2> f", cmd("echo", "x2", "(redir 1 > f)")),
    ("echo ae> f", cmd("echo", "ae", "(redir 1 > f)")),
    ("echo 2> f", cmd("echo", "(redir 2 > f)")),
    ("echo e>&2", cmd("echo", "e", "(redir 1 dup 2)")),  # a dup of a descriptor
    ("ls > $X/out", cmd("ls", "(redir 1 > (word $X /out))")),
    ("ls > '~/a b'", cmd("ls", "(redir 1 > (word '~/a b'))")),
    ("ls > *.log", cmd("ls", "(redir 1 > *.log)")),  # one target after expansion
    ("sort < f > g 2>> e", cmd("sort", "(redir 0 < f)", "(redir 1 > g)", "(redir 2 >> e)")),
    ("echo hi 2>&1 > f", cmd("echo", "hi", "(redir 2 dup 1)", "(redir 1 > f)")),  # as written
    ("> f echo hi", cmd("echo", "hi", "(redir 1 > f)")),  # before the command name
    ("A=1 sort < f", cmd("(set A 1)", "sort", "(redir 0 < f)")),
    ("ls 2>&1 | wc", "(module (ulist (pipe (cmd ls (redir 2 dup 1)) (cmd wc))))"),
    ("a < b | c > d", "(module (ulist (pipe (cmd a (redir 0 < b)) (cmd c (redir 1 > d)))))"),
    ("ls 2>/dev/null", cmd("ls", "(redir 2 > /dev/null)")),
]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "expected"), REDIRECTIONS, ids=[r[0] for r in REDIRECTIONS]
)
def test_redirections(text: str, expected: str) -> None:
    assert p(text) == expected


def test_spans_of_redirections() -> None:
    command = only_command("ls >> out 2>&1 < 'a b'")
    appended, dup, source = command.redirects
    assert [(r.span.start, r.span.end) for r in command.redirects] == [
        (3, 9),
        (10, 14),
        (15, 22),
    ]
    assert (appended.target.span.start, appended.target.span.end) == (6, 9)
    assert (dup.fd, dup.op, dup.target) == (2, "dup", 1)
    assert (command.span.start, command.span.end) == (0, 22)
    assert source.target.parts[0].text == "a b"


@pytest.mark.parametrize(
    ("text", "span"),
    [("ls >", (3, 4)), ("ls 2>", (3, 5)), ("ls &>", (3, 5)), ("ls > | wc", (3, 4))],
)
def test_a_redirection_without_a_target_is_an_error(
    text: str, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError, match="needs a target") as info:
        parse(SourceFile("t", text))
    assert (info.value.diagnostic.span.start, info.value.diagnostic.span.end) == span


def test_other_redirections_need_a_target() -> None:
    with pytest.raises(XoxoSyntaxError, match="`<` needs a target"):
        parse(SourceFile("t", "cat <"))
    with pytest.raises(XoxoSyntaxError, match="`>` needs a target"):
        parse(SourceFile("t", "ls > > f"))


# `|&` and `!` (T3.10): `|&` is shown between the commands, `!` after `pipe`.
PIPELINES = [
    ("make |& tee log", "(module (ulist (pipe (cmd make) |& (cmd tee log))))"),
    ("a | b |& c | d", "(module (ulist (pipe (cmd a) (cmd b) |& (cmd c) (cmd d))))"),
    ("a|&b", "(module (ulist (pipe (cmd a) |& (cmd b))))"),
    ("! grep -q x f", "(module (ulist (pipe ! (cmd grep -q x f))))"),
    ("! a | b", "(module (ulist (pipe ! (cmd a) (cmd b))))"),
    ("!  a |& b", "(module (ulist (pipe ! (cmd a) |& (cmd b))))"),
    ("! A=1 a > f", "(module (ulist (pipe ! (cmd (set A 1) a (redir 1 > f)))))"),
    ("a |&\n  b", "(module (ulist (pipe (cmd a) |& (cmd b))))"),  # a continued line
    (
        "!a",
        "(module (ulist (pipe (cmd !a))))",
    ),  # `!` is an operator before a space only
]


@pytest.mark.parametrize(("text", "expected"), PIPELINES, ids=[r[0] for r in PIPELINES])
def test_pipelines(text: str, expected: str) -> None:
    assert p(text) == expected


def test_pipeline_node_fields() -> None:
    module = parse(SourceFile("t", "ls; ! a |& b"))
    pipeline = module.body.pieces[-1].node.operands[0].pieces[0].node  # type: ignore[union-attr]
    assert (pipeline.bang, pipeline.joins) == (True, ("|&",))
    assert (pipeline.span.start, pipeline.span.end) == (4, 12)
    plain = (
        parse(SourceFile("t", "a | b")).body.pieces[0].node.operands[0].pieces[0].node
    )  # type: ignore[union-attr]
    assert (plain.bang, plain.joins) == (False, ("|",))


@pytest.mark.parametrize(
    ("text", "message", "span"),
    [
        ("!", "missing command after `!`", (0, 1)),
        ("! | a", "missing command after `!`", (0, 1)),
        ("a |& | b", "missing command after `|&`", (2, 4)),
        ("a |&", "missing command after `|&`", (2, 4)),
        ("a | ! b", "`!` can only start a pipeline", (4, 5)),
        ("A=1 ! b", "`!` can only start a pipeline", (4, 5)),
    ],
)
def test_pipeline_errors(text: str, message: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert diagnostic.message == message
    assert (diagnostic.span.start, diagnostic.span.end) == span


# One-line nested blocks (T9.5, T12.3): `(nest "indent")` and `(reindent "indent")`
# pieces of the module region
SP6, SP8, SP13, SP20 = (" " * n for n in (6, 8, 13, 20))
NESTED_TABLE = [
    ("if a: if b: x()", f'(module "if a:" (nest "{SP6}") "if b: x()")'),
    (
        "if a: if b: x()\nelse: y()",
        f'(module "if a:" (nest "{SP6}") "if b: x()\\nelse: y()")',
    ),
    (
        "if a: for x in y:\n          f(x)\nh()",
        f'(module "if a:" (nest "{SP6}") "for x in y:\\n          f(x)\\nh()")',
    ),
    (
        "with a: for x in y: if x: f()",
        f'(module "with a:" (nest "{SP8}") "for x in y:" (nest "{SP20}") "if x: f()")',
    ),
    ("if a: \\\n  if b: x()", '(module "if a:" (nest "  ") "if b: x()")'),
    # the statement after the colon is simple or U: no nest point
    ("if a: x()", '(module "if a: x()")'),
    ("for f in fs: $ rm f", f'(module "for f in fs: " {ls("rm", "f")})'),
    (
        "for f in fs: if f: $ rm f",
        f'(module "for f in fs:" (nest "{SP13}") "if f: " {ls("rm", "f")})',
    ),
    (
        "for f in fs: if f:\n                 $ rm f",
        f'(module "for f in fs:" (nest "{SP13}") "if f:\\n                 " '
        f'{ls("rm", "f")})',
    ),
    # a clause after a statement of its line: a nest point before its marker
    (
        "if a: if b: x() else: y()",
        f'(module "if a:" (nest "{SP6}") "if b: x()" (nest "{SP6}") "else: y()")',
    ),
    (
        "try: x() except E: y()",
        '(module "try: x()" (nest "") "except E: y()")',
    ),
    # a clause line of an `@ ` header is reindented to the header's
    ("@ if a: x()\n  else: y()", '(module "if a: x()\\n" (reindent "") "else: y()")'),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), NESTED_TABLE)
def test_nested_lines(text: str, expected: str) -> None:
    assert p(text) == expected


ORDER = "if a: x() else: y()\nelse: z()"


def test_the_error_that_starts_first_is_raised() -> None:
    """T10.0c: the parser's error of line 1, not the plan's of line 2."""
    with pytest.raises(XoxoSyntaxError, match="missing command"):
        p(f"> f\n{ORDER}")
    with pytest.raises(XoxoSyntaxError, match="has its `else` already"):
        p(f"{ORDER}\n> f")


def test_the_first_nesting_diagnostic_is_an_error() -> None:
    with pytest.raises(XoxoSyntaxError, match="has its `else` already"):
        p("if a: x() else: y()\nelse: z()")


@pytest.mark.parametrize(
    "text",
    ["x = f(![a] )", "x = f($(a ))", "x = f(![ls @(g( 1 ))])"],
)
def test_a_paren_that_belongs_to_a_form_below_is_not_an_error(text: str) -> None:
    parse(SourceFile("t", text))


@pytest.mark.parametrize("text", ["x = f(![a )])", "x = f(![a | b )])", "x = (![a )])"])
def test_a_stray_paren_in_a_capture_is_one_diagnostic(text: str) -> None:
    errors = [t for t in scan(SourceFile("t", text)).tokens if t.kind is Tok.ERROR]
    assert len(errors) == 1


# regions_in: (source, the text of the regions directly under the first hole)
REGIONS = [
    ("ls -l", ["ls -l"]),
    ("make && echo ok", ["make", "echo ok"]),
    ("make && @ notify(1)", ["make", "notify(1)"]),
    ("echo @(a) @(b)", ["echo @(a) @(b)"]),
    ("x = $(echo)", ["echo"]),
    ("x = $HOME", []),
]


@pytest.mark.parametrize(("src", "expected"), REGIONS)
def test_regions_in(src: str, expected: list[str]) -> None:
    module = parse(SourceFile("t", src))
    hole = next(p for p in module.body.pieces if isinstance(p, Hole))
    regions = regions_in(hole.node)
    assert [src[r.span.start : r.span.end] for r in regions] == expected


# --- Python statements in a body (decision 208) ---------------------------

X = '(pregion module "x = 2; " (ulist (pipe (cmd echo a))) " ")'

BODY_TABLE = [
    # each form: an assignment and a list
    ("( x = 2; echo a )", f"(module (ulist (pipe (subshell {X}))))"),
    ("{ x = 2; echo a }", f"(module (ulist (pipe (block {X}))))"),
    ("$( x = 2; echo a )", f"(module (ulist (pipe (cmd (word (capture {X}))))))"),
    ("${ x = 2; echo a }", f"(module (ulist (pipe (cmd (word (capture-here {X}))))))"),
    ("a <( x = 2; echo a )", f"(module (ulist (pipe (cmd a (word (procsub {X}))))))"),
    ("![ x = 2; echo a ]", f"(module (result {X}))"),
    ("$[ x = 2; echo a ]", f"(module (uncaptured {X}))"),
    # a call, a one-line `for` and what is in its block
    ("( f(x) )", '(module (ulist (pipe (subshell (pregion module "f(x) ")))))'),
    (
        "( for f in x: $ echo @(f); echo a )",
        '(module (ulist (pipe (subshell (pregion module "for f in x: " (ulist (pipe '
        '(cmd echo (word (py "f"))))) "; " (ulist (pipe (cmd echo a))) " ")))))',
    ),
    # after `;`: Python without `@ ` ends there; `@ ` and `$ ` carry over
    (
        "( x = 2; locale )",
        '(module (ulist (pipe (subshell (pregion module "x = 2; " (ulist (pipe '
        '(cmd locale))) " ")))))',
    ),
    (
        '( echo a; @ x = "bc"; y, z = x; print(z) )',
        '(module (ulist (pipe (subshell (pregion module (ulist (pipe (cmd echo a))) '
        '"; " "x = \\"bc\\"; y, z = x; print(z) ")))))',
    ),
    (
        "( @ x = 1; $ echo a; echo b )",
        '(module (ulist (pipe (subshell (pregion module "x = 1; " (ulist (pipe (cmd '
        'echo a))) "; " (ulist (pipe (cmd echo b))) " ")))))',
    ),
    (
        "{ $ echo a; for f in fs: g(f); h(f) }",
        '(module (ulist (pipe (block (pregion module (ulist (pipe (cmd echo a))) '
        '";" (nest "") "for f in fs: g(f); h(f) ")))))',
    ),
    # a multi-line block: the region is dedented to the base
    (
        "{\n    for f in x:\n        f.go()\n    echo a\n} > log",
        '(module (ulist (pipe (block (pregion module "for f in x:\\n" '
        '(reindent "    ") "f.go()\\n" (reindent "") (ulist (pipe (cmd echo a))) '
        '"\\n") (redir 1 > log)))))',
    ),
    # a comment, a `;` after Python
    (
        "(\n  # c\n  x = 1  # d\n)",
        '(module (ulist (pipe (subshell (pregion module "x = 1  # d\\n")))))',
    ),
    ("( x = 1; )", '(module (ulist (pipe (subshell (pregion module "x = 1; ")))))'),
    # a body in a body: the outer one holds no Python of its own
    (
        "( $( x = 2; echo a ) )",
        "(module (ulist (pipe (subshell (ulist:compound (pipe (cmd (word (capture "
        f"{X})))))))))",
    ),
    (
        "( x = 2; ( a ) )",
        '(module (ulist (pipe (subshell (pregion module "x = 2; " (ulist (pipe (subshell '
        '(ulist:compound (pipe (cmd a)))))) " ")))))',
    ),
    # a form in Python text
    ("f($( x = 1 ))", '(module "f(" (capture (pregion module "x = 1 ")) ")")'),
    # the flags of the form, after its last statement
    (
        "$( x = 2; echo a |-e )",
        "(module (ulist (pipe (cmd (word (capture err+out (pregion module "
        '"x = 2; " (ulist (pipe (cmd echo a))) " ")))))))',
    ),
    (
        "$( x = 2\n|-e )",
        "(module (ulist (pipe (cmd (word (capture err+out (pregion module "
        '"x = 2\\n")))))))',
    ),
]  # fmt: skip


@pytest.mark.parametrize(("text", "expected"), BODY_TABLE)
def test_statements_in_a_body(text: str, expected: str) -> None:
    assert p(text) == expected


# A body of lists alone keeps its lists, whatever its lines look like.
LIST_BODIES = [
    "( a\n\n  b\n)",
    "( a;\n  b )",
    "(\n  # c\n  a\n  # d\n)",
    "$(\n    a\n    b\n|-e)",
    "( $ a; $ b )",
    "( a\n$ b\n)",
]


@pytest.mark.parametrize("text", LIST_BODIES)
def test_a_body_of_lists_has_no_region(text: str) -> None:
    (hole,) = parse(SourceFile("t", text)).body.pieces[:1]
    assert isinstance(hole, Hole)
    assert "pregion" not in sexpr(hole.node)


def bodies(node: object) -> list[nodes.Body]:
    """Every ``Body`` in ``node``, outer first."""
    found = [node] if isinstance(node, nodes.Body) else []
    if isinstance(node, tuple):
        return [b for item in node for b in bodies(item)]
    if dataclasses.is_dataclass(node):
        for field in dataclasses.fields(node):
            found += bodies(getattr(node, field.name))
    return found


def test_the_body_of_a_subshell_with_python_statements() -> None:
    module = parse(SourceFile("t", "( x = 2; echo a )"))
    (body,) = bodies(module)
    assert body.lists == ()
    assert body.region is not None
    assert body.region.kind == "module"
    assert regions_in(body) == [body.region]
    assert body.span == Span(1, 16)


# The region of a body parses on its own: dedented, its nest points laid out.
REGIONS = [
    "( x = 1\n  y = 2\n)",
    "{\n    for f in x:\n        g(f)\n    a\n}",
    "( if a:\n      b()\n  else:\n      c()\n)",
    "( if a: x = 1\n  else: y = 2 )",
    "( if a: for f in x: g()\n  else: h() )",
    "( x = 1; for f in y: g() )",
    "x = $(for f in y:\n          g(f))",
    "(\n\tif a:\n\t\tg()\n)",
    '( x = """\na\n"""\n  y = 1\n)',
    "(\n    f(a,\n b)\n    y = 1\n)",
    "(\n  @d\n  def f():\n      return 1\n)",
    "if a:\n    z = $(\n        x = 1\n        y = 2\n    )\n",
]


@pytest.mark.parametrize("text", REGIONS)
def test_the_region_of_a_body_parses_on_its_own(text: str) -> None:
    found = [b.region for b in bodies(parse(SourceFile("t", text))) if b.region]
    assert found
    for region in found:
        ast.parse(rewrite(region, itertools.count()).text)


BODY_ERRORS = [
    ("( x = 1\n y = 2\nz )", "this line is left of the first line of the body", (15, 16)),
    ("( x = 1; ; y )", "empty statement", (9, 10)),
    ("( ; x = 1 )", "empty statement", (2, 3)),
    ("( x = 1\n  ; y = 2 )", "empty statement", (10, 11)),
    ("( a\n ; b )", "empty statement", (5, 6)),
    ("( x = 1 & )", "`&` can only end a Unix pipeline", (8, 9)),
    ("( x = 1 && b )", "`&&` is only valid in a Unix list", (8, 10)),
    ("( x = 1; a & )", "`&` is not allowed inside `(…)`", (11, 12)),
    ("( x = 1; a |-e )", "capture flags only end `$(…)`, `![…]` or `!(…)`", (11, 14)),
    ("$[ x = 1\n|-e ]", "capture flags only end `$(…)`, `![…]` or `!(…)`", (9, 12)),
    ("![ x = 1; a |-e && b ]", "capture flags end the form", (12, 15)),
    ("( x = 1", "unclosed `(`", (0, 1)),
    ("( x = 1 ) y", "a subshell takes redirections, not arguments", (10, 11)),
]  # fmt: skip


@pytest.mark.parametrize(("text", "message", "span"), BODY_ERRORS)
def test_errors_in_a_body(text: str, message: str, span: tuple[int, int]) -> None:
    with pytest.raises(XoxoSyntaxError) as caught:
        parse(SourceFile("t", text))
    diagnostic = caught.value.diagnostic
    assert (diagnostic.message, diagnostic.span) == (message, Span(*span))


# A `(` in the first word, or blanks around the `=`: Python's (decision 209).
PYTHON_ASSIGNMENTS = ["x = 3", "x=int(3)", "x=(1, 2)", "@ x=3"]


@pytest.mark.parametrize("text", PYTHON_ASSIGNMENTS)
def test_a_python_assignment_is_no_assigns(text: str) -> None:
    assert "assigns" not in p(text)


def test_a_word_with_plus_equals_is_a_command() -> None:
    assert p("x+=3") == f"(module {ls('x+=3')})"


KEYWORD_ASSIGNMENTS = [
    ("def=3", "def", (0, 5)),
    ("true && None=1", "None", (8, 14)),
    ("A=1 class=2", "class", (4, 11)),
]


@pytest.mark.parametrize(("text", "name", "span"), KEYWORD_ASSIGNMENTS)
def test_a_keyword_cannot_be_assigned(
    text: str, name: str, span: tuple[int, int]
) -> None:
    with pytest.raises(XoxoSyntaxError) as info:
        parse(SourceFile("t", text))
    diagnostic = info.value.diagnostic
    assert diagnostic.message == f"`{name}` is a Python keyword: it cannot be assigned"
    assert diagnostic.hint == f"`${name} = …` sets the environment variable"
    assert diagnostic.span == Span(*span)

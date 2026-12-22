"""Insertion and quoting: tables, and the round trip through the compiler."""

import ast
import string
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from tests.fakes import FakeBackend, namespace_for
from xoxo.compiler import compile_xoxo
from xoxo.completion.analyze import analyze
from xoxo.completion.contexts import CmdArg
from xoxo.completion.quoting import insertion
from xoxo.completion.results import Candidate, Kind
from xoxo.runtime import Session
from xoxo.runtime.types import Command
from xoxo.syntax import SourceFile, scan
from xoxo.syntax.tokens import QuoteFrame

CURSOR = "¦"


def apply(text: str, cand: Candidate) -> str:
    """The buffer after inserting ``cand`` at the cursor of ``text``."""
    cursor = text.index(CURSOR)
    buffer = text.replace(CURSOR, "")
    ctx = analyze(buffer, cursor)
    inserted, start = insertion(cand, ctx)
    return buffer[:start] + inserted + buffer[cursor:]


def file(name: str, **kw: bool) -> Candidate:
    return Candidate(name, "file", **kw)


def dir_(name: str) -> Candidate:
    return Candidate(name, "dir")


def of(kind: Kind, name: str) -> Candidate:
    return Candidate(name, kind)


# (text with the cursor, candidate, buffer after the insertion)
ROWS = [
    # no quote: as is, or the shortest form that reads back as the name
    ("git ch¦", of("command", "checkout"), "git checkout "),
    ("ls fo¦", file("foo"), "ls foo "),
    ("ls fo¦", file("foo", nospace=True), "ls foo"),
    ("ls ¦", file("a b"), "ls 'a b' "),
    ("ls ¦", file("it's"), "ls it\\'s "),
    ("ls ¦", file("it's here"), "ls it\\'s\\ here "),
    ("ls ¦", file("a*"), "ls a\\* "),
    ("ls ¦", file("a*b?"), "ls 'a*b?' "),
    ("ls ¦", file("~x"), "ls \\~x "),
    ("ls ¦", file("x~"), "ls x~ "),
    ("ls ¦", file("#x"), "ls \\#x "),
    ("ls ¦", file("!"), "ls \\! "),
    ("ls ¦", file("a$b"), "ls a\\$b "),
    ("ls ¦", file("a@b"), "ls a@b "),
    ("ls ¦", file("a@(b"), "ls 'a@(b' "),
    ("ls ¦", file("a=b"), "ls a=b "),
    ("ls ¦", file("{a,b}"), "ls '{a,b}' "),
    ("ls ¦", file("a`b"), "ls 'a`b' "),
    ("ls ¦", file("a\nb"), "ls 'a\nb' "),
    ("ls ¦", file("it's\nx"), 'ls "it\'s\nx" '),
    ("ls ¦", file('say "hi" $x'), "ls 'say \"hi\" $x' "),
    # the name of a command is no assignment
    ("¦", of("command", "a=b"), "'a=b' "),
    ("¦", of("keyword", "if"), "if "),
    ("¦", of("command", "@x"), "\\@x "),
    ("¦", of("command", "import"), "'import' "),
    ("¦", of("command", "if:x"), "'if:x' "),
    ("¦", of("command", "import-im6"), "import-im6 "),
    ("ls | ¦", of("command", "True"), "ls | 'True' "),
    ("./a¦", file("a b"), "'./a b' "),
    ("~/bin/x¦", file("x y"), "~/'bin/x y' "),
    ("ls ¦", file("@x"), "ls \\@x "),  # `@x` would splice x
    ("ls ¦", file("="), "ls '=' "),
    ("ls ¦", file("=x"), "ls \\=x "),  # `=x` would be the path of the program x
    ("ls ¦", file("+="), "ls '+=' "),
    ("ls a ¦", file("="), "ls a = "),
    ("x=1 ¦", of("command", "a=b"), "x=1 'a=b' "),
    # a directory closes a quote that this insertion opened, no space; a typed one stays
    ("ls sr¦", dir_("src"), "ls src/"),
    ("ls ¦", dir_("my dir"), "ls 'my dir/'"),
    ("ls ¦", dir_("it's"), "ls it\\'s/"),
    ("ls sub/¦", dir_("my dir"), "ls 'sub/my dir/'"),
    ("ls sub/fo¦", file("foo"), "ls sub/foo "),
    ("ls my\\ dir/fo¦", file("foo"), "ls 'my dir/foo' "),
    # an open quote is kept, and closed with a space after a file
    ("ls 'my d¦", file("my dir"), "ls 'my dir' "),
    ("ls 'my d¦", dir_("my dir"), "ls 'my dir/"),
    ("ls 'my d¦", file("it's"), "ls 'it'\\''s' "),
    ("ls 'a/my d¦", file(["a", "my dir"][1]), "ls 'a/my dir' "),
    ('ls "my d¦', file('a"b$c\\d'), 'ls "a\\"b\\$c\\\\d" '),
    ('ls "my d¦', file("a@(b"), 'ls "a\\@(b" '),
    ('ls "my d¦', dir_("my dir"), 'ls "my dir/'),
    ("ls '''x¦", file("a'b''c"), "ls '''a'''\\''''b'''\\'\\''''c''' "),
    ('ls """x¦', file('a"""b'), 'ls """a\\"\\"\\"b""" '),
    ("ls 'x¦", file("y", nospace=True), "ls 'y"),
    ("ls ¦", file("a b", nospace=True), "ls 'a b'"),
    ("ls ~/Do¦", of("value", "~/Docs/"), "ls ~/Docs/ "),
    ("ls ~/Do¦", Candidate("~/Docs x/", "value", nospace=True), "ls ~/'Docs x/'"),
    # a tilde that is real stays, whatever follows
    ("ls ~/Do¦", file("Docs x"), "ls ~/'Docs x' "),
    ("ls ~/¦", dir_("a b"), "ls ~/'a b/'"),
    ("ls ~root/¦", file("x"), "ls ~root/x "),
    ("ls '~/Do¦", file("Docs"), "ls '~/Docs' "),
    ("ls \\~/¦", file("inside"), "ls \\~/inside "),
    ("ls '~'/¦", file("inside"), "ls \\~/inside "),
    # a word with a substitution is not written again
    ("ls $HOME/Do¦", file("Docs"), "ls $HOME/Docs "),
    ("ls $HOME/Do¦", file("Docs x"), "ls $HOME/'Docs x' "),
    ("ls $HOME/Do¦", dir_("Docs"), "ls $HOME/Docs/"),
    ("ls $HOME/my¦", dir_("my dir"), "ls $HOME/'my dir/'"),
    ("ls ${HOME}/a/Do¦", file("D"), "ls ${HOME}/a/D "),
    ('ls "$HOME/my d¦', file("my dir"), 'ls "$HOME/my dir" '),
    ('ls "$HOME/a b/d¦', file('my"dir'), 'ls "$HOME/a b/my\\"dir" '),
    ('ls $HOME/"my d¦', file("my dir"), 'ls $HOME/"my dir" '),
    ("ls $HOME/'it¦", file("it's"), "ls $HOME/'it'\\''s' "),
    # `--opt=value` and `a=b`: the option stays, the value is the path (T7.9)
    ("ls --prefix=/us¦", dir_("usr"), "ls --prefix=/usr/"),
    ("ls --prefix=~/¦", dir_("my dir"), "ls --prefix=~/'my dir/'"),
    ("ls --prefix=us¦", file("usr"), "ls --prefix=usr "),
    ("ls --prefix=¦", file("a b"), "ls '--prefix=a b' "),  # one word, quoted whole
    ("ls --prefix=~/Do¦", file("Docs"), "ls --prefix=~/Docs "),
    ("ls a=$HOME/Do¦", file("Docs"), "ls a=$HOME/Docs "),
    # the default of `${NAME:-…}` is a word of its own (T7.9)
    ("echo ${X:-/us¦", dir_("usr"), "echo ${X:-/usr/"),
    ("echo ${X:-¦", file("a"), "echo ${X:-a "),
    # other targets of a path
    ("ls > ou¦", file("out"), "ls > out "),
    ("ls > $HOME/ou¦", file("o ut"), "ls > $HOME/'o ut' "),
    ("A=fo¦", file("foo bar"), "A='foo bar' "),
    ("A=$HOME/¦ ls", file("x"), "A=$HOME/x  ls"),
    # names that are not paths replace the whole word
    ("git checkout ma¦", of("value", "main"), "git checkout main "),
    ("git checkout ma¦", of("value", "ma in"), "git checkout 'ma in' "),
    # variables, users, Python
    ("echo $HO¦", of("env", "HOME"), "echo $HOME"),
    ("echo ${HO¦", of("env", "HOME"), "echo ${HOME}"),
    ('echo "$HO¦', of("env", "HOME"), 'echo "$HOME'),
    ("ls ~ro¦", of("user", "root"), "ls ~root/"),
    ("x = os.pa¦", of("py", "path"), "x = os.path"),
    ("x = pri¦", of("py", "print"), "x = print"),
    # a Python string: its own escapes, never closed
    ('x = open("/et¦', dir_("etc"), 'x = open("/etc/'),
    # a brace alternative: only the alternative is written, no space or closer
    ("ls src/{co¦", of("dir", "common"), "ls src/{common/"),
    ("ls src/{common,ma¦", file("main.py"), "ls src/{common,main.py"),
    ("ls {src/co¦", of("dir", "common"), "ls {src/common/"),
    ("ls {a,a¦", file("a,b.txt"), "ls {a,'a,b.txt'"),
    ("ls {a,a¦", file("a,b'.txt"), 'ls {a,"a,b\'.txt"'),
    ("ls a/b{c,d¦", file("bdx"), "ls a/b{c,dx"),  # the head `b` is not written again
    ("ls a/b{c,d¦", of("dir", "bdx"), "ls a/b{c,dx/"),
    ("ls {a,~/D¦", of("dir", "Docs"), "ls {a,~/Docs/"),
    ("ls {~/D¦", of("dir", "Docs"), "ls {~/Docs/"),
    ("ls {a,{b¦", file("b{"), "ls {a,{b\\{"),
    ("ls $HOME/{Do¦", of("dir", "Docs"), "ls $HOME/{Docs/"),
    ("ls --include={src,te¦", file("test.py"), "ls --include={src,test.py"),
    ("ls {a,'b¦", of("dir", "b c"), "ls {a,'b c/"),
    ('x = open("/etc/pa¦', file("passwd"), 'x = open("/etc/passwd'),
    ("x = open('/tmp/x¦", file("it's"), "x = open('/tmp/it\\'s"),
    ('x = open("/tmp/x¦', file("it's"), "x = open(\"/tmp/it's"),
    ('x = open("/tmp/x¦', file('a"b\\c'), 'x = open("/tmp/a\\"b\\\\c'),
    ('x = open("x¦', file("a\nb\t\x7f\u0085"), 'x = open("a\\nb\\t\\x7f\\x85'),
    # in a g-string: no space after a file, and the quoting never uses its closer
    ('x = g"a.p¦', file("a.py"), 'x = g"a.py'),
    ('x = g"sr¦', of("dir", "src"), 'x = g"src/'),
    ('x = g"sp¦', file("sp ace.py"), "x = g\"'sp ace.py'"),
    ("x = g'sp¦", file("sp ace.py"), "x = g'sp\\ ace.py"),
    ("x = g'it¦", file("it's"), "x = g'it\\'s"),
    ("x = g'sp¦", file("sp a`b"), 'x = g\'"sp a`b"'),
    ("x = g'sr¦", of("dir", "my src"), "x = g'my\\ src/"),
]


@pytest.mark.parametrize(
    ("text", "cand", "expected"), ROWS, ids=[f"{r[0]}-{r[1].name}" for r in ROWS]
)
def test_insertion(text: str, cand: Candidate, expected: str) -> None:
    assert apply(text, cand) == expected


def test_nothing_has_no_insertion() -> None:
    ctx = analyze("# c", 3)
    with pytest.raises(ValueError, match="nothing to insert"):
        insertion(file("x"), ctx)


# --- the round trip --------------------------------------------------------------------

HOME = "/h"
ALPHABET = string.printable + "é€\u0085"
FRAGMENTS = [
    " ", "'", '"', "$", "$X", "${X}", "@(", "@", "(", ")", "*", "?", "[", "]", "{a,b}",
    "{", "}", "~", "#", "!", "=", "=~", "a=~", "\\", "\n", "`", ";", "&", "|", "<", ">", "-", "a",
]  # fmt: skip
names = st.one_of(
    st.text(
        alphabet=ALPHABET.replace("\x00", "").replace("/", ""), min_size=1, max_size=6
    ),
    st.lists(st.sampled_from(FRAGMENTS), min_size=1, max_size=5).map("".join),
)


class Recorder(FakeBackend):
    """Records the commands and touches no file (a redirect target need not exist)."""

    def _write_outputs(self, commands: Sequence[Command]) -> None:
        self.stdin_seen.append(None)


def run_command(text: str, monkeypatch: pytest.MonkeyPatch, cwd: Path) -> Command:
    """The one command that ``text`` runs, expanded over a fake session, in ``cwd``."""
    monkeypatch.chdir(cwd)
    backend = Recorder()
    backend.env.update({"HOME": HOME, "X": "x v"})
    session = Session(backend, {})
    try:
        code = compile_xoxo(SourceFile("<test>", text), interactive=True)
        exec(code, namespace_for(session))
    finally:
        session.close()
    (command,) = backend.started[0]
    return command


def close_quote(word: str, after: str) -> str:
    """``word`` followed by ``after``, with the quote that the word leaves open (a
    directory) closed between them."""
    open_quotes = [
        f.closer
        for f in scan(SourceFile("<test>", word)).stack
        if isinstance(f, QuoteFrame)
    ]
    return word + "".join(reversed(open_quotes)) + after


# (what is typed before the cursor, the directory it stands for)
TYPED = [
    ("", ""),
    ("'", ""),
    ('"', ""),
    ("'''", ""),
    ('"""', ""),
    ("sub/", "sub/"),
    ("'my dir/", "my dir/"),
    ('"my dir/', "my dir/"),
    ("my\\ dir/", "my dir/"),
    ("~/", HOME + "/"),
    ("\\~/", "~/"),
    ("'~'/", "~/"),
    ("$X/", "x v/"),
    ('"$X/', "x v/"),
    ("${X}/a/", "x v/a/"),
    ("$X/'", "x v/"),
]
# (text before the word, text after it, how to read the word back from the command)
PLACES = {
    "argument": ("ls ", "", lambda c: c.argv[1]),
    "redirection": ("ls > ", "", lambda c: str(c.redirects[0].target)),
    "assignment": ("A=", " ls", lambda c: c.env["A"]),
    "command": ("", "", lambda c: c.argv[0]),
    # the inner command runs first, so it is the one that the recorder keeps
    "capture": ("echo $(cat ", ")", lambda c: c.argv[1]),
}


@settings(max_examples=200, deadline=None)
@given(
    name=names,
    closer=st.sampled_from(["'", '"']),
    is_dir=st.booleans(),
)
def test_glob_words_round_trip(name: str, closer: str, is_dir: bool) -> None:
    """In `g"…"` and `g'…'` the inserted text never ends the g-string, and the word
    that it makes reads back as the name (the g-string itself is not run: a pattern
    would match files, not the name)."""
    assume("\n" not in name)  # a newline ends the line, and so the g-string
    # (a `'` with a backquote has no form in `g"…"`: the backquote needs a quote)
    assume(not (closer == '"' and "'" in name and "`" in name))
    text = "x = g" + closer
    ctx = analyze(text, len(text))
    kind: Kind = "dir" if is_dir else "file"
    inserted, start = insertion(Candidate(name, kind), ctx)
    buffer = text[:start] + inserted
    assert not buffer.endswith(" ") or name.endswith(" ")
    again = analyze(buffer, len(buffer))
    assert isinstance(again, CmdArg), buffer
    assert again.glob == closer, buffer
    assert again.word.value == name + ("/" if is_dir else ""), buffer


@settings(max_examples=300, deadline=None)
@given(
    name=names,
    typed=st.sampled_from(TYPED),
    place=st.sampled_from(sorted(PLACES)),
    is_dir=st.booleans(),
)
def test_words_round_trip(
    name: str,
    typed: tuple[str, str],
    place: str,
    is_dir: bool,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Insert a name in each place and quote context: compiling and expanding the
    result gives exactly the word that was meant."""
    quote_typed, directory = typed
    assume(place != "command" or not directory)  # commands are not paths
    before, after, read = PLACES[place]
    text = before + quote_typed
    ctx = analyze(text, len(text))
    kind: Kind = "dir" if is_dir else "file" if place != "command" else "command"
    inserted, start = insertion(Candidate(name, kind), ctx)
    finished = (text[:start] + inserted).removesuffix(" " if not is_dir else "\0")
    buffer = close_quote(finished, after)
    expected = directory + name + ("/" if kind == "dir" else "")
    if kind == "command":
        expected = name  # a command name is not a path
    with pytest.MonkeyPatch.context() as patch:
        command = run_command(buffer, patch, tmp_path_factory.mktemp("empty"))
    assert read(command) == expected, buffer


# (typed before the cursor, the start of every candidate, the words that the closed word
# expands to for a candidate): a candidate continues the last component of the path
BRACES: list[tuple[str, str, Callable[[str], list[str]]]] = [
    ("x{a,", "x", lambda cand: ["xa", cand]),
    ("{a,", "", lambda cand: ["a", cand]),
    ("x{a,b{c,", "xb", lambda cand: ["xa", "xbc", cand]),
    ("d/x{a,", "x", lambda cand: ["d/xa", "d/" + cand]),
    ("d/{x,e/", "", lambda cand: ["d/x", "d/e/" + cand]),
]


@settings(max_examples=300, deadline=None)
@given(name=names, typed=st.sampled_from(BRACES), is_dir=st.booleans())
def test_braces_round_trip(
    name: str,
    typed: tuple[str, str, Callable[[str], list[str]]],
    is_dir: bool,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """A name written in a brace alternative and closed with `}` expands to the words
    that the alternatives name."""
    before, start_of_name, words = typed
    text = "ls " + before
    ctx = analyze(text, len(text))
    cand = start_of_name + name
    inserted, start = insertion(Candidate(cand, "dir" if is_dir else "file"), ctx)
    buffer = close_quote(text[:start] + inserted, "}" * before.count("{"))
    with pytest.MonkeyPatch.context() as patch:
        command = run_command(buffer, patch, tmp_path_factory.mktemp("empty"))
    assert list(command.argv[1:]) == words(cand + ("/" if is_dir else "")), buffer


@settings(max_examples=300, deadline=None)
@given(name=names, quote=st.sampled_from(["'", '"']))
def test_python_strings_round_trip(name: str, quote: str) -> None:
    text = f"x = open({quote}/tmp/x"
    inserted, start = insertion(Candidate(name, "file"), analyze(text, len(text)))
    literal = (text[:start] + inserted)[len("x = open(") :]
    assert ast.literal_eval(literal + quote) == "/tmp/" + name


@pytest.mark.parametrize(
    ("value", "word"),
    [
        ("\\a", "\\\\a\\\\"),
        ("\\my dir\\x", "\\\\my\\ dir\\\\x\\\\"),
        ("\\(x)\\a$b", "\\\\\\(x\\)\\\\a\\$b\\\\"),
        ("\\~\\#c", "\\\\\\~\\\\\\#c\\\\"),
        ("\\.x\\_y", "\\\\.x\\\\_y\\\\"),
        ("\\a\\/", "\\\\a\\\\/"),  # the root: no final backslash
    ],
)
def test_ancestor_words_round_trip(value: str, word: str) -> None:
    """An ancestor path is written bare, each backslash escaped and one at the end,
    and read back as the same value."""
    inserted, start = insertion(
        Candidate(value, "ancestor", nospace=True), analyze("cd ", 3)
    )
    assert (inserted, start) == (word, 3)
    text = "cd " + inserted
    ctx = analyze(text, len(text))
    assert isinstance(ctx, CmdArg)
    assert ctx.prefix.removesuffix("\\") == value
    assert not ctx.quote

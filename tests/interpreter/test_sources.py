"""``SessionSources`` over a fake backend and over xonsh."""

import builtins
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from xonsh.built_ins import XSH

from tests.fakes import FakeBackend
from xoxo.interpreter.execute import run_source
from xoxo.interpreter.sources import SessionSources
from xoxo.runtime import Session
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.syntax import SourceFile


def fake_session() -> tuple[FakeBackend, Session]:
    backend = FakeBackend()
    backend.commands.update({"ls": "executable", "ll": "alias"})
    backend.env.update({"HOME": "/home/me", "N": 3})
    backend.env_docs["HOME"] = "The home directory."
    return backend, Session(backend, {"x": 1})


def test_the_sources_are_those_of_the_backend_and_the_namespace() -> None:
    _, session = fake_session()
    sources = SessionSources(session)
    assert dict(sources.commands()) == {"ls": "executable", "ll": "alias"}
    assert sorted(sources.env_names()) == ["HOME", "LAST_RETURN_CODE", "N"]
    assert sources.env_str("HOME") == "/home/me"
    assert sources.env_str("N") == "3"  # the string a child process sees
    assert sources.env_str("NOPE") is None
    assert sources.env_doc("HOME") == "The home directory."
    assert sources.env_doc("N") is None
    assert set(sources.namespace()) == {"x", "__builtins__", "__xoxo_n__"}
    assert sources.namespace()["x"] == 1


def test_programs_are_the_executables_of_path_aliased_or_not(
    xonsh_session: XonshBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("zzprog", "zzboth"):
        (tmp_path / name).write_text("#!/bin/sh\n")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setitem(xonsh_session.env, "PATH", [str(tmp_path)])
    XSH.aliases["zzboth"] = XSH.aliases["zzalias"] = ["echo"]
    try:
        sources = SessionSources(Session(xonsh_session, {}))
        found = {n for n in sources.programs() if n.startswith("zz")}
        assert found == {"zzprog", "zzboth"}
        assert sources.commands()["zzboth"] == "alias"
    finally:
        del XSH.aliases["zzboth"], XSH.aliases["zzalias"]


def test_child_env_is_what_a_child_process_sees() -> None:
    _, session = fake_session()
    assert SessionSources(session).child_env() == {
        "HOME": "/home/me",
        "N": "3",
        "LAST_RETURN_CODE": "0",
    }


def test_the_namespace_is_the_live_dict() -> None:
    _, session = fake_session()
    sources = SessionSources(session)
    session.namespace["y"] = 2
    assert sources.namespace()["y"] == 2


def test_cwd_follows_the_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, session = fake_session()
    monkeypatch.chdir(tmp_path)
    assert SessionSources(session).cwd() == os.getcwd()


def test_cwd_of_a_removed_directory_falls_back_to_pwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, session = fake_session()
    backend.env["PWD"] = "/was/here"
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    assert SessionSources(session).cwd() == "/was/here"


# --- env_is_sequence reads the type, not the value (T9.0a, P2) ------------------------


def test_an_env_value_with_a_recording_class_property_is_not_read() -> None:
    seen: list[str] = []

    class Recording:
        @property  # type: ignore[misc]
        def __class__(self) -> type:  # type: ignore[override]
            seen.append("__class__")
            return str

    backend, session = fake_session()
    backend.env["R"] = Recording()
    assert SessionSources(session).env_is_sequence("R") is False
    assert seen == []


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ([1], True),
        (("a",), True),
        ("abc", False),
        (b"abc", False),
        (3, False),
        (None, False),
    ],
)
def test_env_is_sequence_by_type(value: object, expected: bool) -> None:
    backend, session = fake_session()
    backend.env["V"] = value
    assert SessionSources(session).env_is_sequence("V") is expected


def test_path_of_the_real_backend_is_a_sequence(xonsh_session: object) -> None:
    from xoxo.runtime.xonsh_backend import XonshBackend

    assert isinstance(xonsh_session, XonshBackend)
    session = Session(xonsh_session, {})
    assert SessionSources(session).env_is_sequence("PATH") is True
    assert SessionSources(session).env_is_sequence("HOME") is False


def test_a_variable_without_a_text_is_nothing_to_complete_from(
    xonsh_session: object,
) -> None:
    from xoxo.completion import Engine
    from xoxo.runtime.xonsh_backend import XonshBackend

    assert isinstance(xonsh_session, XonshBackend)
    sources = SessionSources(Session(xonsh_session, {}))
    with xonsh_session.override_env({"XOXO_LIST": [1, 2]}):
        found = Engine(sources).complete("ls $XOXO_LIST/", 14)
    assert (found.items, found.markers) == ((), ("paths: $XOXO_LIST is not set",))


# (id, script before, name, the text completion reads)
TEXT_ROWS = [
    ("string-global", 'x = "/usr"', "x", "/usr"),
    ("path-global", 'from pathlib import Path\nx = Path("/usr")', "x", "/usr"),
    ("list-global", "x = [1, 2]", "x", None),
    ("named-like-inherited", 'HOME = "/elsewhere"', "HOME", "/elsewhere"),
    ("unset", "", "xoxo_nope", None),
]


@pytest.mark.parametrize(
    ("script", "name", "expected"),
    [row[1:] for row in TEXT_ROWS],
    ids=[row[0] for row in TEXT_ROWS],
)
def test_env_str_reads_what_word_expansion_reads(
    script: str, name: str, expected: str | None, xonsh_session: XonshBackend
) -> None:
    session = Session(xonsh_session, {})
    with xonsh_session.override_env({}):
        session.namespace["__xoxo__"] = session.ops
        run_source(session, SourceFile("<test>", script), interactive=False)
        assert SessionSources(session).env_str(name) == expected


def test_pythons_exit_and_quit_are_no_builtins_of_the_runtime(
    xonsh_session: XonshBackend,
) -> None:
    sources = SessionSources(Session(xonsh_session, {}))
    assert {"exit", "quit"} & sources.runtime_builtins() == set()
    assert callable(builtins.__dict__["exit"])
    assert callable(builtins.__dict__["quit"])


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_the_aliases_of_a_foreign_file_stay_in_the_subshell(
    shell: str, tmp_path: Path
) -> None:
    if shutil.which(shell) is None:
        pytest.skip(f"no {shell}")
    (tmp_path / "f.sh").write_text("alias from_file='echo hi'\n")
    text = f"( source-{shell} f.sh; from_file ); command -v from_file || echo no"
    done = subprocess.run(
        [sys.executable, "-m", "xoxo", "-c", text],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert (done.stdout, done.returncode) == ("hi\nno\n", 0), done.stderr


# --- `source` in a subshell (T69): a file sourced there binds there only -------------

FILES = {
    "inc.xo": (
        'y = "sourced"\n'
        "def h():\n    return y\n"
        "class C:\n    seen = G\n"
        "import json\n"
        "$ZZ = 'zz'\n"
        'w = "ww"\n'
        "export w\n"
        "alias ali='echo aliased'\n"
    ),
    "cnt.xo": "n = 0\ndef bump():\n    global n\n    n += 1\n",
    "ed.xo": 'EDITOR = "vim"\n',
    "del.xo": "z = 1\ndel z\ndel y\ndef y():\n    pass\ndel y\n",
    "nest.xo": "def inner():\n    $ source inc.xo\n    print(y)\n",
    "wrap.xo": "source cnt.xo\nbump()\n",
    "wrap2.xo": "source wrap.xo\nbump()\n",
    "raise.xo": 'y = "raised"\nraise ValueError("boom")\n',
    "exit.xo": 'y = "exited"\nexit 3\n',
    "xp.xo": 'XPATH = ["/a"]\nexport XPATH\n',
    "lp.xo": 'LPATH.append("/m")\n',
    "inc.xsh": 'y = "xsh"\nv = "vv"\n$v = v\ndef xf():\n    print("fn", y)\n',
}

# What `inc.xo` binds, looked at inside, then outside.
INSIDE = "echo $y; @ print(h(), C.seen, json.__name__, $ZZ); $ printenv w ZZ; ali"
SEEN = "sourced\nsourced g json zz\nww\nzz\naliased\n"
OUTSIDE = (
    "echo $y ${w:-no-w} ${ZZ:-no-ZZ}; alias ali || echo no-ali\n"
    '@ print("h" in globals(), "json" in globals(), y)\n'
)
GONE = "outer no-w no-ZZ\nno-ali\nFalse False outer\n"

# (id, script after `G = "g"` and `y = "outer"`, standard output)
SOURCE_ROWS = [
    ("subshell", f"( source inc.xo; {INSIDE} )\n{OUTSIDE}", SEEN + GONE),
    (
        "capture",
        f"x = $( source inc.xo; {INSIDE} )\necho $x\n{OUTSIDE}",
        SEEN + GONE,
    ),
    ("stage", f"{{ source inc.xo; {INSIDE}; }} | cat\n{OUTSIDE}", SEEN + GONE),
    (
        "nested",
        f"( ( source inc.xo; {INSIDE} ); echo $y )\n{OUTSIDE}",
        SEEN + "outer\n" + GONE,
    ),
    (
        "the-nested-one-of-a-sourcing-one",
        '( source inc.xo; ( echo $y; $y = "in"; @ print(y, h()) ); echo $y )\n',
        "sourced\nin in\nsourced\n",
    ),
    (
        "job",  # the shell does not see them while it runs
        "import os, time\n"
        "{ source inc.xo; echo $y; touch ready\n"
        '  while not os.path.exists("go"): time.sleep(0.02)\n'
        "} &\n"
        'while not os.path.exists("ready"): time.sleep(0.02)\n'
        f"{OUTSIDE}touch go\n",
        "sourced\n" + GONE,
    ),
    (
        "the-bodys-local",
        "( y = 1; source inc.xo; echo $y; y = 2; echo $y )\necho $y\n"
        "( y = 1; export y; source inc.xo; printenv y; y = 3; printenv y )\n"
        "( y = 1; ( source inc.xo; echo $y ); echo $y )\n"
        "( y = 1; ( source inc.xo; @ print(y) ) | cat; echo $y )\n",
        "sourced\n2\nouter\nsourced\n3\nsourced\n1\nsourced\n1\n",
    ),
    (
        "inherited",
        '( EDITOR = "v0"; source ed.xo; echo $EDITOR; printenv EDITOR )\n'
        "( source ed.xo; printenv EDITOR )\n"
        '( source ed.xo; $EDITOR = "mine"; printenv EDITOR )\n'
        "( del $EDITOR; source ed.xo; printenv EDITOR )\n"
        "printenv EDITOR\n",
        "vim\nvim\nvim\nmine\nvim\nnano\n",
    ),
    (
        "assigned-by-$",
        '( $y = "mine"; source inc.xo; echo $y; printenv y )\n'
        '( source inc.xo; $y = "mine"; @ print(y, h()); $ printenv y )\n'
        "echo $y\n",
        "sourced\nsourced\nmine mine\nmine\nouter\n",
    ),
    (
        "del",
        "( source del.xo; echo ${y:-gone} )\necho $y\n"
        "( source inc.xo; del $y; echo ${y:-gone}; source inc.xo; echo $y )\n"
        "echo $y\n",
        "gone\nouter\ngone\nsourced\nouter\n",
    ),
    (
        "counter",
        "( source cnt.xo; bump(); bump(); echo $n )\n"
        "( source cnt.xo; export n; bump(); bump(); printenv n )\n"
        "( source cnt.xo; source cnt.xo; bump(); echo $n )\n"
        '@ print("n" in globals())\n',
        "2\n2\n1\nFalse\n",
    ),
    (
        "export-of-what-it-bound",
        "( source inc.xo; export y; printenv y; ( printenv y ) )\n"
        "printenv y || echo no\n",
        "sourced\nsourced\nno\n",
    ),
    (
        "a-list",
        "( source xp.xo; XPATH.append('/b'); echo $XPATH; printenv XPATH )\n"
        "( source xp.xo; ( XPATH.append('/c'); echo $XPATH ); echo $XPATH )\n"
        'LPATH = ["/l"]\nexport LPATH\n'
        "( source lp.xo; echo $LPATH; printenv LPATH )\necho $LPATH\n",
        "/a:/b\n/a:/b\n/a:/c\n/a\n/l:/m\n/l:/m\n/l\n",
    ),
    (
        "in-a-function",
        "def f():\n    $ source inc.xo\n    $ echo $y\n"
        "( f(); echo $y; printenv w )\n@ print(y)\nf()\necho $y\n",
        "sourced\nsourced\nww\nouter\nsourced\nsourced\n",
    ),
    (
        "seen-by-callees",
        "def show():\n    print(y, h())\n"
        "def shown():\n    $ echo $y\n"
        "( source inc.xo; show(); shown() )\n"
        "( y = 1; source inc.xo; show(); y = 2; show() )\n",
        "sourced sourced\nsourced\nsourced sourced\n2 2\n",
    ),
    (
        "a-functions-local-assigned-by-$",  # the subshell's own `$y` comes before it
        "def f():\n    y = 'f'\n"
        '    $ ( source inc.xo; $y = "z"; echo $y @(y); printenv y )\n'
        '    $ ( source inc.xo; $y += "x"; echo $y @(y) )\n'
        "f()\necho $y\n",
        "z z\nz\nfx fx\nouter\n",
    ),
    (
        "a-functions-local",
        "def f():\n    y = 'f'\n    $ ( source inc.xo; echo $y )\n"
        "    $ ( y = 1; source inc.xo; echo $y )\n"
        "f()\necho $y\n",
        "f\nsourced\nouter\n",
    ),
    (
        "nested-sources",
        "( source nest.xo; inner(); ( inner() ); echo $y )\necho $y\n"
        "( source wrap2.xo; bump(); echo $n )\n"
        "( source wrap.xo; ( source wrap.xo; bump(); echo $n ); echo $n )\n",
        "sourced\nsourced\nsourced\nouter\n3\n2\n1\n",
    ),
    (
        "alias-stages",
        "alias src='source inc.xo; echo $y'\n"
        "def src2():\n    $ source inc.xo\n    $ echo $y\n"
        "aliases['src2'] = src2\n"
        "src | cat\nsrc2 | cat\necho $y\n",
        "sourced\nsourced\nouter\n",
    ),
    (
        "xonsh",
        "( source inc.xsh; echo $y $v; printenv v; xf() )\n"
        "( source inc.xo; source inc.xsh; echo $y )\n"
        "echo $y ${v:-no-v}\n",
        "xsh vv\nvv\nfn xsh\nxsh\nouter no-v\n",
    ),
    (
        "nothing-is-left",
        "( source raise.xo ) 2>/dev/null || echo failed\necho $y\n"
        "( source exit.xo; echo no ) || echo $?\necho $y\n",
        "failed\nouter\n3\nouter\n",
    ),
]


def run_in(tmp_path: Path, script: str) -> subprocess.CompletedProcess[str]:
    for name, text in FILES.items():
        (tmp_path / name).write_text(text)
    return subprocess.run(
        [sys.executable, "-m", "xoxo", "-c", script],
        cwd=tmp_path,
        env={**os.environ, "EDITOR": "nano"},
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.parametrize(
    ("script", "expected"),
    [row[1:] for row in SOURCE_ROWS],
    ids=[row[0] for row in SOURCE_ROWS],
)
def test_source_in_a_subshell_stays_inside(
    script: str, expected: str, tmp_path: Path
) -> None:
    done = run_in(tmp_path, f'G = "g"\ny = "outer"\n{script}')
    assert done.stdout == expected, done.stderr


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_a_foreign_file_sourced_in_a_subshell(shell: str, tmp_path: Path) -> None:
    if shutil.which(shell) is None:
        pytest.skip(f"no {shell}")
    (tmp_path / "f.sh").write_text("export from_file=yes\nalias fali='echo hi'\n")
    script = (
        f"( source inc.xo; source-{shell} f.sh; echo $from_file $y; fali )\n"
        "echo ${from_file:-no}; alias fali || echo no-fali\n"
    )
    done = run_in(tmp_path, f'G = "g"\n{script}')
    assert done.stdout == "yes sourced\nhi\nno\nno-fali\n", done.stderr


# `__file__` of a script and of the files it sources (decision 214). Each prints the
# base name, `@(…)` being what the file that runs sees.
SHOW = "@ print(__file__.removeprefix({here!r}))\n"


def test_file_is_the_file_that_runs(tmp_path: Path) -> None:
    show = SHOW.format(here=f"{tmp_path}/")
    files = {
        "s.xo": (
            f"{show}source a.xo\n{show}"
            f"( source b.xo; {show.strip()} )\n"
            f"( source-xonsh f.xsh; {show.strip()} )\n"
            "source-xonsh f.xsh\n"
            f"{show}"
            f"try:\n    $ source fail.xo\nexcept Exception:\n    pass\n{show}"
        ),
        "a.xo": f"{show}source b.xo\n{show}",
        "b.xo": show,
        "f.xsh": "pass\n",
        "fail.xo": "del __file__\nraise ValueError\n",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    done = subprocess.run(
        [sys.executable, "-m", "xoxo", "s.xo"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    expected = "s.xo a.xo b.xo a.xo s.xo b.xo s.xo s.xo s.xo s.xo"
    assert done.stdout.split() == expected.split(), done.stderr

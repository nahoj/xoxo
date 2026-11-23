"""`xoxo --complete` as a subprocess: a real session, no REPL."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import STATE_VARS

pytestmark = pytest.mark.e2e


@pytest.fixture
def complete(tmp_path: Path, tmp_path_factory: pytest.TempPathFactory):  # type: ignore[no-untyped-def]
    """Run ``xoxo --complete TEXT [--cursor N]`` in ``tmp_path``; returns the JSON."""
    state = tmp_path / "home"
    work = tmp_path / "work"
    work.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("zzz-one", "zzz-two"):
        script = bin_dir / name
        script.write_text("#!/bin/sh\n")
        script.chmod(0o755)
    # Host variables starting with HOM (HOMEBREW_* on GitHub runners) would
    # join HOME in the `$HOM` completion.
    inherited = {k: v for k, v in os.environ.items() if not k.startswith("HOM")}
    env = {
        **inherited,
        **{name: str(state / name.lower()) for name in STATE_VARS},
        "HOME": str(state),
        "TMPDIR": str(tmp_path_factory.mktemp("tmp")),
    }
    env["PATH"] = f"{bin_dir}:{env['PATH']}"

    def run(
        text: str, cursor: int | None = None, timeout: float | None = None
    ) -> dict[str, Any]:
        args = ["--complete", text] + (
            [] if cursor is None else ["--cursor", str(cursor)]
        )
        if timeout is None:
            command = [sys.executable, "-m", "xoxo", *args]
        else:
            # A fresh process's cold jedi can miss the default deadline under load.
            code = (
                "import sys; from xoxo.config import config; "
                "config.completion_timeout = float(sys.argv[1]); "
                "from xoxo.cli import main; sys.exit(main(sys.argv[2:]))"
            )
            command = [sys.executable, "-c", code, str(timeout), *args]
        done = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=env,
            cwd=work,
            timeout=60,
        )
        assert done.returncode == 0, done.stderr
        assert done.stdout.count("\n") == 1  # one line of JSON
        result: dict[str, Any] = json.loads(done.stdout)
        return result

    run.work = work  # type: ignore[attr-defined]
    return run


def texts(document: dict[str, Any]) -> list[str]:
    return [item["text"] for item in document["items"]]


def test_a_command(complete) -> None:  # type: ignore[no-untyped-def]
    document = complete("zzz-")
    assert document["context"] == {
        "kind": "CmdName",
        "word": {"kind": "Word", "raw": "zzz-", "value": "zzz-"},
        "prefix": "zzz-",
        "quote": "",
        "span": {"kind": "Span", "start": 0, "end": 4},
        "stmt_start": True,
    }
    assert texts(document) == ["zzz-one ", "zzz-two "]
    assert document["markers"] == []
    first = document["items"][0]
    assert (first["start"], first["end"], first["display"]) == (0, 4, "zzz-one")


def test_a_path_in_the_current_directory(complete) -> None:  # type: ignore[no-untyped-def]
    work = complete.work
    (work / "alpha.txt").write_text("")
    (work / "my dir").mkdir()
    (work / ".hidden").write_text("")
    document = complete("xoxo-no-such-command ")
    assert texts(document) == ["alpha.txt ", "'my dir/'"], document
    document2 = complete("xoxo-no-such-command my")
    assert document2["items"][0]["text"] == "'my dir/'", document2
    assert document["context"]["kind"] == "CmdArg", document


def test_an_environment_variable(complete) -> None:  # type: ignore[no-untyped-def]
    document = complete("echo $HOM")
    assert document["context"]["kind"] == "EnvVar"
    assert texts(document) == ["HOME"]
    assert complete("echo ${HOM")["items"][0]["text"] == "HOME}"


def test_a_python_attribute(complete) -> None:  # type: ignore[no-untyped-def]
    document = complete("x = str.up")
    assert document["context"]["kind"] == "Py"
    assert document["context"]["base"] == {"kind": "Attr", "chain": ["str"]}
    assert texts(document) == ["upper"]


def test_the_cursor(complete) -> None:  # type: ignore[no-untyped-def]
    assert texts(complete("zzz-o zzz-t", 5)) == ["zzz-one "]
    assert texts(complete("zzz-o zzz-t")) == []  # an argument: no such file


def test_a_marker(complete) -> None:  # type: ignore[no-untyped-def]
    document = complete("# a comment")
    assert (document["context"], document["items"], document["markers"]) == (
        {"kind": "Nothing", "reason": "a comment"},
        [],
        ["a comment"],
    )


def test_an_expression_that_needs_inference_is_its_shadow(complete) -> None:  # type: ignore[no-untyped-def]
    document = complete("@ f($(ls)).na", timeout=30)
    assert "python: jedi timed out" not in document["markers"], (
        "jedi did not answer in 30 s"
    )
    assert document["context"] == {
        "kind": "Py",
        "base": {
            "kind": "Expr",
            "shadow": {
                "kind": "Shadow",
                "source": "__xoxo_s0__: str\nf(__xoxo_s0__).na",
                "line": 2,
                "column": 17,
                "free_names": ["f"],
                "env": [],
            },
        },
        "prefix": "na",
        "span": {"kind": "Span", "start": 11, "end": 13},
    }
    assert document["markers"] == ["python: `f` cannot be inferred"]  # f is not defined


def test_brace_alternatives(complete) -> None:  # type: ignore[no-untyped-def]
    """The exit criteria of M15 (T15.9), with `ls`: carapace, if installed, is never asked."""
    work = complete.work
    (work / "src" / "common").mkdir(parents=True)
    (work / "src" / "compiler").mkdir()
    (work / "src" / "main.py").write_text("")
    document = complete("ls src/{co")
    assert texts(document) == ["common/", "compiler/"], document
    assert document["context"]["brace_head"] == 4, document
    document = complete("ls src/{common,ma")
    assert texts(document) == ["main.py"], document
    document = complete("ls {src/co")
    assert texts(document) == ["src/common/", "src/compiler/"], document
    closed = complete("ls {a,b}/x")
    assert (texts(closed), closed["markers"]) == (
        [],
        ["paths: not completed after a closed `{…}`"],
    ), closed
    # the buffer after inserting the first candidate: no space after a file
    document = complete("ls src/{common,ma")
    first = document["items"][0]
    assert first["text"] == "main.py", document
    assert first["start"] == len("ls src/{common,"), document

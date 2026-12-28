"""tools/inbox.py: the PO's notes are ticked, never lost."""

import importlib.util
import os
import time
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parent.parent / "tools" / "inbox.py"


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("inbox", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "INBOX", tmp_path / "INBOX.md")
    monkeypatch.setattr(module, "QUIET", 0)
    return module


def write(inbox, text, age=0):
    inbox.INBOX.write_text(inbox.HEADER + text)
    then = time.time() - age
    os.utime(inbox.INBOX, (then, then))


def body(inbox):
    return inbox.INBOX.read_text().removeprefix(inbox.HEADER)


def test_created_when_missing(inbox):
    assert not inbox.check()
    assert inbox.INBOX.read_text() == inbox.HEADER


@pytest.mark.parametrize("text", ["", "\n\n", "- ", "-\n", "- [ ] \n", "- [x] a\n- \n"])
def test_nothing_open(inbox, text):
    write(inbox, text)
    assert not inbox.check()


@pytest.mark.parametrize(
    "text, ticked",
    [
        ("- a\n- b\n  more\n", ["- [x] a\n", "- [x] b\n  more\n"]),
        ("- [ ] a\n", ["- [x] a\n"]),
        ("- [] a\n", ["- [x] a\n"]),
        ("1. a\n2. b\n", ["1. [x] a\n", "2. [x] b\n"]),
        ("two\nlines\n\nother\n", ["[x] two\nlines\n\n", "[x] other\n"]),
        ("see:\n```\n$ a\n\n- b\n```\nend", ["[x] see:\n```\n$ a\n\n- b\n```\nend"]),
        ("```\na\n```\n", ["[x]\n```\na\n```\n"]),
        ("- [x] old\n\n```\nnew\n```\n", ["[x]\n```\nnew\n```\n"]),
        ("- [x] old\n- new\n", ["- [x] new\n"]),
        ("[link](x) a\n", ["[x] [link](x) a\n"]),
    ],
)
def test_take_then_done(inbox, text, ticked):
    write(inbox, text)
    assert inbox.check()
    notes = inbox.take()
    assert [inbox.tick(n) for n in notes] == ticked
    assert inbox.done([inbox.ident(n) for n in notes]) == []
    assert body(inbox).endswith("".join(ticked))
    assert not inbox.check()


def test_notes_written_after_take_stay_open(inbox):
    write(inbox, "- a\n- b\n")
    ids = [inbox.ident(n) for n in inbox.take()]
    write(inbox, "- a\n- b, edited\n- c\n")
    assert inbox.done(ids) == [ids[1]]
    assert body(inbox) == "- [x] a\n- b, edited\n- c\n"


def test_ticked_notes_go_after_a_while(inbox):
    write(inbox, "- [x] a\n", age=60)
    inbox.check()
    assert body(inbox) == "- [x] a\n"
    write(inbox, "- [x] a\n- b\n", age=3600)
    inbox.check()
    assert body(inbox) == "- [x] a\n- b\n"
    write(inbox, "- [x] a\n", age=3600)
    inbox.check()
    assert body(inbox) == ""


def test_take_waits_for_a_pause(inbox, monkeypatch):
    monkeypatch.setattr(inbox, "QUIET", 60)
    write(inbox, "- a\n", age=58)
    start = time.monotonic()
    assert inbox.take() == ["- a\n"]
    assert time.monotonic() - start > 1

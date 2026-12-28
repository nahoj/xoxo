"""project/INBOX.md: the PO's notes to a running workflow (.claude/workflows/xoxo-milestones.js).

The PO may be writing in the file at any time, so agents only go through this tool:

    python3 tools/inbox.py check         "yes" if a note is open, else "no"
    python3 tools/inbox.py take          wait for the PO to pause, print the open notes with their ids
    python3 tools/inbox.py done ID ...   tick these notes

The file always exists (`check` creates it). Ticked notes are deleted once nothing has touched
the file for 15 minutes. An id is a hash of the note's text: a note edited after `take` is not
ticked, and comes back at the next one.
"""

import hashlib
import re
import sys
import time
from pathlib import Path

INBOX = Path(__file__).resolve().parent.parent / "project" / "INBOX.md"
HEADER = """\
<!-- Notes to the running workflow, in plain words: a list item or a paragraph each.
Agents tick what they took ([x]) and delete it later. To add to a ticked note, write a new one. -->
"""
QUIET = 60  # seconds without a change before notes are taken
MAX_WAIT = 100  # under the default timeout of the agents' Bash tool
KEEP_DONE = 15 * 60

ITEM = re.compile(r"([-*+]|\d+[.)])\s")
TICKED = re.compile(r"(([-*+]|\d+[.)])\s+)?\[[xX]\](\s|$)")
MARK = re.compile(r"((?:[-*+]|\d+[.)])\s+)?(?:\[ ?\]\s*)?")


def split(text: str) -> tuple[str, list[str]]:
    """The leading comment, and the notes: joined, they are `text`.

    A note starts at the margin, on a list item or after a blank line; a fenced block is not cut.
    """
    head = re.match(r"\s*(<!--.*?-->[^\n]*\n?)?\s*?(?=\S|\Z)", text, re.S)
    assert head
    notes: list[str] = []
    fenced = False
    blank = True
    for line in text[head.end() :].splitlines(keepends=True):
        starts = not fenced and not line[0].isspace() and (blank or ITEM.match(line))
        if starts or not notes:
            notes.append(line)
        else:
            notes[-1] += line
        if line.lstrip().startswith("```"):
            fenced = not fenced
        blank = not line.strip()
    return head.group(), notes


def is_open(note: str) -> bool:
    return bool(MARK.sub("", note, count=1).strip()) and not TICKED.match(note)


def ident(note: str) -> str:
    return hashlib.sha1(note.strip().encode()).hexdigest()[:8]


def tick(note: str) -> str:
    if note.startswith("```"):
        return "[x]\n" + note
    return MARK.sub(lambda m: (m[1] or "") + "[x] ", note, count=1)


def age() -> float:
    return time.time() - INBOX.stat().st_mtime


def check() -> bool:
    if not INBOX.exists():
        INBOX.write_text(HEADER)
    head, notes = split(INBOX.read_text())
    if any(map(is_open, notes)):
        return True
    if any(note.strip() for note in notes) and age() > KEEP_DONE:
        INBOX.write_text(head)
    return False


def take() -> list[str]:
    deadline = time.monotonic() + MAX_WAIT
    while check() and age() < QUIET and time.monotonic() < deadline:
        time.sleep(1)
    return [note for note in split(INBOX.read_text())[1] if is_open(note)]


def done(ids: list[str]) -> list[str]:
    """Tick the notes; return the ids not found (the note was edited or deleted)."""
    head, notes = split(INBOX.read_text())
    found = {ident(note) for note in notes if is_open(note)} & set(ids)
    if found:
        INBOX.write_text(
            head
            + "".join(tick(n) if is_open(n) and ident(n) in found else n for n in notes)
        )
    return [i for i in ids if i not in found]


def main(args: list[str]) -> int:
    match args:
        case ["check"]:
            print("yes" if check() else "no")
        case ["take"]:
            for note in take():
                print(f"=== {ident(note)}\n{note.rstrip()}")
        case ["done", _, *_]:
            if missing := done(args[1:]):
                print(f"not ticked, edited or deleted since: {' '.join(missing)}")
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""`xoxo --complete`: the completions at a cursor, as JSON (ARCHITECTURE.md §5.3).

For debugging and for tests: it runs the engine over a real session, without a REPL.
"""

import json
from dataclasses import asdict, fields, is_dataclass

from xoxo.interpreter.sources import SessionSources
from xoxo.interpreter.startup import start_session


def complete_json(text: str, cursor: int | None) -> str:
    """The context, the completions and the markers at ``cursor`` (the end of
    ``text`` by default), as one line of JSON."""
    from xoxo.completion import Engine  # only a completion needs the engine (F5)

    cursor = len(text) if cursor is None else cursor
    session = start_session(interactive=False, rc=False)
    try:
        engine = Engine(SessionSources(session))
        context = engine.context(text, cursor)
        completions = engine.complete(text, cursor)
    finally:
        session.close()
    document = {
        "context": _describe(context),
        "items": [asdict(item) for item in completions.items],
        "markers": list(completions.markers),
    }
    return json.dumps(document, ensure_ascii=False)


def _describe(value: object) -> object:
    """A context as plain data: each dataclass with its name as `kind`, a class (the
    base of `Typed`) by its name."""
    if is_dataclass(value) and not isinstance(value, type):
        return {
            "kind": type(value).__name__,
            **{f.name: _describe(getattr(value, f.name)) for f in fields(value)},
        }
    if isinstance(value, tuple | list):
        return [_describe(item) for item in value]
    return value.__qualname__ if isinstance(value, type) else value

"""jedi's queries over a file shadow, for the language server (decisions 167-169).

jedi comes from ``completion.providers.jedi.submit`` and runs on its worker, never
imported here. Each query waits up to ``config.completion_timeout`` and answers nothing
after it; an exception from jedi is logged and answers nothing. The caller maps the
answer back to the xoxo text through the shadow.
"""

import logging
from collections.abc import Callable
from concurrent.futures import TimeoutError
from typing import Any

from xoxo.compiler.file_shadow import FileShadow
from xoxo.completion.providers import jedi as worker
from xoxo.config import config

log = logging.getLogger(__name__)


def hover(shadow: FileShadow, offset: int, path: str | None) -> str | None:
    """Markdown for the Python name at a source offset: a code block with its
    signature (a function or class), `module NAME`, or `WORD: TYPE`, then its
    docstring. None where there is no Python name, or jedi does not know it."""
    at = shadow.to_shadow(offset)
    if at is None:
        return None
    text = shadow.text
    word = _word_at(text, at)
    if not word:
        return None
    line, column = _line_column(text, at)

    def job(jedi: Any, environment: Any) -> str | None:
        script = jedi.Script(text, path=path, environment=environment)
        names = script.infer(line, column) or script.goto(line, column)
        return _markdown(names[0], word) if names else None

    return _ask(job)


def _ask[T](job: Callable[[Any, Any], T]) -> T | None:
    """The job's answer from the worker; None when it is off, late or failed."""
    future = worker.submit(job)
    if future is None:
        return None
    try:
        return future.result(timeout=config.completion_timeout)
    except TimeoutError:
        return None
    except Exception:  # jedi's own failure: logged, never raised into the protocol
        log.warning("jedi failed", exc_info=True)
        return None


def _markdown(name: Any, word: str) -> str:
    """What the hover shows for one of jedi's names. Not ``get_type_hint()``: it raises
    in jedi 0.20 (`os.path.join`)."""
    match name.type:
        case "function" | "class":
            keyword = "def" if name.type == "function" else "class"
            signatures = name.get_signatures()
            head = (
                f"{keyword} {signatures[0].to_string()}"
                if signatures
                else f"{keyword} {name.name}"
            )
        case "module":
            head = f"module {name.name}"
        case _:
            head = f"{word}: {name.name}"
    doc = name.docstring(raw=True)
    block = f"```python\n{head}\n```"
    return f"{block}\n\n{doc}" if doc else block


def _word_at(text: str, at: int) -> str:
    """The identifier characters around an offset (empty when there are none)."""
    start = at
    while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
        start -= 1
    end = at
    while end < len(text) and (text[end].isalnum() or text[end] == "_"):
        end += 1
    return text[start:end]


def _line_column(text: str, at: int) -> tuple[int, int]:
    """jedi's position of an offset: line from 1, column in characters."""
    return text.count("\n", 0, at) + 1, at - (text.rfind("\n", 0, at) + 1)

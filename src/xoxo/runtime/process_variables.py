"""What the process does with its variables (``syntax.shell_names``): the C library
reads the locale and the time zone from ``os.environ``, and only when told to. There is
one value per process, the main shell's own: a thread's or a layer's does not come here.

C code that reads the locale in another thread is not made safe by the lock.
"""

import locale
import os
import sys
import threading
import time

__all__ = ["LOCK", "apply"]

LOCK = threading.RLock()


def apply(name: str, text: str | None) -> None:
    """The process variable ``name`` is now ``text``, or unset (None): ``os.environ``
    and the C library follow."""
    with LOCK:
        if text is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = text
        if name == "TZ":
            time.tzset()
            return
        try:
            locale.setlocale(locale.LC_ALL, "")
        except locale.Error:  # as bash: a warning, and the value stays
            if text is not None:
                message = f"xoxo: warning: {name}: cannot change locale ({text})"
                print(message, file=sys.stderr)

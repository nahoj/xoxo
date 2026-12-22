"""The shell and process variables (language reference, Variables): names that have no
module-level value, so that assigning one acts on commands, or on the process, at once.

A shell variable decides what the shell does, and each shell has its own. A process
variable decides what the process does, and there is one value per process. The
compiler and the runtime read the lists here. Standard library only.
"""

from typing import Final

__all__ = ["PROCESS", "SHELL", "is_process_name", "is_shell_name"]

SHELL: Final = frozenset({"PATH", "PWD", "OLDPWD", "CDPATH", "HOME"})

PROCESS: Final = frozenset({"LANG", "TZ"})
"""And every `LC_…` name: ``is_process_name``."""


def is_process_name(name: str) -> bool:
    return name in PROCESS or name.startswith("LC_")


def is_shell_name(name: str) -> bool:
    """Whether ``name`` is a shell or a process variable."""
    return name in SHELL or is_process_name(name)

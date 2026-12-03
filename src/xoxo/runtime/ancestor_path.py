r"""Ancestor paths: `cd \src\me` goes up to the ancestors of `$PWD` it names.

Standard library only. An ancestor path is a word that starts with `\` and lists names
of `$PWD`'s ancestors from the parent up (decision 180): from `/home/me/src/app`,
`\src\me` is `../..`. The root's name is `/` (`\src\me\home\/`, decision 187). A name
that is not the next ancestor is an error, a trailing `\` is ignored.

The feature is separable (decision 183) and reached through two hooks: ``wrap_cd`` in
``runtime.xonsh_builtins`` calls ``lower``, and ``BUILTIN_SPECS["cd"]`` in
``completion.routes`` (T33.2) completes these words.
"""

import os

__all__ = ["AncestorError", "ancestors", "lower", "names_of"]

# A name holding one of these cannot be written as a bare word.
_UNWRITABLE = ("\\", "\n", "`")


class AncestorError(Exception):
    """An ancestor path whose names are not those of the ancestors."""


def ancestors(pwd: str) -> list[str]:
    """The names of the ancestors of ``pwd``, parent first, the root last as `/`. The
    list stops before the first name that no bare word can write."""
    path = os.path.normpath(pwd)
    if path == "/":
        return []
    names = path.split("/")[:-1]
    result: list[str] = []
    for name in reversed([n for n in names if n]):
        if any(c in name for c in _UNWRITABLE):
            return result
        result.append(name)
    return [*result, "/"]


def names_of(value: str) -> list[str] | None:
    """The names of an ancestor path, or None when ``value`` is not one (it does not
    start with a backslash, or a name is empty)."""
    if not value.startswith("\\"):
        return None
    names = value[1:].split("\\")
    if names[-1] == "":
        names.pop()
    if not names or "" in names:
        return None
    return names


def lower(arg: str, pwd: str) -> str:
    """``arg`` itself when it is no ancestor path, else the `../..` it stands for;
    ``AncestorError`` when its names are not those of ``pwd``'s ancestors."""
    names = names_of(arg)
    if names is None:
        return arg
    ups = ancestors(pwd)
    if len(names) > len(ups) or names != ups[: len(names)]:
        raise AncestorError(f"{arg}: not an ancestor of {pwd}")
    return "/".join([".."] * len(names))

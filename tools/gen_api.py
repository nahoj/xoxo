"""Generate `docs/python_api.g.md` from the docstrings of the classes users meet.

    uv run python tools/gen_api.py            write docs/python_api.g.md
    uv run python tools/gen_api.py --check    exit 1 and name the stale files

The source is read with `ast`, without importing xoxo: only the source has the
docstrings of attributes. Standard library only, as `gen_docs.py`.
"""

from __future__ import annotations

import ast
import inspect
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "docs/python_api.g.md"
COMMAND = "uv run python tools/gen_api.py"


@dataclass(frozen=True)
class Entry:
    heading: str
    path: str  # the source file, from the repository root
    cls: str
    how: str  # how a user gets one
    skip: frozenset[str] = frozenset()  # public members that are not for users


ENTRIES = (
    Entry(
        "`Result`",
        "src/xoxo/runtime/types.py",
        "Result",
        "What `![…]`, `$ cmd` as a value, `j.wait()` and `$?` give. "
        "`from xoxo import Result`. Which streams it holds: "
        "[capture flags](language/reference.md#capture-flags). Adding a converter "
        "(`from xoxo import converter`): "
        "[converters](language/reference.md#converters).",
        frozenset({"inverted"}),  # what `! p` calls
    ),
    Entry(
        "`Job`",
        "src/xoxo/runtime/types.py",
        "Job",
        "What `!(…)` gives. `from xoxo import Job`. How it runs: "
        "[background](language/reference.md#background).",
    ),
    Entry(
        "`CommandError`",
        "src/xoxo/runtime/types.py",
        "CommandError",
        "`from xoxo import CommandError`. Where a failure raises: "
        "[failure of a command](language/reference.md#failure-of-a-command).",
    ),
    Entry(
        "The session object `@.`",
        "src/xoxo/runtime/at_session.py",
        "AtSession",
        "Written where a Python value can start, with no import. Its rules: "
        "[the session object](language/reference.md#the-session-object-).",
    ),
    Entry(
        "The environment `@.env`",
        "src/xoxo/runtime/at_session.py",
        "EnvView",
        "What `@.env` gives. Shell variables and `$NAME`: "
        "[variables](language/reference.md#variables).",
    ),
)


class UndocumentedError(Exception):
    """A public member without a docstring."""


@dataclass(frozen=True)
class _Member:
    title: str
    doc: str
    is_method: bool


_ITEM = re.compile(r"([-*] |\d+\. )")


def markdown(doc: str) -> str:
    """A docstring as Markdown: each paragraph and list item on one line, fences as
    they are, ` ``x`` ` as `x`."""
    blocks: list[str] = []
    open_lines: list[str] = []  # the paragraph or item being read
    fence: list[str] | None = None

    def close() -> None:
        if open_lines:
            blocks.append(" ".join(open_lines).replace("``", "`"))
            open_lines.clear()

    for line in inspect.cleandoc(doc).splitlines():
        text = line.strip()
        if fence is not None:
            fence.append(line)
            if text == "```":
                blocks.append("\n".join(fence))
                fence = None
        elif text.startswith("```"):
            close()
            fence = [line]
        elif not text:
            close()
        else:
            if _ITEM.match(text):
                close()
            open_lines.append(text)
    close()
    out = ""
    for before, block in zip(["", *blocks], blocks, strict=False):
        if before:
            out += "\n" if _ITEM.match(before) and _ITEM.match(block) else "\n\n"
        out += block
    return out


def _type(node: ast.expr) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value  # a quoted annotation
    return ast.unparse(node)


def _parameters(args: ast.arguments) -> str:
    """The parameters as written, without `self`."""

    def one(arg: ast.arg, default: ast.expr | None, star: str = "") -> str:
        text = star + arg.arg
        if arg.annotation is not None:
            text += f": {_type(arg.annotation)}"
        if default is not None:
            equals = " = " if arg.annotation is not None else "="
            text += equals + ast.unparse(default)
        return text

    positional = [*args.posonlyargs, *args.args]
    missing: list[ast.expr | None] = [None] * (len(positional) - len(args.defaults))
    out = [
        one(a, d) for a, d in zip(positional, [*missing, *args.defaults], strict=True)
    ][1:]
    if args.posonlyargs[1:]:
        out.insert(len(args.posonlyargs) - 1, "/")
    if args.vararg is not None:
        out.append(one(args.vararg, None, "*"))
    elif args.kwonlyargs:
        out.append("*")
    out += [one(a, d) for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=True)]
    if args.kwarg is not None:
        out.append(one(args.kwarg, None, "**"))
    return ", ".join(out)


def _attribute(name: str, annotation: ast.expr | None) -> str:
    return f"`{name}`: `{_type(annotation)}`" if annotation else f"`{name}`"


def _member(node: ast.stmt, after: ast.stmt | None) -> tuple[str, _Member] | None:
    """The name and the entry of a statement of a class body that defines a member;
    ``after`` is the next statement, where an attribute has its docstring."""
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        doc = ""
        if (
            isinstance(after, ast.Expr)
            and isinstance(after.value, ast.Constant)
            and isinstance(after.value.value, str)
        ):
            doc = after.value.value
        title = _attribute(node.target.id, node.annotation)
        return node.target.id, _Member(title, doc, is_method=False)
    if isinstance(node, ast.FunctionDef):
        doc = ast.get_docstring(node) or ""
        decorators = {ast.unparse(d) for d in node.decorator_list}
        if "property" in decorators:
            title = _attribute(node.name, node.returns)
            return node.name, _Member(title, doc, is_method=False)
        title = f"`{node.name}({_parameters(node.args)})`"
        # A context manager's annotation is its generator's: not what a caller gets.
        if node.returns is not None and "contextmanager" not in decorators:
            title += f" → `{_type(node.returns)}`"
        return node.name, _Member(title, doc, is_method=True)
    return None


def render_class(
    source: str,
    cls: str,
    heading: str,
    how: str,
    skip: frozenset[str] = frozenset(),
) -> str:
    """The section of the class ``cls`` of ``source``: attributes and properties, then
    methods, each in the order of the source."""
    node = next(
        n
        for n in ast.parse(source).body
        if isinstance(n, ast.ClassDef) and n.name == cls
    )
    doc = ast.get_docstring(node)
    if not doc:
        raise UndocumentedError(f"{cls} has no docstring")
    members: list[_Member] = []
    for statement, after in zip(node.body, [*node.body[1:], None], strict=True):
        found = _member(statement, after)
        if found is None:
            continue
        name, member = found
        if name.startswith("_") or name in skip:
            continue
        if not member.doc:
            raise UndocumentedError(f"{cls}.{name} has no docstring")
        members.append(member)
    out = [f"## {heading}", how, markdown(doc)]
    for member in sorted(members, key=lambda m: m.is_method):  # a stable sort
        out += [f"### {member.title}", markdown(member.doc)]
    return "\n\n".join(out)


def render() -> str:
    out = [
        "# Python API",
        f"*Generated from the docstrings by `tools/gen_api.py`; do not edit. "
        f"Edit them, then run `{COMMAND}`.*",
    ]
    out += [
        render_class(
            (ROOT / e.path).read_text(encoding="utf-8"),
            e.cls,
            e.heading,
            e.how,
            e.skip,
        )
        for e in ENTRIES
    ]
    return "\n\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    if [a for a in argv if a != "--check"]:
        print(f"usage: {COMMAND} [--check]", file=sys.stderr)
        return 2
    path = ROOT / OUTPUT
    text = render()
    if "--check" in argv:
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            print(f"stale: {OUTPUT}; run `{COMMAND}`", file=sys.stderr)
            return 1
        return 0
    path.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

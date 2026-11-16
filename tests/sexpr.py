"""A compact s-expression printer for xoxo AST nodes, for parser tests."""

import json

from xoxo.syntax import nodes as n


def sexpr(node: object) -> str:
    """One-line rendering. Text pieces of a P region are JSON strings."""
    match node:
        case str():
            return json.dumps(node)
        case n.Module(body=body):
            return f"(module{_items(body.pieces)})"
        case n.PRegion(kind="expr", pieces=(n.Hole(node=inner),)):
            return sexpr(inner)
        case n.PRegion(kind=kind, pieces=pieces):
            return f"(pregion {kind}{_items(pieces)})"
        case n.Hole(node=inner):
            return sexpr(inner)
        case n.UList(operands=operands):
            return f"(ulist{_items(operands)})"
        case n.UPipeline(elements=elements):
            return f"(pipe{_items(elements)})"
        case n.UCommand(words=words):
            return f"(cmd{_items(words)})"
        case n.Word(parts=(n.Lit(text=text, quoted=False),)):
            return text
        case _:
            raise NotImplementedError(f"sexpr: {type(node).__name__}")


def _items(items: tuple[object, ...]) -> str:
    return "".join(" " + sexpr(item) for item in items)

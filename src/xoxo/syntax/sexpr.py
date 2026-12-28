"""A compact s-expression rendering of xoxo AST nodes, for tests and `--dump ast`."""

import dataclasses
import json

from xoxo.syntax import nodes as n


def sexpr(node: object) -> str:
    """One-line rendering. Text pieces of a P region are JSON strings."""
    match node:
        case str():
            return json.dumps(node)
        case n.Text(text=text):
            return json.dumps(text)
        case n.Pipe(op=op):
            return op
        case n.Session():
            return "@"
        case n.Guard():
            return "(guard)"
        case n.LambdaHead():
            return "(lambda)"
        case n.LambdaColon(implicit=implicit):
            return "(implicit)" if implicit else "=>"
        case n.WrapOpen():
            return "(open)"
        case n.WrapClose():
            return "(close)"
        case n.Nest(indent=indent):
            return f"(nest {json.dumps(indent)})"
        case n.Reindent(indent=indent):
            return f"(reindent {json.dumps(indent)})"
        case n.UPipeRHS(pipeline=pipeline):
            return f"(rhs {sexpr(pipeline)})"
        case n.Module(body=body):
            return f"(module{_items(body.pieces)})"
        case n.PRegion(kind="expr", pieces=(n.Hole(node=inner),)):
            return sexpr(inner)
        case n.PRegion(kind=kind, pieces=pieces):
            return f"(pregion {kind}{_items(pieces)})"
        case n.Hole(node=inner):
            return sexpr(inner)
        case n.UList(
            operands=operands, ops=ops, tail=tail, context=context, background=bg
        ):
            name = "ulist" if context == "stmt" else f"ulist:{context}"
            name += "&" if bg else ""
            return f"({name} {_folded(ops, (*operands, *([tail] if tail else [])))})"
        case n.ResultForm(body=body, streams=streams, uncaptured=uncaptured):
            name = "uncaptured" if uncaptured else "result"
            return f"({name}{_streams(streams, n.NO_STREAMS)}{_body(body)})"
        case n.JobForm(pipeline=pipeline, streams=streams):
            return f"(job{_streams(streams, n.BOTH_STREAMS)} {sexpr(pipeline)})"
        case n.UPipeline(bang=bang, elements=elements, joins=joins):
            return f"(pipe{' !' if bang else ''}{_joined(elements, joins)})"
        case n.Compound(body=body, redirects=redirects, subshell=subshell):
            name = "subshell" if subshell else "block"
            return f"({name}{_body(body)}{_items(redirects)})"
        case n.UTest(items=items, redirects=redirects):
            return f"(test{_items(items)}{_items(redirects)})"
        case n.CondOp(op=op):
            return op
        case n.Assigns(items=items):
            return f"(assigns{_items(items)})"
        case n.UCommand(assigns=assigns, words=words, redirects=redirects):
            return f"(cmd{_items(assigns)}{_items(words)}{_items(redirects)})"
        case n.Redir(fd=fd, op=op, target=target):
            return f"(redir {fd} {op} {sexpr(target)})"
        case n.EnvAssign(name=name, value=value):
            return f"(set {name} {sexpr(value)})"
        case n.Word(parts=(n.Lit(text=text, quoted=False),)):
            return text
        case n.Word(parts=parts):
            return f"(word{_items(parts)})"
        case n.Lit(text=text, quoted=False):
            return text
        case n.Lit(text=text, in_dq=False):
            return repr(text)  # quoted: 'text'
        case n.Lit(text=text):
            return json.dumps(text)  # inside double quotes: "text"
        case n.Var(name=name, default=default, in_dq=in_dq):
            form = f"${name}" if default is None else f"${{{name}:-{default}}}"
            return ("dq" if in_dq else "") + form
        case n.PySubst(region=region, in_dq=in_dq):
            return ("dq" if in_dq else "") + f"(py{_items(region.pieces)})"
        case n.Capture(body=body, in_dq=in_dq, streams=streams, subshell=subshell):
            shown = _streams(streams, n.STDOUT)
            name = "capture" if subshell else "capture-here"
            return ("dq" if in_dq else "") + f"({name}{shown}{_body(body)})"
        case n.ProcSub(body=body):
            return f"(procsub{_body(body)})"
        case n.Brace(alternatives=alternatives):
            return "(brace" + "".join(" " + _alternative(a) for a in alternatives) + ")"
        case n.GlobQual(text=text):
            return f"(qual {text})"
        case n.EnvRef(name=name, how=how):
            return f"${name}" if how == "env" else f"({how} {name})"
        case n.Exports(how=how, items=items):
            return f"({how}{_items(items)})"
        case n.ExportItem(name=name, value=value):
            return name if value is None else f"(set {name} {sexpr(value)})"
        case n.StatusRef():
            return "$?"
        case n.Status(in_dq=in_dq):
            return ("dq" if in_dq else "") + "$?"
        case tuple():
            return f"({' '.join(sexpr(item) for item in node)})"
        case _ if dataclasses.is_dataclass(node):
            fields = (f for f in dataclasses.fields(node) if f.name != "span")
            values = "".join(
                f" {f.name}={sexpr(getattr(node, f.name))}" for f in fields
            )
            return f"({type(node).__name__}{values})"
        case _:
            return repr(node)


def _alternative(parts: tuple[object, ...]) -> str:
    """An alternative of a brace: its one part, or `(word …)`."""
    if len(parts) == 1:
        return sexpr(parts[0])
    return f"(word{_items(parts)})"


def _body(body: n.Body) -> str:
    """The lists of a body, or its region when it holds Python statements."""
    return _items(body.lists) if body.region is None else f" {sexpr(body.region)}"


def _streams(streams: frozenset[str], default: frozenset[str]) -> str:
    """The streams of a capture form, unless they are its default: ` err+out`."""
    if streams == default:
        return ""
    return " " + ("+".join(sorted(streams)) or "none")


def _folded(ops: tuple[str, ...], operands: tuple[object, ...]) -> str:
    """The operands of a list as nested `(and A B)` and `(or A B)`, folded left."""
    text = sexpr(operands[0])
    for op, operand in zip(ops, operands[1:], strict=True):
        text = f"({'and' if op == '&&' else 'or'} {text} {sexpr(operand)})"
    return text


def _joined(elements: tuple[object, ...], joins: tuple[str, ...]) -> str:
    """The elements of a pipeline, with `|&` shown between its commands (`|` is not)."""
    text = _items(elements[:1])
    for join, element in zip(joins, elements[1:], strict=True):
        text += (" |&" if join == "|&" else "") + _items((element,))
    return text


def _items(items: tuple[object, ...]) -> str:
    return "".join(" " + sexpr(item) for item in items)

"""Which scope is a name in: Python's rules over an ``ast`` tree (``symtable`` reads
source text, and a lowered tree has none).

Only bindings and declarations are recorded; ``Scopes.kind`` resolves a name when it
is asked, and ``Scopes.unresolved`` gives the reads that nothing of the module binds.
An annotation counts as evaluated in the scope around (Python 3.14 makes it lazy, in a
scope of its own that sees the same names). The tree need not compile: what Python
refuses is left to ``compile``.
"""

import ast
import builtins
from collections.abc import Container
from dataclasses import dataclass, field
from typing import Literal

from xoxo.syntax.shell_names import is_shell_name

Kind = Literal["local", "free", "global"]

# "type": the lazy scopes of type parameter syntax (the parameters, their bounds and
# defaults, the value of a `type` statement).
ScopeKind = Literal["module", "function", "lambda", "comprehension", "class", "type"]

_OWN = "__xoxo"  # the names xoxo generates: not the user's variables

# The nodes that the parser shares between places: they are in no scope of their own.
_SHARED = (ast.expr_context, ast.boolop, ast.operator, ast.unaryop, ast.cmpop)

_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)

# Builtins that can bind any name of the module.
_BINDS_ANYTHING = frozenset({"exec", "globals"})


@dataclass(eq=False, slots=True)
class Scope:
    """A scope and what it binds or declares (names as Python mangles them)."""

    node: ast.AST  # what opens it
    kind: ScopeKind
    parent: "Scope | None"
    private: str  # the name of the class around, which mangles `__x`; else ""
    bound: set[str] = field(default_factory=set)
    declared_global: set[str] = field(default_factory=set)
    declared_nonlocal: set[str] = field(default_factory=set)
    parameters: set[str] = field(default_factory=set)


class Scopes:
    """The scopes of a module, the module's own first."""

    def __init__(self, scopes: list[Scope], of: dict[int, Scope]) -> None:
        self.scopes = scopes
        self._of = of

    def scope_of(self, node: ast.AST) -> Scope:
        """The scope ``node``, a node of the analysed tree, is evaluated in: of a
        `def` or a comprehension, the scope around it."""
        return self._of[id(node)]

    def kind(self, scope: Scope, name: str) -> Kind:
        """Whether ``name``, used in ``scope``, is its own ("local"), an enclosing
        function's ("free") or the module's or a builtin ("global"). A name of the
        module scope is "global"."""
        name = _mangle(name, scope.private)
        if scope.parent is None or name in scope.declared_global:
            return "global"
        if name in scope.declared_nonlocal:
            return "free"
        if name in scope.bound:
            return "local"
        # Classes are skipped, except that a scope of type parameter syntax sees the
        # class around it, whose names are looked up as globals are.
        sees_class = scope.kind == "type"
        outer: Scope | None = scope.parent
        while outer is not None and outer.parent is not None:
            if outer.kind == "class":
                if name == "__class__":
                    return "free"
                if sees_class and name in outer.bound | outer.declared_global:
                    return "global"
            elif name in outer.declared_global:
                return "global"
            elif name in outer.bound or name in outer.declared_nonlocal:
                return "free"
            sees_class = sees_class and outer.kind == "type"
            outer = outer.parent
        return "global"

    def binder(self, scope: Scope, name: str) -> Scope:
        """The scope that ``name``, used in ``scope``, is a name of: ``scope`` itself,
        a function around it, or the module."""
        match self.kind(scope, name):
            case "local":
                return scope
            case "global":
                return self.scopes[0]
        name = _mangle(name, scope.private)
        outer = scope.parent
        while outer is not None and (
            outer.kind == "class" or name not in outer.bound - outer.declared_nonlocal
        ):
            outer = outer.parent
        return outer or self.scopes[0]

    def unresolved(self, provided: Container[str] = ()) -> list[ast.Name]:
        """The reads of names that the module does not bind, in source order: a
        global's, bound neither by the module's own code nor through `global`, and
        neither a builtin, a shell or process name, a dunder nor in ``provided``.
        None when the module may bind anything (`from … import *`, `exec`,
        `globals()`)."""
        nodes = list(ast.walk(self.scopes[0].node))
        if any(map(_binds_anything, nodes)):
            return []
        bound = set(self.scopes[0].bound)
        for scope in self.scopes:
            bound |= scope.bound & scope.declared_global
        found = [
            node
            for node in nodes
            if isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and not node.id.startswith("__")
            and node.id not in bound
            and node.id not in provided
            and not hasattr(builtins, node.id)
            and not is_shell_name(node.id)
            and self.kind(self.scope_of(node), node.id) == "global"
        ]
        return sorted(found, key=lambda node: (node.lineno, node.col_offset))


def _binds_anything(node: ast.AST) -> bool:
    match node:
        case ast.ImportFrom():
            return any(alias.name == "*" for alias in node.names)
        case ast.Name(ctx=ast.Load()):
            return node.id in _BINDS_ANYTHING
    return False


def analyse(tree: ast.Module) -> Scopes:
    """The scopes of ``tree``."""
    analysis = _Analysis()
    module = analysis.open(tree, "module", None)
    analysis.visit(tree, module)
    return Scopes(analysis.scopes, analysis.of)


def _mangle(name: str, private: str) -> str:
    stripped = private.lstrip("_")
    if not stripped or not name.startswith("__") or name.endswith("__"):
        return name
    return f"_{stripped}{name}"


def _bind(scope: Scope, name: str, into: set[str] | None = None) -> None:
    """Add ``name`` to ``into``, a set of ``scope`` (by default what it binds)."""
    if not name.startswith(_OWN):
        target = scope.bound if into is None else into
        target.add(_mangle(name, scope.private))


def _parameters(arguments: ast.arguments) -> list[ast.arg]:
    every = [*arguments.posonlyargs, *arguments.args, arguments.vararg]
    every += [*arguments.kwonlyargs, arguments.kwarg]
    return [a for a in every if a is not None]


class _Analysis:
    """One walk of a tree: each node's scope, and what each scope binds."""

    def __init__(self) -> None:
        self.scopes: list[Scope] = []
        self.of: dict[int, Scope] = {}

    def open(
        self,
        node: ast.AST,
        kind: ScopeKind,
        parent: Scope | None,
        private: str | None = None,
    ) -> Scope:
        if private is None:
            private = parent.private if parent else ""
        scope = Scope(node, kind, parent, private)
        self.scopes.append(scope)
        return scope

    def visit(self, node: ast.AST | None, scope: Scope) -> None:
        if node is None or isinstance(node, _SHARED):
            return
        self.of[id(node)] = scope
        match node:
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                self._function(node, scope)
                return
            case ast.Lambda():
                self._lambda(node, scope)
                return
            case ast.ClassDef():
                self._class(node, scope)
                return
            case ast.ListComp() | ast.SetComp() | ast.GeneratorExp() | ast.DictComp():
                self._comprehension(node, scope)
                return
            case ast.TypeAlias():
                self._type_alias(node, scope)
                return
            case ast.NamedExpr():
                self._walrus(node, scope)
                return
            case ast.AnnAssign(target=ast.Name() as target, simple=0, value=None):
                self.of[id(target)] = scope  # `(x): int` binds nothing
                self.visit(node.annotation, scope)
                return
            case ast.Name(ctx=ast.Store() | ast.Del()):
                _bind(scope, node.id)
            case ast.Global():
                for name in node.names:
                    _bind(scope, name, scope.declared_global)
            case ast.Nonlocal():
                for name in node.names:
                    _bind(scope, name, scope.declared_nonlocal)
            case ast.alias() if node.name != "*":
                _bind(scope, node.asname or node.name.partition(".")[0])
            case (
                ast.ExceptHandler(name=str(name))
                | ast.MatchAs(name=str(name))
                | ast.MatchStar(name=str(name))
                | ast.MatchMapping(rest=str(name))
            ):
                _bind(scope, name)
        for child in ast.iter_child_nodes(node):
            self.visit(child, scope)

    def _function(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, scope: Scope
    ) -> None:
        for decorator in node.decorator_list:
            self.visit(decorator, scope)
        self._defaults(node.args, scope)
        _bind(scope, node.name)
        around = self._type_params(node, node.type_params, scope)
        parameters = _parameters(node.args)
        for parameter in parameters:
            self.visit(parameter.annotation, around)
        self.visit(node.returns, around)
        inner = self.open(node, "function", around)
        for parameter in parameters:
            self._parameter(parameter, inner)
        for stmt in node.body:
            self.visit(stmt, inner)

    def _lambda(self, node: ast.Lambda, scope: Scope) -> None:
        self._defaults(node.args, scope)
        inner = self.open(node, "lambda", scope)
        for parameter in _parameters(node.args):
            self._parameter(parameter, inner)
        self.visit(node.body, inner)

    def _parameter(self, parameter: ast.arg, scope: Scope) -> None:
        self.of[id(parameter)] = scope
        _bind(scope, parameter.arg)
        _bind(scope, parameter.arg, scope.parameters)

    def _defaults(self, arguments: ast.arguments, scope: Scope) -> None:
        for default in [*arguments.defaults, *arguments.kw_defaults]:
            self.visit(default, scope)

    def _class(self, node: ast.ClassDef, scope: Scope) -> None:
        for decorator in node.decorator_list:
            self.visit(decorator, scope)
        _bind(scope, node.name)
        around = self._type_params(node, node.type_params, scope)
        for argument in [*node.bases, *node.keywords]:
            self.visit(argument, around)
        inner = self.open(node, "class", around, private=node.name)
        for stmt in node.body:
            self.visit(stmt, inner)

    def _type_params(
        self, node: ast.AST, params: list[ast.type_param], scope: Scope
    ) -> Scope:
        """The scope of what follows the type parameters of ``node``: theirs, or
        ``scope`` when it has none."""
        if not params:
            return scope
        inner = self.open(node, "type", scope)
        for param in params:
            assert isinstance(param, ast.TypeVar | ast.ParamSpec | ast.TypeVarTuple)
            self.of[id(param)] = inner
            _bind(inner, param.name)
            bound = param.bound if isinstance(param, ast.TypeVar) else None
            for value in (bound, param.default_value):
                if value is not None:
                    self.visit(value, self.open(param, "type", inner))
        return inner

    def _type_alias(self, node: ast.TypeAlias, scope: Scope) -> None:
        self.visit(node.name, scope)
        around = self._type_params(node, node.type_params, scope)
        self.visit(node.value, self.open(node, "type", around))

    def _comprehension(
        self,
        node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
        scope: Scope,
    ) -> None:
        inner = self.open(node, "comprehension", scope)
        first, *rest = node.generators
        self.of[id(first)] = inner
        self.visit(first.iter, scope)
        parts: list[ast.AST] = [first.target, *first.ifs, *rest]
        if isinstance(node, ast.DictComp):
            parts += [node.key, node.value]
        else:
            parts.append(node.elt)
        for part in parts:
            self.visit(part, inner)

    def _walrus(self, node: ast.NamedExpr, scope: Scope) -> None:
        """`:=` binds in the nearest scope that is not a comprehension."""
        target = scope
        while target.kind == "comprehension":
            assert target.parent is not None
            target = target.parent
        self.of[id(node.target)] = scope
        _bind(target, node.target.id)
        self.visit(node.value, scope)

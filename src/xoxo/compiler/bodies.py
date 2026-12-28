"""The bodies of subshells, groups and forms that hold Python statements, as nested
functions.

Where such a body is a thunk, ``lower_u`` leaves a lambda that holds its statements
(``xoxo_body``), says whether what they assign is their own (``xoxo_scope``:
"subshell") or belongs to the scope around ("block"), and names the form
(``xoxo_form``). A statement whose value is the body's when it is the last one, a list,
carries ``xoxo_value``. ``lift_bodies`` then does three things:

- a `{ … }` that is a whole statement is lowered inline;
- any other body becomes a ``def __xoxo_b{n}__`` before the statement that holds the
  form, and the lambda becomes its name. Names that the comprehensions and lambdas in
  between bind are not visible from there: those that the body reads are its
  parameters, and the lambda stays, ``lambda: __xoxo_b0__(i)``. A subshell's body
  also starts with the outside value of what it binds (``subshells``): where that is
  a local around, which the body's own name hides, the lambda passes a table of
  lambdas, ``lambda: __xoxo_b0__({'f': lambda: f})``, as the last argument;
- a "block" body declares `global` or `nonlocal` what it assigns.

For example `x = $(y = 1; echo @(y))`:

    def __xoxo_b0__():
        y = 1
        return __xoxo__.run([...])
    x = __xoxo__.capture(__xoxo_b0__)
"""

import ast
import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TypeGuard

from xoxo.compiler import abi
from xoxo.compiler.checks import span_of
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scope, Scopes, analyse
from xoxo.compiler.subshells import body_locals
from xoxo.compiler.variables import env_name
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.source import SourceFile

__all__ = ["lift_bodies"]

# One per process: a `lambda` that an earlier input left at the top level calls its
# function by name.
_NUMBERS = itertools.count()

_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(eq=False, slots=True)
class _Function:
    """A generated function: its thunk and the node whose suite holds its `def`."""

    node: ast.FunctionDef
    thunk: ast.Lambda
    subshell: bool
    form: str
    holder: ast.AST
    # The names that the comprehensions and lambdas in between bind.
    between: set[str] = field(default_factory=set)
    parameters: list[str] = field(default_factory=list)


def lift_bodies(tree: ast.Module, src: SourceFile) -> None:
    """Rewrite ``tree``, the lowering of a module, in place."""
    lifting = _Lifting(src)
    tree.body = lifting.suite(tree.body, tree)
    if lifting.functions:
        _resolve(tree, lifting.functions, src)
        _Thunks().visit(tree)
    ast.fix_missing_locations(tree)


class _Lifting:
    """Inlines and lifts the bodies, outer ones first."""

    def __init__(self, src: SourceFile) -> None:
        self.src = src
        self.functions: list[_Function] = []

    def suite(self, statements: list[ast.stmt], holder: ast.AST) -> list[ast.stmt]:
        """``statements``, a block of ``holder`` (a module, `def` or `class`)."""
        found: list[ast.stmt] = []
        for stmt in statements:
            if (block := _whole_block(stmt)) is not None:
                found += self.inline(*block, holder)
                continue
            self.blocks(stmt, holder)
            found += self.definitions(stmt, holder)
            found.append(stmt)
        return found

    def blocks(self, stmt: ast.stmt, holder: ast.AST) -> None:
        """The blocks inside ``stmt``."""
        inner = stmt if isinstance(stmt, (*_DEFS, ast.ClassDef)) else holder
        parts: list[ast.AST] = [stmt]
        parts += getattr(stmt, "handlers", [])
        parts += getattr(stmt, "cases", [])
        for part in parts:
            for name in ("body", "orelse", "finalbody"):
                if block := getattr(part, name, None):
                    setattr(part, name, self.suite(block, inner))

    def definitions(self, stmt: ast.stmt, holder: ast.AST) -> list[ast.stmt]:
        """The `def`s for the bodies that the expressions of ``stmt`` hold, its
        blocks aside."""
        found: list[ast.stmt] = []
        for thunk in _thunks_of(stmt):
            function = self.function(thunk, holder)
            if isinstance(holder, ast.ClassDef):
                # a lambda or comprehension in a class body sees no name of the class
                found.append(ast.copy_location(ast.Global([function.name]), thunk))
            found.append(function)
        return found

    def function(self, thunk: ast.Lambda, holder: ast.AST) -> ast.FunctionDef:
        name = f"__xoxo_b{next(_NUMBERS)}__"
        node = ast.FunctionDef(name, _arguments([]), [], [], None, type_params=[])
        ast.copy_location(node, thunk)
        statements, scope, form = _body_of(thunk)
        record = _Function(node, thunk, scope == "subshell", form, holder)
        if record.subshell:  # its body has a shell of its own (`compiler.variables`)
            node.xoxo_subshell = True  # type: ignore[attr-defined]
        else:  # part of the function around it (`compiler.exports`)
            node.xoxo_block = True  # type: ignore[attr-defined]
        self.functions.append(record)
        node.body = self.suite(statements, node)
        self.refuse_leaving(node.body, record)
        _return_value(node.body)
        called = ast.copy_location(ast.Name(name, ast.Load()), thunk)
        reference = ast.Call(called, [], [])
        thunk.body = ast.copy_location(reference, thunk)
        return node

    def inline(
        self, thunk: ast.Lambda, redirects: ast.expr | None, holder: ast.AST
    ) -> list[ast.stmt]:
        statements = self.suite(_body_of(thunk)[0], holder)
        last = statements[-1]
        leaves = (ast.Return, ast.Raise, ast.Break, ast.Continue)
        if not (hasattr(last, "xoxo_value") or isinstance(last, leaves)):
            # ends in Python: `$?` is a success, and so is the block's value
            reset = ast.copy_location(ast.Expr(call(abi.RESET, [], [])), last)
            reset.xoxo_value = True  # type: ignore[attr-defined]
            statements.append(reset)
        if redirects is None:
            return statements
        context = ast.withitem(call(abi.REDIRECTED, [redirects], []))
        wrapped = ast.copy_location(ast.With([context], statements), thunk)
        wrapped.xoxo_value = True  # type: ignore[attr-defined]
        return [wrapped]

    def refuse_leaving(self, statements: list[ast.stmt], function: _Function) -> None:
        """`return`, `yield` and `await` cannot leave a nested function."""
        for node in itertools.chain.from_iterable(map(_own, statements)):
            hint = None
            if isinstance(node, ast.Return):
                message = f"`return` cannot leave {function.form}"
                if function.subshell:
                    hint = "`exit N` ends a subshell with status N"
            elif isinstance(node, ast.Await | ast.Yield | ast.YieldFrom):
                word = {ast.Await: "await", ast.Yield: "yield"}.get(
                    type(node), "yield from"
                )
                message = f"`{word}` is not supported inside {function.form} yet"
            else:
                continue
            diagnostic = Diagnostic(span_of(node, self.src), message, hint)
            raise XoxoSyntaxError(diagnostic, self.src)


def _whole_block(stmt: ast.stmt) -> tuple[ast.Lambda, ast.expr | None] | None:
    """The thunk and the redirections of a `{ … }` with statements that is a whole
    statement, maybe checked: `O.check(O.block(thunk, redirects=…))`."""
    if not isinstance(stmt, ast.Expr):
        return None
    value = stmt.value
    if _is_call(value, abi.CHECK):
        value = value.args[0]
    if not _is_call(value, abi.BLOCK):
        return None
    match value.args, value.keywords:
        case [ast.Lambda() as thunk], [] if hasattr(thunk, "xoxo_body"):
            return thunk, None
        case [ast.Lambda() as thunk], [ast.keyword("redirects", redirects)] if hasattr(
            thunk, "xoxo_body"
        ):
            return thunk, redirects
    return None


def _is_call(node: ast.expr, method: str) -> TypeGuard[ast.Call]:
    match node:
        case ast.Call(func=ast.Attribute(ast.Name(abi.OPS), name)):
            return name == method
    return False


def _body_of(thunk: ast.Lambda) -> tuple[list[ast.stmt], str, str]:
    """What ``lower_u`` put on ``thunk``."""
    return (
        thunk.xoxo_body,  # type: ignore[attr-defined]
        thunk.xoxo_scope,  # type: ignore[attr-defined]
        thunk.xoxo_form,  # type: ignore[attr-defined]
    )


def _thunks_of(node: ast.AST) -> Iterator[ast.Lambda]:
    """The thunks with statements in the expressions of ``node``, not in its blocks."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.stmt):
            continue
        if isinstance(child, ast.Lambda) and hasattr(child, "xoxo_body"):
            yield child
        else:
            yield from _thunks_of(child)


def _own(node: ast.AST) -> Iterator[ast.AST]:
    """``node`` and what is in it that runs in its scope: of a `def`, `class` or
    `lambda` inside, what is evaluated around it."""
    yield node
    children: list[ast.AST]
    match node:
        case ast.FunctionDef() | ast.AsyncFunctionDef():
            children = [*node.decorator_list, node.args]
        case ast.ClassDef():
            children = [*node.decorator_list, *node.bases, *node.keywords]
        case ast.Lambda():
            children = [node.args]
        case _:
            children = list(ast.iter_child_nodes(node))
    for child in children:
        if isinstance(child, ast.arg):
            continue  # an annotation
        yield from _own(child)


def _return_value(statements: list[ast.stmt]) -> None:
    """End a function body with its value: that of a last list, else the success that
    `$?` becomes."""
    last = statements[-1]
    if hasattr(last, "xoxo_value"):
        match last:
            case ast.With():
                _return_value(last.body)
            case ast.Expr():
                statements[-1] = ast.copy_location(ast.Return(last.value), last)
    elif not isinstance(last, ast.Return | ast.Raise):
        success = ast.Return(call(abi.RESET, [], []))
        statements.append(ast.copy_location(success, last))


def _arguments(names: list[str]) -> ast.arguments:
    return ast.arguments([], [ast.arg(n) for n in names], None, [], [], None, [])


def _resolve(tree: ast.Module, functions: list[_Function], src: SourceFile) -> None:
    """Give each function its parameters, and a "block" one the declarations of what
    it assigns. ``functions`` are outer ones first."""
    scopes = analyse(tree)
    generated = {id(f.node): f for f in functions}
    for function in functions:
        scope = scopes.scope_of(function.thunk)
        while scope.kind not in ("module", "function", "class"):
            function.between |= scope.bound
            assert scope.parent is not None
            scope = scope.parent
        around = generated.get(id(function.holder))
        if around is not None and not around.subshell:  # its names are those around
            function.between |= around.between
    tables = _outer_tables(functions, scopes, generated)
    if tables:  # they read names, which may have to be parameters
        scopes = analyse(tree)
    opened = {id(scope.node): scope for scope in scopes.scopes}
    for function in functions:
        if function.between:
            reads = _reads_from_outside(function.node, scopes, opened)
            function.parameters = sorted(function.between & reads)
    bindings: dict[int, tuple[ast.AST, set[str]]] = {}
    declarations: list[tuple[_Function, list[ast.stmt]]] = []
    for function in functions:
        if function.subshell:
            continue
        own = opened[id(function.node)]
        found: dict[type[ast.Global | ast.Nonlocal], list[str]] = {}
        assigned = own.bound - own.declared_global - own.declared_nonlocal
        for name in sorted(assigned):
            if name in function.between:
                message = (
                    f"`{name}` is bound by the comprehension or lambda around: "
                    f"{function.form} cannot assign it"
                )
                raise _error(function, message, "use another name", src)
            holder, declared_global = _holder_of(function, name, generated, opened)
            outer = opened[id(holder)]
            if declared_global or outer.kind == "module":
                found.setdefault(ast.Global, []).append(name)
                continue
            if outer.kind == "class":
                message = (
                    f"assigning `{name}` in {function.form} in a class body: "
                    "not implemented yet"
                )
                raise _error(function, message, None, src)
            found.setdefault(ast.Nonlocal, []).append(name)
            around = generated.get(id(holder))
            parameters = around.parameters if around else []
            if name not in outer.bound | outer.declared_nonlocal | set(parameters):
                bindings.setdefault(id(holder), (holder, set()))[1].add(name)
        statements: list[ast.stmt] = [
            ast.copy_location(kind(names), function.node)
            for kind, names in found.items()
        ]
        declarations.append((function, statements))
    for function, statements in declarations:
        function.node.body[:0] = statements
    for holder, names in bindings.values():
        _bind(holder, sorted(names))
    for function in functions:
        table = tables.get(function)
        if not function.parameters and table is None:
            continue
        reference = function.thunk.body
        assert isinstance(reference, ast.Call)
        reference.args = [
            ast.copy_location(ast.Name(n, ast.Load()), reference)
            for n in function.parameters
        ]
        parameters = list(function.parameters)
        if table is not None:
            reference.args.append(table)
            parameters.append(abi.OUTER)
        function.node.args = _arguments(parameters)


def _outer_tables(
    functions: list[_Function], scopes: Scopes, generated: dict[int, _Function]
) -> dict[_Function, ast.Dict]:
    """For each subshell's function that binds names which are no global where it is
    called, ``{'NAME': lambda: NAME, …}``."""
    opened = {id(scope.node): scope for scope in scopes.scopes}
    found: dict[_Function, ast.Dict] = {}
    for function in functions:
        if not function.subshell:
            continue
        called_in = scopes.scope_of(function.thunk)
        # what a comprehension or lambda binds around it or a function that holds it
        between = set(function.between)
        scope: Scope | None = called_in
        while scope is not None:
            if (holder := generated.get(id(scope.node))) is not None:
                between |= holder.between
            scope = scope.parent
        names = sorted(
            name
            for name in body_locals(opened[id(function.node)])
            if name in between or scopes.binder(called_in, name).kind != "module"
        )
        if names:
            found[function] = _table(names, function.thunk)
            # already where the thunk is, for the next `analyse`
            reference = function.thunk.body
            assert isinstance(reference, ast.Call)
            reference.args = [found[function]]
    return found


def _table(names: list[str], at: ast.expr) -> ast.Dict:
    keys: list[ast.expr | None] = []
    values: list[ast.expr] = []
    for name in names:
        value = ast.Lambda(_arguments([]), ast.Name(name, ast.Load()))
        value.xoxo_local_value = True  # type: ignore[attr-defined]  # `subshells`
        keys.append(ast.Constant(name))
        values.append(value)
    table = ast.Dict(keys, values)
    for part in ast.walk(table):
        ast.copy_location(part, at)
    return table


def _error(
    function: _Function, message: str, hint: str | None, src: SourceFile
) -> XoxoSyntaxError:
    diagnostic = Diagnostic(span_of(function.node, src), message, hint)
    return XoxoSyntaxError(diagnostic, src)


def _holder_of(
    function: _Function,
    name: str,
    generated: dict[int, _Function],
    opened: dict[int, Scope],
) -> tuple[ast.AST, bool]:
    """The scope that ``name``, assigned by a "block" function, belongs to: the first
    one around that is no "block" function; and whether it or one on the way declares
    the name `global`."""
    holder = function.holder
    declared_global = False
    while True:
        declared_global = declared_global or name in opened[id(holder)].declared_global
        around = generated.get(id(holder))
        if around is None or around.subshell:
            return holder, declared_global
        holder = around.holder


def _bind(holder: ast.AST, names: list[str]) -> None:
    """Make ``names`` locals of the function ``holder``, which does not bind them:
    `if False: name = None`, after its docstring."""
    assert isinstance(holder, _DEFS)
    targets: list[ast.expr] = [ast.Name(n, ast.Store()) for n in names]
    for target in targets:  # no assignment of the user's (`compiler.variables`)
        target.xoxo_declaration = True  # type: ignore[attr-defined]
    assign = ast.Assign(targets, ast.Constant(None))
    binding = ast.copy_location(
        ast.If(ast.Constant(False), [ast.copy_location(assign, holder)], []), holder
    )
    at = 0
    match holder.body[0]:
        case ast.Expr(ast.Constant(str())):
            at = 1
    holder.body.insert(at, binding)


def _reads_from_outside(
    node: ast.FunctionDef, scopes: Scopes, opened: dict[int, Scope]
) -> set[str]:
    """The names that ``node`` or what is in it reads and does not bind itself."""
    own = opened[id(node)]
    found: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
            name = child.id
        elif (env := env_name(child)) is not None:  # `$x` of a local reads it
            name = env
        else:
            continue
        scope: Scope | None = scopes.scope_of(child)
        assert scope is not None
        scope = scopes.binder(scope, name)
        while scope is not None and scope is not own:
            scope = scope.parent
        if scope is None:
            found.add(name)
    return found


class _Thunks(ast.NodeTransformer):
    """A thunk whose function takes nothing is the function."""

    def visit_Lambda(self, node: ast.Lambda) -> ast.expr:
        self.generic_visit(node)
        if hasattr(node, "xoxo_body"):
            assert isinstance(node.body, ast.Call)
            if not node.body.args:
                return node.body.func
        return node

"""What a lowered tree needs for Python names and shell variables to be one thing.

A shell or process name (``syntax.shell_names``) that is no local of a function is the
environment's variable: each read, assignment and `del` of the name becomes one of
``__xoxo__.env``. Binding it any other way is a `XoxoSyntaxError`, and assigning it in
a function, where it is a plain local, a `SyntaxWarning`.

The lowering marks, with ``xoxo_env``, what stands for a read or a `del` of a
`$NAME`: a subscript of ``__xoxo__.env``, and the `("env", …)` part of a word. Where
NAME is a local or a closure, it becomes the Python name itself, so that `$x` and `x`
are looked up the same way; elsewhere the runtime looks it up (``runtime.variables``).
A local of a subshell's body has no value when its name has none outside either: its
`${NAME:-d}` reads it through ``Ops.maybe``.
Assigning the `$NAME` of a local or a closure exports it (``exports``).

`del x` of a global is followed by ``Ops.unset('x')``: the name is then no variable
any more. Every other way of binding a name needs nothing, as the environment reads
the namespace. What a subshell's body needs on top of that is in ``subshells``, and
`del x` of one of its locals is followed by ``Ops.unset('x', True)``. Standard library
only.
"""

import ast
import warnings
from collections.abc import Iterator

from xoxo.compiler import abi
from xoxo.compiler.checks import span_of
from xoxo.compiler.exports import export_locals, in_environment, is_subshell
from xoxo.compiler.lower_u import call
from xoxo.compiler.scopes import Scope, Scopes, analyse
from xoxo.compiler.subshells import inherit_locals, is_private, read_layers
from xoxo.syntax.diagnostics import Diagnostic, XoxoSyntaxError
from xoxo.syntax.shell_names import is_shell_name
from xoxo.syntax.source import SourceFile

__all__ = ["env_name", "rewrite_variables"]

# The part of a word that reads a local, by the one that reads the environment.
_LOCAL_PARTS = {"env": "var", "env_default": "var_default"}


def env_name(node: ast.AST) -> str | None:
    """The NAME of the `$NAME` that ``node``, marked by the lowering, reads or
    deletes; None for any other node."""
    if not hasattr(node, "xoxo_env"):
        return None
    match node:
        case ast.Subscript(
            slice=ast.Constant(str() as name), ctx=ast.Load() | ast.Del()
        ):
            return name
        case ast.Tuple(elts=[_, ast.Constant(str() as name), *_]):
            return name
    return None


def rewrite_variables(tree: ast.Module, src: SourceFile) -> None:
    """Rewrite ``tree``, the lowering of the module ``src``, in place."""
    # first: `_Locals` reads the names that it makes
    exported = export_locals(tree, src)
    subshells = any(hasattr(node, "xoxo_subshell") for node in ast.walk(tree))
    if subshells or exported:
        # before `_Locals`, which makes `$x` of a closure `x`
        read_layers(tree, exported)
    if any(env_name(node) is not None for node in ast.walk(tree)):
        _Locals(analyse(tree)).visit(tree)
        ast.fix_missing_locations(tree)
    if any(map(_names_a_shell_variable, ast.walk(tree))):
        scopes = analyse(tree)
        _refuse_bindings(tree, scopes, src)
        _warn_plain_locals(tree, scopes, exported, src)
        _ShellNames(scopes).visit(tree)
        ast.fix_missing_locations(tree)
    # after `_Locals`: a `del $x` that became `del x` makes `x` a local
    if any(isinstance(node, ast.Delete) for node in ast.walk(tree)):
        _Deletions(analyse(tree)).visit(tree)
        ast.fix_missing_locations(tree)
    if subshells:  # last: what the body binds is settled
        inherit_locals(tree)


class _Locals(ast.NodeTransformer):
    """A `$NAME` of a local or a closure is the name; not that of a shell name in a
    subshell's body, which is the variable of its shell."""

    def __init__(self, scopes: Scopes) -> None:
        self._scopes = scopes

    def _local(self, node: ast.AST) -> str | None:
        """The name that ``node`` stands for, when it is not a global."""
        name = env_name(node)
        if name is None:
            return None
        scope = self._scopes.scope_of(node)
        if self._scopes.kind(scope, name) == "global":
            return None
        return None if in_environment(self._scopes, node, name) else name

    def visit_Subscript(self, node: ast.Subscript) -> ast.expr:
        self.generic_visit(node)
        if name := self._local(node):
            return ast.copy_location(ast.Name(name, node.ctx), node)
        return node

    def visit_Tuple(self, node: ast.Tuple) -> ast.expr:
        self.generic_visit(node)
        if name := self._local(node):
            part, written, *default = node.elts
            assert isinstance(part, ast.Constant) and isinstance(part.value, str)
            kind = ast.copy_location(ast.Constant(_LOCAL_PARTS[part.value]), part)
            value: ast.expr = ast.copy_location(ast.Name(name, ast.Load()), node)
            if part.value == "env_default" and self._of_subshell(node, name):
                value = _maybe(value)
            node.elts = [kind, written, value, *default]
        return node

    def _of_subshell(self, node: ast.AST, name: str) -> bool:
        """Whether ``name`` is a local of a subshell's body."""
        binder = self._scopes.binder(self._scopes.scope_of(node), name)
        return is_subshell(binder) and name not in binder.parameters


def _maybe(read: ast.expr) -> ast.expr:
    """``Ops.maybe(lambda: NAME)``, for ``read``, a read of NAME."""
    arguments = ast.arguments([], [], None, [], [], None, [])
    found = call(abi.MAYBE, [ast.Lambda(arguments, read)], [])
    for part in ast.walk(found):
        if not hasattr(part, "lineno"):
            ast.copy_location(part, read)
    return found


def _bindings(node: ast.AST) -> Iterator[tuple[ast.AST, str, str]]:
    """The names that ``node`` binds by other means than an assignment: for each, the
    node to show, the name and the word that binds it."""
    match node:
        case ast.For() | ast.AsyncFor():
            for name in _stored(node.target):
                yield name, name.id, "for"
        case ast.With() | ast.AsyncWith():
            for item in node.items:
                for name in _stored(item.optional_vars):
                    yield name, name.id, "with"
        case ast.alias():
            yield node, node.asname or node.name.partition(".")[0], "import"
        case ast.FunctionDef() | ast.AsyncFunctionDef():
            yield node, node.name, "def"
        case ast.ClassDef():
            yield node, node.name, "class"
        case ast.ExceptHandler(name=str(found)):
            yield node, found, "except"
        case ast.NamedExpr() if not hasattr(node, "xoxo_assign"):
            yield node, node.target.id, ":="
        case (
            ast.MatchAs(name=str(found))
            | ast.MatchStar(name=str(found))
            | ast.MatchMapping(rest=str(found))
        ):
            yield node, found, "match"
        case ast.TypeAlias(name=ast.Name() as name):
            yield name, name.id, "type"


def _stored(target: ast.expr | None) -> Iterator[ast.Name]:
    """The names that assigning ``target`` binds."""
    match target:
        case ast.Name():
            yield target
        case ast.Tuple() | ast.List():
            for element in target.elts:
                yield from _stored(element)
        case ast.Starred():
            yield from _stored(target.value)


def _names_a_shell_variable(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return is_shell_name(node.id)
    return any(is_shell_name(name) for _, name, _ in _bindings(node))


def _position(node: ast.AST) -> tuple[int, int]:
    return getattr(node, "lineno", 0), getattr(node, "col_offset", 0)


def _refuse_bindings(tree: ast.Module, scopes: Scopes, src: SourceFile) -> None:
    """The error of the first binding of a shell name that no assignment can stand
    for."""
    found = [
        (shown, name, word)
        for node in ast.walk(tree)
        for shown, name, word in _bindings(node)
        if in_environment(scopes, shown, name)
    ]
    if not found:
        return
    shown, name, word = min(found, key=lambda item: _position(item[0]))
    diagnostic = Diagnostic(
        span_of(shown, src), f"`{name}` cannot be bound by `{word}`", f"`{name} = …`"
    )
    raise XoxoSyntaxError(diagnostic, src)


def _warn_plain_locals(
    tree: ast.Module,
    scopes: Scopes,
    exported: set[tuple[int, str]],
    src: SourceFile,
) -> None:
    """A `SyntaxWarning` for each shell name that a function assigns as a local of its
    own and does not export, at the first assignment."""
    seen: set[tuple[Scope, str]] = set()
    stored = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Store)
        and is_shell_name(node.id)
        and not hasattr(node, "xoxo_declaration")
    )
    for node in sorted(stored, key=_position):
        name = node.id
        binder = scopes.binder(scopes.scope_of(node), name)
        if (
            binder.kind not in ("function", "lambda")
            or is_subshell(binder)
            or name in binder.parameters
            or (id(binder.node), name) in exported
            or (binder, name) in seen
        ):
            continue
        seen.add((binder, name))
        message = (
            f"`{name}` is a plain local here: commands do not see it\n"
            f"hint: `local -x {name} = …`"
        )
        warnings.warn_explicit(message, SyntaxWarning, src.name, node.lineno)


class _ShellNames(ast.NodeTransformer):
    """A shell name that is no plain local is the environment's variable."""

    def __init__(self, scopes: Scopes) -> None:
        self._scopes = scopes

    def visit_Name(self, node: ast.Name) -> ast.expr:
        if not in_environment(self._scopes, node, node.id):
            return node
        ops = ast.Name(abi.OPS, ast.Load())
        env = ast.Attribute(ops, abi.ENV, ast.Load())
        item = ast.Subscript(env, ast.Constant(node.id), node.ctx)
        return ast.copy_location(item, node)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> ast.expr:
        """The `:=` that the lowering made of `PATH=word` is a call of ``Ops.assign``
        where the name has no global."""
        name = node.target.id
        if not hasattr(node, "xoxo_assign") or not in_environment(
            self._scopes, node.target, name
        ):
            self.generic_visit(node)
            return node
        value = self.visit(node.value)
        assert isinstance(value, ast.expr)
        assign = call(abi.ASSIGN, [ast.Constant(name), value], [])
        return ast.copy_location(assign, node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> ast.stmt:
        self.generic_visit(node)
        if not isinstance(node.target, ast.Name):
            node.simple = 0
        return node

    def visit_Nonlocal(self, node: ast.Nonlocal) -> ast.stmt:
        """A name of a subshell's shell is no closure: nothing to declare."""
        scope = self._scopes.scope_of(node)
        node.names = [
            name
            for name in node.names
            if self._scopes.binder(scope, name).kind == "module"  # Python's error
            or not in_environment(self._scopes, node, name)
        ]
        return node if node.names else ast.copy_location(ast.Pass(), node)


def _targets(targets: list[ast.expr]) -> list[ast.expr]:
    """What `del` deletes, in order: `del (a, [b, c])` is `del a, b, c`."""
    found: list[ast.expr] = []
    for target in targets:
        if isinstance(target, ast.Tuple | ast.List):
            found += _targets(target.elts)
        else:
            found.append(target)
    return found


class _Deletions(ast.NodeTransformer):
    def __init__(self, scopes: Scopes) -> None:
        self._scopes = scopes

    def _global(self, target: ast.expr) -> str | None:
        """The name of ``target`` when it is a global."""
        if not isinstance(target, ast.Name):
            return None
        scope = self._scopes.scope_of(target)
        return target.id if self._scopes.kind(scope, target.id) == "global" else None

    def _of_subshell(self, target: ast.expr) -> str | None:
        """The name of ``target`` when it is a local of a subshell's body."""
        if not isinstance(target, ast.Name) or is_private(target.id):
            return None
        scope = self._scopes.scope_of(target)
        binder = self._scopes.binder(scope, target.id)
        return target.id if is_subshell(binder) else None

    def visit_Delete(self, node: ast.Delete) -> ast.stmt | list[ast.stmt]:
        targets = _targets(node.targets)
        if all(
            self._global(target) is None and self._of_subshell(target) is None
            for target in targets
        ):
            return node
        # one `del` per target: one that raises leaves those before it unset too
        found: list[ast.stmt] = []
        for target in targets:
            found.append(ast.copy_location(ast.Delete([target]), node))
            if name := self._global(target):
                unset = ast.Expr(call(abi.UNSET, [ast.Constant(name)], []))
                found.append(ast.copy_location(unset, node))
            elif name := self._of_subshell(target):
                args: list[ast.expr] = [ast.Constant(name), ast.Constant(True)]
                unset = ast.Expr(call(abi.UNSET, args, []))
                found.append(ast.copy_location(unset, node))
        return found

"""``compiler.scopes``: a table of Python's rules, and the whole of them against
``symtable`` on modules of the standard library.

A scope is written as the path of what opens it from the module (``""``): a `def` or
`class` by its name, ``lambda``, ``comp`` (a comprehension) and ``types`` (a lazy scope
of type parameter syntax).
"""

import ast
import symtable
import sysconfig
from collections import defaultdict
from pathlib import Path

import pytest

from xoxo.compiler.lower import lower_module
from xoxo.compiler.scopes import Scope, Scopes, analyse
from xoxo.compiler.unresolved import unresolved_names
from xoxo.syntax import SourceFile, parse


def path(scope: Scope) -> str:
    if scope.parent is None:
        return ""
    node = scope.node
    label = {"lambda": "lambda", "comprehension": "comp", "type": "types"}.get(
        scope.kind
    ) or str(getattr(node, "name", ""))
    above = path(scope.parent)
    return f"{above}.{label}" if above else label


def find(scopes: Scopes, where: str) -> Scope:
    found = [s for s in scopes.scopes if path(s) == where]
    assert len(found) == 1, (where, [path(s) for s in scopes.scopes])
    return found[0]


# (rule, source, "scope:name=kind …")
KINDS = [
    ("module", "x = 1\nprint(y)", ":x=global :y=global :print=global"),
    ("assignment", "def f():\n a = b = 1\n c, (d, *e) = g", "f:a=local f:e=local f:g=global"),
    ("augmented", "def f():\n x += 1", "f:x=local"),
    ("annotated", "def f():\n x: int = 1\n y: int", "f:x=local f:y=local f:int=global"),
    ("annotated, not a name", "def f():\n (x): int\n y.a: int = 1", "f:x=global f:y=global"),
    ("annotated in parentheses, with a value", "def f():\n (x): int = 1", "f:x=local"),
    ("for", "def f():\n for a, b in c: pass", "f:a=local f:b=local f:c=global"),
    ("async for, async with", "async def f():\n async for a in b: pass\n async with c as d: pass", "f:a=local f:d=local"),
    ("with", "def f():\n with a as (b, c.d, e[0]): pass", "f:b=local f:c=global f:e=global"),
    ("except", "def f():\n try: pass\n except E as err: pass", "f:err=local f:E=global"),
    ("except*", "def f():\n try: pass\n except* E as err: pass", "f:err=local"),
    ("import", "def f():\n import a.b, c.d as e\n from g import h, i as j", "f:a=local f:b=global f:e=local f:c=global f:h=local f:j=local f:i=global f:g=global"),
    ("def and class", "def f():\n def g(): pass\n class C: pass", "f:g=local f:C=local"),
    ("del", "def f():\n del x, y.a", "f:x=local f:y=global"),
    ("match", "def f(s):\n match s:\n  case [a, *b] if a: pass\n  case {'k': c, **d}: pass\n  case K(e) as g: pass\n  case v.w: pass\n  case _: pass", "f:a=local f:b=local f:c=local f:d=local f:e=local f:g=local f:K=global f:v=global f:_=global"),
    ("parameters", "def f(a, /, b, *c, d, **e): pass", "f:a=local f:b=local f:c=local f:d=local f:e=local"),
    ("lambda", "lambda a, *b, **c: d", "lambda:a=local lambda:b=local lambda:c=local lambda:d=global"),
    ("type statement", "def f():\n type X = y\n y = 1", "f:X=local f.types:y=free f.types:z=global"),
    ("closure", "def f():\n x = 1\n def g():\n  def h(): x", "f:x=local f.g:x=free f.g.h:x=free f.g.h:y=global"),
    ("a later binding", "def f():\n def g(): x\n x = 1", "f.g:x=free"),
    ("its own binding hides", "def f():\n x = 1\n def g():\n  x = 2", "f.g:x=local"),
    ("a module name is not free", "x = 1\ndef f(): x", "f:x=global"),
    ("global", "def f():\n global x\n x = 1", "f:x=global :x=global"),
    ("global hides an outer local", "def f():\n x = 1\n def g():\n  global x\n  def h(): x", "f:x=local f.g:x=global f.g.h:x=global"),
    ("nonlocal", "def f():\n x = 1\n def g():\n  nonlocal x\n  x = 2\n  def h(): x", "f.g:x=free f.g.h:x=free"),
    ("class body", "def f():\n a = b = 1\n class C:\n  b = 2\n  a, b, c", "f.C:a=free f.C:b=local f.C:c=global"),
    ("skipped by its functions", "def f():\n a = 1\n class C:\n  a = b = 2\n  def m(self): a, b", "f.C.m:a=free f.C.m:b=global"),
    ("skipped by its comprehensions", "class C:\n a = 1\n [a for _ in x]", "C:a=local C.comp:a=global"),
    ("a global of a class is its own", "def f():\n a = 1\n class C:\n  global a\n  def m(self): a", "f.C:a=global f.C.m:a=free"),
    ("nonlocal in a class", "def f():\n a = 1\n class C:\n  nonlocal a\n  a = 2", "f.C:a=free"),
    ("__class__", "class C:\n def m(self): __class__", "C.m:__class__=free"),
    ("private names", "def f():\n __a = 1\n class C:\n  __b = 2\n  def m(self): __a, __b", "f.C:__b=local f.C.m:__a=global f.C.m:__b=global"),
    ("private parameter", "class _C:\n def m(self, __a):\n  def g(): __a", "_C.m:__a=local _C.m:_C__a=local _C.m.g:__a=free"),
    ("comprehension", "def f():\n y = 1\n [x + y + z for x in w]", "f.comp:x=local f.comp:y=free f.comp:z=global f:x=global"),
    ("every comprehension", "{a for a in b}\n{c: d for c, d in e}\n(g for g in h)", ":a=global :c=global :g=global"),
    ("walrus in a comprehension", "def f():\n [y := x for x in a]", "f:y=local f.comp:y=free f.comp:x=local"),
    ("walrus, nested comprehensions", "def f():\n [[y := 1 for _ in a] for _ in b]", "f:y=local f.comp.comp:y=free"),
    ("walrus, module", "[y := 1 for _ in a]", ":y=global comp:y=global"),
    ("walrus, global", "def f():\n global y\n [y := 1 for _ in a]", "f:y=global f.comp:y=global"),
    ("walrus, lambda", "lambda: [y := 1 for _ in a]", "lambda:y=local lambda.comp:y=free"),
    ("walrus", "def f():\n if (y := 1): pass", "f:y=local"),
    ("type parameters", "def f[T, *U, **V](): T, U, V", "types.f:x=global types.f:T=free types.f:U=free types.f:V=free types:T=local"),
    ("type parameters of a class", "class C[T]:\n def m(self): T", "types.C:T=free types.C.m:T=free"),
    ("type parameters see their class", "def f():\n a = 1\n class C:\n  a = 2\n  def m[T: a](self): pass", "f.C.types.types:a=global"),
    ("xoxo's names", "def f(__xoxo_dot__):\n __xoxo_x__ = 1", "f:__xoxo_x__=global f:__xoxo_dot__=global"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("source", "expected"), [r[1:] for r in KINDS], ids=[r[0] for r in KINDS]
)
def test_kinds(source: str, expected: str) -> None:
    scopes = analyse(ast.parse(source))
    found = []
    for entry in expected.split():
        where, _, rest = entry.partition(":")
        name = rest.partition("=")[0]
        found.append(f"{where}:{name}={scopes.kind(find(scopes, where), name)}")
    assert " ".join(found) == expected


# (rule, source, "name@scope …": where each use of the name is evaluated)
PLACES = [
    ("decorator", "@d\ndef f(): x\n@e\nclass C: y", "d@ x@f e@ y@C"),
    ("default", "def f(a=b, *, c=d): pass\nlambda e=g: e", "b@ d@ g@ e@lambda"),
    ("annotation", "def f(a: A, *b: B, **c: C) -> R:\n x: X", "A@ B@ C@ R@ X@f"),
    ("class arguments", "class C(B, metaclass=M): pass", "B@ M@"),
    ("first iterable", "[x for x in a for y in b if c]", "x@comp a@ y@comp b@comp c@comp"),
    ("walrus", "[(y := z) for _ in a]", "y@comp z@comp"),
    ("type parameters", "def f[T: B = D](a: T = d) -> R: pass", "B@types.types D@types.types d@ T@types R@types"),
    ("generic class", "class C[T](Base[T]): T", "Base@types T@types,types.C"),
    ("type statement", "type X[T] = list[T]", "X@ list@types.types T@types.types"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("source", "expected"), [r[1:] for r in PLACES], ids=[r[0] for r in PLACES]
)
def test_scope_of(source: str, expected: str) -> None:
    tree = ast.parse(source)
    scopes = analyse(tree)
    places: dict[str, set[str]] = defaultdict(set)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            places[node.id].add(path(scopes.scope_of(node)))
    for entry in expected.split():
        name, _, where = entry.partition("@")
        assert places[name] == set(where.split(",")), name


# (rule or exclusion, source, the names that `unresolved` gives, in source order)
UNRESOLVED = [
    ("a read that nothing binds", "print(a, B)", "a B"),
    ("each read, in source order", "def f():\n b\n a\nb", "b a b"),
    ("bound at module level, in any order", "def f(): x\ny\nx = 1\nfor y in z: pass", "z"),
    ("every binding form", "import a.b\nfrom c import d as e\ndef f(): pass\nclass C: pass\nwith w() as g: pass\n(h := 1)\ndel i\nj += 1\nprint(a, e, f, C, g, h, i, j)", "w"),
    ("bound through `global`", "def f():\n global x\n x = 1\nx", ""),
    ("`global` that no code binds", "def f():\n global x\n x", "x"),
    ("locals and closures", "def f(a):\n b = 1\n return lambda: (a, b, [c for c in a])", ""),
    ("a function's local is not the module's", "def f():\n x = 1\nx", "x"),
    ("a method does not see its class's names", "class C:\n a = 1\n b = a\n def m(self): a", "a"),
    ("builtins", "print(len, open, ValueError)", ""),
    ("shell and process names", "print(PATH, HOME, PWD, OLDPWD, CDPATH, LANG, TZ, LC_ALL)", ""),
    ("dunder names", "print(__name__, __file__, __xoxo__)", ""),
    ("what is provided", "print(provided, other)", "other"),
    ("`from … import *`", "from os import *\nfoo", ""),
    ("`exec`", "exec(s)\nfoo", ""),
    ("`globals()`", "globals()['a'] = 1\na", ""),
]  # fmt: skip


@pytest.mark.parametrize(
    ("source", "expected"), [r[1:] for r in UNRESOLVED], ids=[r[0] for r in UNRESOLVED]
)
def test_unresolved(source: str, expected: str) -> None:
    found = analyse(ast.parse(source)).unresolved({"provided"})
    assert " ".join(node.id for node in found) == expected


# The same, over xoxo's own forms (``compiler.unresolved``)
XOXO_UNRESOLVED = [
    ("`$NAME =` and `export NAME=`", "$a = 1\nexport b = 2\nexport c=3\n@ print(a, b, c)", ""),
    ("`NAME=word`", "a=1\nb=2 && echo\n@ print(a, b)", ""),
    ("`NAME=word cmd` is the command's", "a=1 cmd\n@ print(a)", "a"),
    ("`$NAME` says where it reads", "echo $a ${b:-c}\n@ print($d)", ""),
    ("`@(name)`", "echo @(a)", "a"),
    ("a subshell's names are its own", "( a = 1 )\n@ print(a)", "a"),
    ("a group's are the module's", "{ a = 1 }\n@ print(a)", ""),
    ("`source`", "source f\n@ print(a)", ""),
    ("`source-bash` in a form", "x = $(source-bash f)\n@ print(a)", ""),
    ("`source` as an argument", "echo source\n@ print(a)", "a"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("source", "expected"),
    [r[1:] for r in XOXO_UNRESOLVED],
    ids=[r[0] for r in XOXO_UNRESOLVED],
)
def test_unresolved_in_xoxo(source: str, expected: str) -> None:
    src = SourceFile("t", source)
    tree = lower_module(parse(src), src, interactive=False, reset=True)
    found = unresolved_names(tree, src, ())
    assert " ".join(name for name, _ in found) == expected
    assert [source[span.start : span.end] for _, span in found] == expected.split()


# Modules of the standard library (paths from its root): together they use most of
# the binding forms, closures, classes, comprehensions and annotations.
SAMPLE = (
    "_collections_abc.py",
    "_pydecimal.py",
    "argparse.py",
    "ast.py",
    "asyncio/tasks.py",
    "contextlib.py",
    "dataclasses.py",
    "enum.py",
    "functools.py",
    "inspect.py",
    "pickle.py",
    "shutil.py",
    "tokenize.py",
    "typing.py",
)

# What `symtable` lists that no source names.
IMPLICIT = {
    "__class__",
    "__classdict__",
    "__conditional_annotations__",
    "__type_params__",
}

_NAMES = {
    ast.Lambda: "lambda",
    ast.GeneratorExp: "genexpr",
    ast.ListComp: "listcomp",
    ast.SetComp: "setcomp",
    ast.DictComp: "dictcomp",
}

_TYPES = {"function": "function", "lambda": "function", "comprehension": "function"}


def _key(scope: Scope) -> tuple[str, str, int]:
    """What `symtable` calls the table of ``scope``: its type, name and line."""
    node = scope.node
    name = _NAMES.get(type(node)) or getattr(node, "name", "")
    if isinstance(node, ast.TypeAlias):
        name = node.name.id
    kind = _TYPES.get(scope.kind, scope.kind)
    if isinstance(node, ast.TypeVar):
        kind = "type variable"
    elif scope.kind == "type":
        is_value = scope.parent is not None and scope.parent.node is node
        is_alias = isinstance(node, ast.TypeAlias)
        alias_value = is_alias and (is_value or not node.type_params)  # type: ignore[attr-defined]
        kind = "type alias" if alias_value else "type parameters"
    return kind, str(name), node.lineno  # type: ignore[attr-defined]


class Comparison:
    """The differences between ``analyse`` and ``symtable`` on one source."""

    def __init__(self, source: str) -> None:
        self.scopes = analyse(ast.parse(source))
        self.children: dict[int, list[Scope]] = defaultdict(list)
        for scope in self.scopes.scopes[1:]:
            self.children[id(scope.parent)].append(scope)
        self.seen: set[int] = set()
        self.found: list[str] = []
        self.table(symtable.symtable(source, "<sample>", "exec"), self.scopes.scopes[0])
        self.found += [
            f"no table for {_key(s)}"
            for s in self.scopes.scopes[1:]
            if id(s) not in self.seen
        ]

    def table(self, table: symtable.SymbolTable, scope: Scope) -> None:
        self.seen.add(id(scope))
        # `symtable` has no table for an inlined comprehension (all but generator
        # expressions): its names are in the table around.
        tables, annotations = self.flatten(table)
        inlined, children = self.candidates(scope, {_key_of(t) for t in tables})
        self.names(table, scope, inlined)
        for annotation in annotations:
            self.annotation(annotation, scope)
        for child in tables:
            matches = children[_key_of(child)]
            if matches:
                self.table(child, matches.pop(0))
            else:
                self.found.append(f"no scope for {_key_of(child)}")

    def flatten(
        self, table: symtable.SymbolTable
    ) -> tuple[list[symtable.SymbolTable], list[symtable.SymbolTable]]:
        """The tables under ``table``, those of annotations apart and replaced by
        their own children."""
        tables, annotations = [], []
        for child in table.get_children():
            if str(child.get_type()) == "annotation":
                annotations.append(child)
                below, more = self.flatten(child)
                tables += below
                annotations += more
            else:
                tables.append(child)
        return tables, annotations

    def candidates(
        self, scope: Scope, keys: set[tuple[str, str, int]]
    ) -> tuple[list[Scope], dict[tuple[str, str, int], list[Scope]]]:
        inlined: list[Scope] = []
        children: dict[tuple[str, str, int], list[Scope]] = defaultdict(list)
        pending = list(self.children[id(scope)])
        while pending:
            child = pending.pop(0)
            if child.kind == "comprehension" and _key(child) not in keys:
                self.seen.add(id(child))
                inlined.append(child)
                pending[:0] = self.children[id(child)]
            else:
                children[_key(child)].append(child)
        return inlined, children

    def names(
        self, table: symtable.SymbolTable, scope: Scope, inlined: list[Scope]
    ) -> None:
        symbols = {s.get_name(): s for s in table.get_symbols()}
        for name, symbol in symbols.items():
            if name.startswith(".") or name in IMPLICIT:
                continue
            expected = _symbol_kind(symbol)
            found = [self.scopes.kind(s, name) for s in (scope, *inlined)]
            if expected not in found:
                self.found.append(
                    f"{_key_or_module(scope)} {name}: {found[0]}, not {expected}"
                )
        if scope.parent is not None:
            for name in scope.bound | scope.declared_global | scope.declared_nonlocal:
                if name not in symbols:
                    self.found.append(f"{_key(scope)} {name}: not in symtable")

    def annotation(self, table: symtable.SymbolTable, scope: Scope) -> None:
        """``analyse`` puts an annotation in ``scope``, `symtable` in a table below:
        what is local there is free, or seen through the class, here."""
        for symbol in table.get_symbols():
            name = symbol.get_name()
            if name.startswith(".") or name in IMPLICIT:
                continue
            expected = _symbol_kind(symbol)
            kind = self.scopes.kind(scope, name)
            if kind == "local":
                kind = "global" if scope.kind == "class" else "free"
            if kind != expected:
                self.found.append(
                    f"annotation in {_key_or_module(scope)} {name}: {kind}, not {expected}"
                )


def _key_of(table: symtable.SymbolTable) -> tuple[str, str, int]:
    return str(table.get_type()), table.get_name(), table.get_lineno()


def _key_or_module(scope: Scope) -> object:
    return "module" if scope.parent is None else _key(scope)


def _symbol_kind(symbol: symtable.Symbol) -> str:
    if symbol.is_free():
        return "free"
    return "global" if symbol.is_global() else "local"


@pytest.mark.parametrize("module", SAMPLE)
def test_agrees_with_symtable_on_the_standard_library(module: str) -> None:
    source = (Path(sysconfig.get_path("stdlib")) / module).read_text("utf-8")
    assert Comparison(source).found == []


@pytest.mark.parametrize(
    "source",
    [r[1] for r in (*KINDS, *PLACES) if r[0] != "xoxo's names"],  # ignored on purpose
)
def test_agrees_with_symtable_on_the_rows(source: str) -> None:
    assert Comparison(source).found == []

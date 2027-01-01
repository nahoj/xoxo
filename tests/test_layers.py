"""Import rules between the packages of src/xoxo, checked on every module.

This file is the home of the rules: the tables below are the rules, the text here says
why. ``tools/test.py`` runs it first.

- Layers, from the bottom: ``syntax`` (stdlib only), ``compiler`` (``syntax``),
  ``runtime`` (stdlib, and the word lists of ``syntax.shell_names``), ``completion`` (``syntax``, ``runtime.types``,
  ``runtime.at_session``, ``runtime.ancestor_path``, ``config``), ``interpreter`` (all of those, never ``repl``),
  ``repl``, ``cli``. ``lsp`` sits beside ``repl``: it never imports ``interpreter``,
  ``repl``, the rest of ``runtime``, xonsh or prompt_toolkit, and nothing imports it.
- ``compiler`` does not import ``runtime``: the names generated code uses are
  ``compiler/abi.py``, and a test checks that ``runtime.ops.Ops`` has each.
- Third-party packages by module: xonsh only in the ``runtime.xonsh_*`` modules (the
  seam); prompt_toolkit only in ``repl`` and ``interpreter.colors``; jedi only in
  ``completion.providers.jedi`` (and only from the warm-up or the worker, never before
  the first prompt; the language server's queries, ``lsp.python``, run on its worker
  through ``submit`` and import no jedi); bracex in ``syntax.braces``, rich in ``repl.display``, jc in ``runtime.jc_parse`` (an optional extra), yaml in ``runtime.types``
  (not a dependency) and wcmatch and natsort in ``runtime.expand``, all imported on
  first use; pygls and lsprotocol in ``lsp``.
  ``lsp.positions`` and ``lsp.tokens`` import the standard library only.
- ``RESTRICTED`` keeps the seam closed: each ``xonsh_*`` module is imported by
  ``xonsh_backend`` (and ``xonsh_jobtable`` also by ``xonsh_builtins`` and
  ``xonsh_aliases``) and by nothing else, and only ``interpreter.startup`` instantiates ``XonshBackend`` and imports the
  package ``interpreter.builtins`` (the builtins written over the interpreter).
- The package module ``xoxo`` imports ``runtime.types`` only, inside a module
  ``__getattr__``, so that ``import xoxo`` loads nothing more.
- ``completion`` reads runtime data through ``completion.sources.Sources``, never
  through xonsh.
"""

import ast
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent / "src"

# Internal packages a module may import, by the package (or module) it lives in.
# The first matching entry wins, so specific modules come before their package.
INTERNAL: dict[str, tuple[str, ...]] = {
    "xoxo.runtime.xonsh_backend": (
        "xoxo.runtime.aliases",
        "xoxo.runtime.backend",
        "xoxo.runtime.convert",
        "xoxo.runtime.definitions",
        "xoxo.runtime.jobs",
        "xoxo.runtime.last_result",
        "xoxo.runtime.subshell",
        "xoxo.runtime.types",
        "xoxo.runtime.variables",
        "xoxo.runtime.xonsh_aliases",
        "xoxo.runtime.xonsh_builtins",
        "xoxo.runtime.xonsh_env",
        "xoxo.runtime.xonsh_jobtable",
        "xoxo.runtime.xonsh_shell",
    ),
    "xoxo.runtime.xonsh_aliases": (
        "xoxo.runtime.aliases",
        "xoxo.runtime.convert",
        "xoxo.runtime.subshell",
        "xoxo.runtime.types",
        "xoxo.runtime.xonsh_jobtable",
    ),
    "xoxo.runtime.xonsh_builtins": (
        "xoxo.runtime.ancestor_path",
        "xoxo.runtime.command_builtin",
        "xoxo.runtime.definitions",
        "xoxo.runtime.jobs",
        "xoxo.runtime.subshell",
        "xoxo.runtime.xonsh_jobtable",
    ),
    "xoxo.runtime.xonsh_env": (
        "xoxo.runtime.process_variables",
        "xoxo.runtime.sourced",
        "xoxo.runtime.types",
        "xoxo.runtime.variables",
        "xoxo.syntax.shell_names",
    ),
    "xoxo.runtime.xonsh_jobtable": (),
    "xoxo.runtime.xonsh_shell": (),
    "xoxo.syntax": ("xoxo.syntax",),
    "xoxo.compiler": ("xoxo.compiler", "xoxo.syntax"),
    "xoxo.runtime": ("xoxo.runtime", "xoxo.syntax.shell_names"),
    "xoxo.completion": (
        "xoxo.completion",
        "xoxo.syntax",
        "xoxo.runtime.types",
        "xoxo.runtime.at_session",
        "xoxo.runtime.ancestor_path",
        "xoxo.config",
    ),
    "xoxo.interpreter.builtins": (
        "xoxo.interpreter",
        "xoxo.compiler",
        "xoxo.syntax",
        "xoxo.runtime",
        "xoxo.config",
    ),
    "xoxo.interpreter": (
        "xoxo.interpreter",
        "xoxo.syntax",
        "xoxo.compiler",
        "xoxo.runtime",
        "xoxo.completion",
        "xoxo.config",
    ),
    "xoxo.repl": (
        "xoxo.repl",
        "xoxo.interpreter",
        "xoxo.syntax",
        "xoxo.runtime",
        "xoxo.completion",
        "xoxo.config",
    ),
    # The two pure modules: standard library only (see STDLIB_ONLY), so no pygls.
    "xoxo.lsp.positions": ("xoxo.syntax.source",),
    "xoxo.lsp.tokens": ("xoxo.syntax", "xoxo.lsp.positions"),
    "xoxo.lsp": (
        "xoxo.lsp",
        "xoxo.syntax",
        "xoxo.compiler",
        "xoxo.completion",
        "xoxo.runtime.types",
        "xoxo.runtime.at_session",
        "xoxo.config",
    ),
    "xoxo.cli": ("xoxo.interpreter", "xoxo.repl", "xoxo.compiler", "xoxo.syntax"),
    "xoxo.config": (),
    # the package module itself (an exact match, see `violations`): the lazy names
    "xoxo": ("xoxo.runtime.types",),
}

# Third-party packages and the modules allowed to import them.
THIRD_PARTY: dict[str, tuple[str, ...]] = {
    "xonsh": (
        "xoxo.runtime.xonsh_aliases",
        "xoxo.runtime.xonsh_backend",
        "xoxo.runtime.xonsh_builtins",
        "xoxo.runtime.xonsh_env",
        "xoxo.runtime.xonsh_jobtable",
        "xoxo.runtime.xonsh_shell",
    ),
    "prompt_toolkit": ("xoxo.repl", "xoxo.interpreter.colors"),
    "jedi": ("xoxo.completion.providers.jedi",),
    "bracex": ("xoxo.syntax.braces",),
    "rich": ("xoxo.repl.display",),
    "jc": ("xoxo.runtime.jc_parse",),
    "yaml": ("xoxo.runtime.types",),
    "wcmatch": ("xoxo.runtime.expand",),
    "natsort": ("xoxo.runtime.expand",),
    "pygls": ("xoxo.lsp",),
    "lsprotocol": ("xoxo.lsp",),
}

# Modules that import no third-party package at all.
STDLIB_ONLY = ("xoxo.lsp.positions", "xoxo.lsp.tokens")

# Modules (or packages: their modules too) that only the listed modules may import;
# the modules of a package may also import each other.
RESTRICTED: dict[str, tuple[str, ...]] = {
    "xoxo.runtime.xonsh_aliases": ("xoxo.runtime.xonsh_backend",),
    "xoxo.runtime.xonsh_backend": ("xoxo.interpreter.startup",),
    "xoxo.runtime.xonsh_builtins": ("xoxo.runtime.xonsh_backend",),
    "xoxo.runtime.xonsh_env": ("xoxo.runtime.xonsh_backend",),
    "xoxo.runtime.xonsh_jobtable": (
        "xoxo.runtime.xonsh_aliases",
        "xoxo.runtime.xonsh_backend",
        "xoxo.runtime.xonsh_builtins",
    ),
    "xoxo.runtime.xonsh_shell": ("xoxo.runtime.xonsh_backend",),
    "xoxo.interpreter.builtins": ("xoxo.interpreter.startup",),
}


def _within(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(prefix + ".")


def _imported_modules(module: str, tree: ast.AST, *, is_package: bool) -> list[str]:
    """Absolute names of everything ``tree`` imports (relative imports resolved)."""
    package = module if is_package else module.rpartition(".")[0]
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                base = ".".join([*parts, base] if base else parts)
            names.append(base)
    return names


def violations(module: str, source: str, *, is_package: bool = False) -> list[str]:
    """Rule violations of one module, as readable messages."""
    allowed = next(
        (
            v
            for k, v in INTERNAL.items()
            if _within(module, k) and (k != "xoxo" or module == "xoxo")
        ),
        None,
    )
    if allowed is None:
        return [f"{module}: not covered by any layer rule"]
    found: list[str] = []
    for name in _imported_modules(module, ast.parse(source), is_package=is_package):
        top = name.partition(".")[0]
        if top == "xoxo":
            if name != "xoxo" and not any(_within(name, a) for a in allowed):
                found.append(f"{module} imports {name}")
            # a package is reserved with its modules, which may import one another
            key, owners = next(
                ((k, o) for k, o in RESTRICTED.items() if _within(name, k)), ("", ())
            )
            if owners and not any(_within(module, o) for o in (*owners, key)):
                found.append(
                    f"{module} imports {name}, reserved to {', '.join(owners)}"
                )
        elif module in STDLIB_ONLY and top not in sys.stdlib_module_names:
            found.append(
                f"{module} imports {name}, but takes the standard library only"
            )
        elif top in THIRD_PARTY:
            if not any(_within(module, m) for m in THIRD_PARTY[top]):
                found.append(f"{module} imports {name}")
        elif top not in sys.stdlib_module_names:
            found.append(f"{module} imports unknown third-party {name}")
    return found


def _modules() -> list[tuple[str, Path]]:
    paths = sorted((SRC / "xoxo").rglob("*.py"))
    return [(".".join(p.relative_to(SRC).with_suffix("").parts), p) for p in paths]


@pytest.mark.parametrize(("module", "path"), _modules())
def test_module_respects_layers(module: str, path: Path) -> None:
    is_package = module.endswith(".__init__")
    name = module.removesuffix(".__init__")
    if name == "xoxo.__main__":
        return  # the entry point
    assert violations(name, path.read_text(), is_package=is_package) == []


BAD_MODULES = [
    # (module, source, text expected in the single violation; "" = no violation)
    ("xoxo.syntax.bad", "import xonsh", "imports xonsh"),
    ("xoxo.syntax.bad", "from xoxo.runtime import x", "imports xoxo.runtime"),
    ("xoxo.syntax.bad", "from ..compiler import y", "imports xoxo.compiler"),
    ("xoxo.syntax.bad", "from . import x", ""),
    ("xoxo.runtime.ops", "import prompt_toolkit", "imports prompt_toolkit"),
    ("xoxo.runtime.ops", "import numpy", "unknown third-party numpy"),
    ("xoxo.runtime.ops", "from xoxo.compiler import x", "imports xoxo.compiler"),
    ("xoxo.completion.engine", "import prompt_toolkit", "imports prompt_toolkit"),
    ("xoxo.repl.loop", "import xonsh", "imports xonsh"),
    ("xoxo.repl.loop", "import xoxo.runtime.xonsh_backend", "reserved to"),
    ("xoxo.runtime.xonsh_backend", "from xoxo.runtime.ops import O", "imports xoxo"),
    ("xoxo.runtime.xonsh_backend", "import xonsh", ""),
    ("xoxo.repl.completer", "import prompt_toolkit", ""),
    ("xoxo.interpreter.colors", "import prompt_toolkit", ""),
    ("xoxo.interpreter.execute", "import xoxo.repl.loop", "imports xoxo.repl.loop"),
    ("xoxo.interpreter.execute", "import prompt_toolkit", "imports prompt_toolkit"),
    ("xoxo.completion.engine", "import xoxo.repl", "imports xoxo.repl"),
    ("xoxo.completion.engine", "import jedi", "imports jedi"),
    ("xoxo.completion.providers.python", "import jedi", "imports jedi"),
    ("xoxo.completion.providers.jedi", "import jedi", ""),
    ("xoxo.lsp.python", "import jedi", "imports jedi"),
    ("xoxo.lsp.python", "from xoxo.completion.providers import jedi", ""),
    ("xoxo.interpreter.startup", "import xoxo.runtime.xonsh_backend", ""),
    ("xoxo.repl.loop", "import xoxo.interpreter.builtins.help", "reserved to"),
    (
        "xoxo.interpreter.execute",
        "import xoxo.interpreter.builtins.source",
        "reserved to",
    ),
    ("xoxo.interpreter.builtins.source", "import xoxo.interpreter.execute", ""),
    ("xoxo.interpreter.startup", "import xoxo.interpreter.builtins", ""),
    ("xoxo.repl.loop", "import xoxo.runtime.xonsh_builtins", "reserved to"),
    ("xoxo.runtime.ops", "import xoxo.runtime.xonsh_jobtable", "reserved to"),
    ("xoxo.runtime.semantics", "import xonsh", "imports xonsh"),
    ("xoxo.runtime.semantics", "from xoxo.compiler import x", "imports xoxo.compiler"),
    ("xoxo.runtime.semantics", "import xoxo.runtime.pipeline", ""),
    ("xoxo.runtime.pipeline", "import xoxo.runtime.xonsh_backend", "reserved to"),
    ("xoxo.runtime.xonsh_backend", "import xoxo.runtime.xonsh_builtins", ""),
    ("xoxo.runtime.xonsh_builtins", "import xoxo.runtime.ops", "imports xoxo"),
    ("xoxo.runtime.xonsh_builtins", "import xonsh", ""),
    ("xoxo.runtime.xonsh_builtins", "import xoxo.runtime.command_builtin", ""),
    ("xoxo.runtime.command_builtin", "import xonsh", "imports xonsh"),
    ("xoxo.compiler.lower", "import ast\nfrom xoxo import __version__", ""),
    ("xoxo", "from xoxo.runtime.types import Result", ""),
    ("xoxo", "import xoxo.runtime.ops", "imports xoxo.runtime.ops"),
    ("xoxo", "import xoxo.repl", "imports xoxo.repl"),
    (
        "xoxo.lsp.server",
        "from xoxo.interpreter.startup import x",
        "imports xoxo.interpreter",
    ),
    ("xoxo.lsp.server", "import xoxo.repl.loop", "imports xoxo.repl.loop"),
    ("xoxo.lsp.server", "import xoxo.runtime.ops", "imports xoxo.runtime.ops"),
    ("xoxo.lsp.server", "import xonsh", "imports xonsh"),
    ("xoxo.lsp.server", "import prompt_toolkit", "imports prompt_toolkit"),
    ("xoxo.lsp.server", "import pygls", ""),
    ("xoxo.lsp.server", "from lsprotocol import types", ""),
    ("xoxo.lsp.positions", "import pygls", "standard library only"),
    ("xoxo.lsp.tokens", "import lsprotocol", "standard library only"),
    ("xoxo.lsp.tokens", "import bisect\nfrom xoxo.syntax.highlight import spans", ""),
    ("xoxo.completion.engine", "import xoxo.lsp.server", "imports xoxo.lsp.server"),
    ("xoxo.completion.engine", "import pygls", "imports pygls"),
    ("xoxo.cli", "import lsprotocol", "imports lsprotocol"),
    ("xoxo.unknown", "import xoxo.runtime.types", "not covered"),
]


@pytest.mark.parametrize(("module", "source", "fragment"), BAD_MODULES)
def test_fake_bad_modules_are_detected(module: str, source: str, fragment: str) -> None:
    found = violations(module, source)
    assert len(found) == (1 if fragment else 0)
    assert all(fragment in message for message in found)

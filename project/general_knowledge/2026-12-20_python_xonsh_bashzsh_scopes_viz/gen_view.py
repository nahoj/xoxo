import json

REACH_BADGES = {
    "lexical": "info",
    "module": "outline",
    "call": "neutral",
    "dynamic": "warning",
    "thread": "primary",
    "process": "danger",
    "child": "success",
    "copy": "success",
}


def rows(items):
    return [{"m": m, "reach": r, "what": w} for m, r, w in items]


python_rows = rows(
    [
        (
            "Assignment, del, for, with … as, import, def, class, match, :=",
            "lexical",
            "Bind in the current scope; local or not is decided at compile time",
        ),
        (
            "global, nonlocal",
            "lexical",
            "Point a function's name at the module or an enclosing function",
        ),
        (
            "Default arguments, functools.partial",
            "lexical",
            "Values fixed when the def or partial runs",
        ),
        ("Decorators", "lexical", "Rebind the decorated name"),
        ("Metaclass __prepare__", "lexical", "A custom mapping for one class body"),
        (
            "import, from m import * (__all__)",
            "module",
            "Bind into the importing module's globals",
        ),
        (
            "Module __getattr__ (PEP 562)",
            "module",
            "Fallback for m.x and from m import x",
        ),
        (
            "Per-module __builtins__ (any mapping, __missing__)",
            "module",
            "Last fallback for that module's code, or for one exec",
        ),
        (
            "exec / eval(code, globals, locals)",
            "call",
            "Chosen globals (a dict) and locals (any mapping); the top level reads locals like a class body",
        ),
        (
            "runpy.run_path(init_globals=…), code.interact(local=…), pdb",
            "call",
            "Run code over a namespace you give, or a frame's",
        ),
        (
            "str.format_map, string.Template, os.path.expandvars",
            "call",
            "Names resolved in a mapping you pass, or the env",
        ),
        (
            "func.__globals__ dict, __code__, cell.cell_contents, types.FunctionType(…, globals, …, closure)",
            "module",
            "Change what one function object sees",
        ),
        (
            "frame.f_locals (PEP 667, 3.13+)",
            "dynamic",
            "Write-through proxy: change a caller's locals",
        ),
        (
            "unittest.mock.patch, patch.object, patch.dict",
            "dynamic",
            "Set, then restore, for a block; the whole process sees it",
        ),
        (
            "contextvars: ContextVar, copy_context().run",
            "dynamic",
            "Per thread and asyncio task; copied when a task starts",
        ),
        ("threading.local", "thread", "One value per thread"),
        ("builtins.x = …", "process", "Every module, after its globals miss"),
        (
            "importlib.reload, sys.modules[name] = …",
            "process",
            "Re-run a module into its dict; replace a module for later imports",
        ),
        (
            "os.environ (putenv)",
            "process",
            "One mapping for all modules; children started without env= get it",
        ),
        (
            "subprocess.*(env=…), os.exec*e",
            "child",
            "The environment of one child, or of the program that replaces the process",
        ),
    ]
)

xonsh_rows = rows(
    [
        (
            "Bare names, @(…)",
            "lexical",
            "Python's scopes; at the prompt the globals are XSH.ctx",
        ),
        (
            "$X = v, del $X",
            "process",
            "Write the shared table, typed by the name's Var; all threads and later children",
        ),
        (
            "with @.env.swap(X=v)",
            "thread",
            "Set for the block in this thread only, restored on exit",
        ),
        (
            "swap(overlay=d)",
            "thread",
            "Push a live dict on the thread's overlay stack; DELETE_VAR masks a name",
        ),
        (
            "Callable alias env= parameter",
            "thread",
            "The alias's overlay: writes reach the commands it starts inline",
        ),
        ("$X=v cmd", "child", "Environment of one command"),
        (
            'Alias returning {"env": …} (return_what="command")',
            "child",
            "Environment of the command the alias returns",
        ),
        (
            "env.register / deregister (Var)",
            "process",
            "Type, conversions and default of a name",
        ),
        ("$UPDATE_OS_ENVIRON", "process", "Mirror env writes into os.environ"),
        ("aliases[name] = …, @aliases.register", "process", "Command names"),
        (
            "source file.xsh",
            "process",
            "Runs in XSH.ctx and the shared env, also when called from a function",
        ),
        (
            "source-bash, source-zsh, source-foreign",
            "process",
            "Copy another shell's env changes and functions (as aliases)",
        ),
        (
            "xonshrc, xontrib load",
            "process",
            "Run in XSH.ctx / import a module that edits env, aliases, events",
        ),
        ("xonsh script.xsh args", "call", "A fresh ctx; $ARGS and $ARG0… set"),
        ("import of a .xsh module", "module", "Own globals; $X reads the one env"),
    ]
)

sh_rows = rows(
    [
        (
            "name=value",
            "dynamic",
            "Sets the innermost visible variable (a caller's local if any), else a global; keeps its export flag",
        ),
        (
            "local, typeset, declare (in a function)",
            "dynamic",
            "A new variable until return; functions it calls see it",
        ),
        (
            "local -x (zsh); bash: a local of an exported name stays exported",
            "dynamic",
            "Exported local: children of this call and of its callees",
        ),
        (
            "zsh private (zsh/param/private)",
            "lexical",
            "Visible in the declaring function only, not in callees",
        ),
        (
            "zsh anonymous function () { … }",
            "dynamic",
            "A scope for locals, at any level",
        ),
        (
            "source / . file [args]",
            "dynamic",
            "Current shell and scope: the file sees the function's locals; bash sets $1… from args",
        ),
        ("eval", "dynamic", "Current scope"),
        ("NAME=v func_or_builtin", "dynamic", "Set for that call only"),
        (
            "local - (bash), setopt localoptions, emulate -L (zsh)",
            "dynamic",
            "Shell options restored at return",
        ),
        (
            "declare -n, ${!name} (bash); ${(P)name} (zsh)",
            "dynamic",
            "Reach a variable by its name",
        ),
        (
            "f args, set --, shift",
            "call",
            "Positional parameters: per call; callees don't see them",
        ),
        ("declare -g, typeset -g", "process", "A global, from inside a function"),
        ("unset, readonly, export -n (bash)", "process", "Remove, freeze, un-export"),
        ("{ …; }", "process", "Group in the current shell"),
        (
            "typeset -T (zsh; PATH/path)",
            "process",
            "Scalar and array views of one value",
        ),
        ("export, declare -x", "child", "Export flag: children get it"),
        ("set -a (allexport)", "child", "Every later assignment is exported"),
        (
            "NAME=v cmd, env VAR=v cmd, env -i, exec",
            "child",
            "Environment of one command, or of the program that replaces the shell",
        ),
        (
            "export -f (bash)",
            "child",
            "Functions to child bash, as BASH_FUNC_name%% variables",
        ),
        (
            "( … ), $( … ), <( … ), cmd &",
            "copy",
            "Child shell with every variable and function; its changes are discarded",
        ),
        (
            "Pipeline stages",
            "copy",
            "bash: each stage a subshell (last one in the shell with lastpipe); zsh: last stage in the shell",
        ),
    ]
)

compare_rows = [
    {
        "c": "Read a bare name",
        "py": "Locals → enclosing → globals → builtins, by the code's position",
        "xo": "As Python",
        "sh": "Innermost call's locals → callers' → globals",
    },
    {
        "c": "Read $X",
        "py": "",
        "xo": "Thread overlays → thread swaps → table → Var defaults",
        "sh": "Same as a bare name",
    },
    {
        "c": "A function's locals",
        "py": "Fixed at compile time; callees don't see them",
        "xo": "As Python",
        "sh": "Made at run time; callees see them",
    },
    {
        "c": "Values that follow calls",
        "py": "contextvars, mock.patch, f_locals",
        "xo": "@.env.swap, overlays (per thread)",
        "sh": "Every local (zsh private excepted)",
    },
    {
        "c": "What children get",
        "py": "os.environ, or env=",
        "xo": "Table + thread swaps + overlays, detyped (defaults left out)",
        "sh": "Exported variables",
    },
    {
        "c": "One command's env",
        "py": "subprocess(env=…)",
        "xo": "$X=v cmd",
        "sh": "NAME=v cmd",
    },
    {
        "c": "Run a file here",
        "py": "exec(code, g, l), runpy",
        "xo": "source (in XSH.ctx)",
        "sh": "source / . (in the caller's scope)",
    },
    {
        "c": "Isolated copy",
        "py": "os.fork, multiprocessing",
        "xo": "As Python",
        "sh": "( … ), $( … ), pipeline stages, &",
    },
    {
        "c": "Command names",
        "py": "",
        "xo": "aliases → $PATH",
        "sh": "alias → function → builtin → $PATH",
    },
    {
        "c": "Value types",
        "py": "Any object",
        "xo": "Any object, typed by Var; strings for children",
        "sh": "Strings, arrays, associative arrays, integers",
    },
]


def chain(ids_labels, edges, tones=None):
    tones = tones or {}
    nodes = []
    for i, l, *d in ids_labels:
        n = {"id": i, "label": l}
        if d:
            n["detail"] = d[0]
        if i in tones:
            n["tone"] = tones[i]
        nodes.append(n)
    es = []
    for e in edges:
        d = {"from": e[0], "to": e[1]}
        if len(e) > 2 and e[2]:
            d["tone"] = e[2]
        es.append(d)
    return {"nodes": nodes, "edges": es}


diagrams = {
    "py": chain(
        [
            ("fn", "Function, lambda, comprehension", "sorted at compile time"),
            ("loc", "Fast locals", "slots, not a dict"),
            ("encl", "Enclosing cells", "nonlocal"),
            ("top", "Module top"),
            ("clsname", "Class body"),
            ("ann", "Annotation scope", "3.12+"),
            ("execname", "exec(code, g, l)"),
            ("clsns", "Class namespace", "__prepare__; not methods"),
            ("execl", "Mapping l", "not its functions"),
            ("glob", "Module globals", "a dict; exec: g"),
            ("blt", "Builtins", "__builtins__"),
        ],
        [
            ("fn", "loc", "warning"),
            ("fn", "encl", "warning"),
            ("fn", "glob", "warning"),
            ("top", "glob"),
            ("clsname", "clsns"),
            ("ann", "clsns"),
            ("clsns", "encl"),
            ("clsns", "glob"),
            ("execname", "execl"),
            ("execl", "glob"),
            ("glob", "blt"),
        ],
        {"glob": "info", "clsns": "info", "execl": "info", "fn": "warning"},
    ),
    "xo": chain(
        [
            ("ov", "Overlays", "this thread, innermost first"),
            ("sw", "swap() values", "this thread"),
            ("d", "Table _d", "whole process"),
            ("defs", "Var defaults", "153 registered settings"),
            (
                "child",
                "Environment of started programs",
                "text only, built at each start",
            ),
        ],
        [
            ("ov", "sw"),
            ("sw", "d"),
            ("d", "defs"),
            ("ov", "child", "success"),
            ("sw", "child", "success"),
            ("d", "child", "success"),
        ],
        {"ov": "warning", "sw": "warning", "d": "danger", "child": "success"},
    ),
    "sh": chain(
        [
            ("cur", "Current function's locals"),
            ("callers", "Callers' locals", "outward, one call at a time"),
            ("glob", "Global shell variables", "exported or not"),
            ("priv", "zsh private", "seen in the declaring function only"),
            ("fn", "Functions, aliases, options"),
            (
                "child",
                "Environment of started programs",
                "exported variables only, as text",
            ),
            ("sub", "Subshell ( … ), $( … ), stage, &", "a child shell"),
            ("lost", "Its changes", "discarded when it ends"),
        ],
        [
            ("priv", "cur"),
            ("cur", "callers"),
            ("callers", "glob"),
            ("cur", "child", "success"),
            ("callers", "child", "success"),
            ("glob", "child", "success"),
            ("cur", "sub", "info"),
            ("callers", "sub", "info"),
            ("glob", "sub", "info"),
            ("fn", "sub", "info"),
            ("sub", "lost", "danger"),
        ],
        {
            "cur": "warning",
            "callers": "warning",
            "glob": "danger",
            "child": "success",
            "sub": "info",
            "lost": "danger",
        },
    ),
}

reach_legend = (
    "**Reach:** lexical = where the code is written · module = one module · call = one call you make · "
    "dynamic = while a call runs · thread · process · child = child processes · copy = a child shell with a copy of everything"
)


def table(tid, path):
    return {
        "id": tid,
        "component": "Table",
        "rows": {"@path": path},
        "columns": [
            {"field": "m", "label": "Mechanism"},
            {"field": "reach", "label": "Reach", "badges": REACH_BADGES},
            {"field": "what", "label": "Effect"},
        ],
    }


LEGENDS = {
    "py": "Amber arrow: the compiler picks one of these for each name, once; there is no fallback between them at run time. Grey arrow: at run time, if the name isn't here, look next there. ",
    "xo": "Grey arrow: if the name isn't here, look next there. Green arrow: goes into the environment of started programs.",
    "sh": "Grey arrow: if the name isn't here, look next there. Green arrow: goes into the environment of started programs. Blue arrow: copied into a subshell. Red arrow: thrown away.",
}


EXTRA = {"xo": ["acc_xo"]}

XO_EXAMPLES = [
    (
        "Overlays",
        """def _greet(args, env):
    env["WHO"] = "world"      # this call's overlay, this thread only
    echo hello $WHO           # hello world
    bash -c 'echo $WHO'       # world: started programs get it
aliases["greet"] = _greet
greet
"WHO" in @.env                # False: the overlay is gone""",
    ),
    (
        "swap() values",
        """with @.env.swap(LANG="C"):   # this thread only
    locale | head -1          # LANG=C
locale | head -1              # the previous value is back""",
    ),
    (
        "Table _d",
        """$EDITOR = "vim"               # every thread, every later command
$PATH.append("~/bin")         # typed by its Var: $PATH is an EnvPath
del $EDITOR""",
    ),
    (
        "Var defaults",
        """$XONSH_SHOW_TRACEBACK         # False: a default, never set
"XONSH_SHOW_TRACEBACK" in @.env   # True
env | grep XONSH_SHOW_TRACEBACK   # nothing: defaults aren't passed on""",
    ),
    (
        "Environment of started programs",
        """$PATH                         # EnvPath(['/usr/bin', '/bin'])
env | grep '^PATH='           # PATH=/usr/bin:/bin, as text
$X=1 env | grep '^X='         # X=1, for this one command""",
    ),
]


def diagram_card(key, title):
    return [
        {
            "id": f"card_{key}",
            "component": "Card",
            "title": title,
            "size": "sm",
            "child": f"cc_{key}",
        },
        {
            "id": f"cc_{key}",
            "component": "Column",
            "gap": "sm",
            "children": [f"lg_{key}", f"dg_{key}"] + EXTRA.get(key, []),
        },
        {
            "id": f"lg_{key}",
            "component": "Text",
            "variant": "caption",
            "text": LEGENDS[key],
        },
        {
            "id": f"dg_{key}",
            "component": "Diagram",
            "direction": "down",
            "nodes": {"@path": f"/diagrams/{key}/nodes"},
            "edges": {"@path": f"/diagrams/{key}/edges"},
        },
    ]


components = [
    {"id": "root", "component": "Column", "gap": "md", "children": ["intro", "tabs"]},
    {
        "id": "intro",
        "component": "Text",
        "text": "Python and xonsh's bare names are **lexical**; shell variables are **dynamic** (callees see a caller's locals). xonsh's `$X` is one process table with per-thread layers on top.",
    },
    {
        "id": "tabs",
        "component": "Tabs",
        "tabs": [
            {"title": "Lookup chains", "child": "chains"},
            {"title": "Side by side", "child": "cmp_col"},
            {"title": "Python", "child": "py_col"},
            {"title": "xonsh", "child": "xo_col"},
            {"title": "bash / zsh", "child": "sh_col"},
        ],
    },
    {
        "id": "chains",
        "component": "Grid",
        "columns": 1,
        "gap": "md",
        "children": ["card_py", "card_xo", "card_sh"],
    },
    *diagram_card("py", "Python: a bare name"),
    *diagram_card("xo", "xonsh: $X"),
    *diagram_card("sh", "bash / zsh: $x"),
    {
        "id": "acc_xo",
        "component": "Accordion",
        "multiple": True,
        "value": [],
        "sections": [
            {"title": t, "child": f"ex_xo_{i}"} for i, (t, _) in enumerate(XO_EXAMPLES)
        ],
    },
    *[
        {
            "id": f"ex_xo_{i}",
            "component": "Markdown",
            "markdown": {"@path": f"/xo_examples/{i}"},
        }
        for i in range(len(XO_EXAMPLES))
    ],
    {"id": "cmp_col", "component": "Column", "gap": "sm", "children": ["cmp"]},
    {
        "id": "cmp",
        "component": "Table",
        "rows": {"@path": "/compare"},
        "columns": [
            {"field": "c", "label": "Concept"},
            {"field": "py", "label": "Python"},
            {"field": "xo", "label": "xonsh"},
            {"field": "sh", "label": "bash / zsh"},
        ],
    },
    {
        "id": "py_col",
        "component": "Column",
        "gap": "sm",
        "children": ["legend_py", "t_py"],
    },
    {
        "id": "legend_py",
        "component": "Text",
        "variant": "caption",
        "text": reach_legend,
    },
    table("t_py", "/python"),
    {
        "id": "xo_col",
        "component": "Column",
        "gap": "sm",
        "children": ["legend_xo", "t_xo"],
    },
    {
        "id": "legend_xo",
        "component": "Text",
        "variant": "caption",
        "text": reach_legend + " · Python mode also has every Python mechanism.",
    },
    table("t_xo", "/xonsh"),
    {
        "id": "sh_col",
        "component": "Column",
        "gap": "sm",
        "children": ["legend_sh", "t_sh"],
    },
    {
        "id": "legend_sh",
        "component": "Text",
        "variant": "caption",
        "text": reach_legend,
    },
    table("t_sh", "/sh"),
]

msg = [
    {
        "version": "1.0",
        "createSurface": {
            "surfaceId": "scopes-inventory",
            "catalogId": "https://jetbrains.com/air/genui/v2",
            "components": components,
            "dataModel": {
                "diagrams": diagrams,
                "compare": compare_rows,
                "python": python_rows,
                "xo_examples": ["```python\n" + c + "\n```" for _, c in XO_EXAMPLES],
                "xonsh": xonsh_rows,
                "sh": sh_rows,
            },
        },
    }
]

if __name__ == "__main__":
    with open("view.json", "w") as f:
        json.dump(msg, f, ensure_ascii=False, indent=1)

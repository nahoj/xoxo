"""The names generated code uses (ARCHITECTURE.md §9.4, §10.1).

The compiler does not import the runtime. ``tests/compiler/test_abi.py`` checks that
``runtime.ops.Ops`` has every name listed here.
"""

OPS = "__xoxo__"  # the ``Ops`` instance, bound in every execution namespace

CMD = "cmd"
RUN = "run"
WORD = "word"
REDIR = "redir"
LAST = "last"
CAPTURE = "capture"
SUBSHELL = "subshell"
CHECK = "check"
DISPLAY = "display"
ENV = "env"  # an attribute: the typed environment, subscripted by `$NAME`

METHODS = (CMD, RUN, WORD, REDIR, LAST, CAPTURE, SUBSHELL, CHECK, DISPLAY)
ATTRIBUTES = (ENV,)

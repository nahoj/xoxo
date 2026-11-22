"""The names generated code uses (ARCHITECTURE.md §9.4, §10.1).

The compiler does not import the runtime. ``tests/compiler/test_abi.py`` checks that
``runtime.ops.Ops`` has every name listed here.
"""

OPS = "__xoxo__"  # the ``Ops`` instance, bound in every execution namespace
SESSION = "__xoxo_at__"  # the object `@.` stands for, bound next to it

CMD = "cmd"
RUN = "run"
FEED = "feed"
WORD = "word"
REDIR = "redir"
LAST = "last"
CAPTURE = "capture"
RESULT = "result"
START = "start"
SUBSHELL = "subshell"
BLOCK = "block"
CHECK = "check"
TEXT = "text"
DISPLAY = "display"
ENV = "env"  # an attribute: the typed environment, subscripted by `$NAME`

# Names that stand for syntax in the text handed to `ast.parse` (A§9.2). Never in the
# lowered code: the value pipe lowering replaces them.
PIPE_SENTINELS = {"|>": "__xoxo_vp__", "<|": "__xoxo_lp__", "|$": "__xoxo_up__"}
IT = "__xoxo_it__"  # `.name` as a function side: the value, `it`, before the dot
PAREN = "__xoxo_paren__"  # a grouping bracket that holds a value pipe

METHODS = (
    CMD,
    RUN,
    FEED,
    WORD,
    REDIR,
    LAST,
    CAPTURE,
    RESULT,
    START,
    SUBSHELL,
    BLOCK,
    CHECK,
    TEXT,
    DISPLAY,
)
ATTRIBUTES = (ENV,)

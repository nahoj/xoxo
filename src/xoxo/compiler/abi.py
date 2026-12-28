"""The names generated code uses.

The compiler does not import the runtime. ``tests/compiler/test_abi.py`` checks that
``runtime.ops.Ops`` has every name listed here.
"""

OPS = "__xoxo__"  # the ``Ops`` instance, bound in every execution namespace
SESSION = "__xoxo_at__"  # the object `@.` stands for, bound next to it
# The parameter of a subshell's body that gives the locals around of what it binds.
OUTER = "__xoxo_outer__"

CMD = "cmd"
TEST = "test"  # `[[ … ]]`: the command that runs it in bash
RUN = "run"
FEED = "feed"
WORD = "word"
GLOB = "glob"  # `g"…"`: the paths that a g-string matches
REDIR = "redir"
LAST = "last"
RESET = "reset"
CAPTURE = "capture"
PROCSUB = "procsub"  # `<(L)`: the path of a temp file that holds what L writes
RESULT = "result"
UNCAPTURED = "uncaptured"
START = "start"
STAGE = "stage"  # a subshell or a group as an element of a pipeline
SUBSHELL = "subshell"
BLOCK = "block"
CHECK = "check"
REDIRECTED = "redirected"  # the redirections of a `{ … }` lowered inline
TEXT = "text"
DISPLAY = "display"
PATH = "path"  # `p"…"`: the path that a p-string stands for
ENV = "env"  # an attribute: the typed environment, subscripted by `$NAME`
UNSET = "unset"  # after `del x` of a global or of a subshell's local
ONE_WORD = "one_word"  # the value of `NAME=word` alone
ASSIGNED = "assigned"  # `NAME=word` as an operand: a success
ASSIGN = "assign"  # its assignment, for a name that has no Python global
EXPORTS = "exports"  # around the body of a function that exports a local
EXPORT = "export"  # after `$NAME = v` of a local
BEFORE = "before"  # before `local -x NAME = v`: the local that `v` reads
EXPORT_NAME = "export_name"  # `export NAME` where no local is `NAME`
HIDES = "hides"  # whether a read of a global is `READ`'s
READ = "read"  # a global as an export has it
# In a subshell's body (``subshells``):
INHERIT = "inherit"  # at its start: its locals get their outside values
MAYBE = "maybe"  # one of them in `${NAME:-d}`, which may have none
OWN = "own"  # a local of a function around: in a subshell, the layers first
OWN_ENV = "own_env"  # the same, read as `$NAME`
OWN_PART = "own_part"  # the same, in a word
SEED = "seed"  # before `$NAME += …` of it
DROP = "drop"  # `del $NAME` of it
# A global of the namespace, not a method: how many exports are active
# (``runtime.variables``).
LAYERS = "__xoxo_n__"

# The function a string alias's module defines, and its one parameter: the words that
# the command that names the alias adds.
ALIAS = "__xoxo_alias__"
ALIAS_ARGS = "__xoxo_args__"

# Names that stand for syntax in the text handed to `ast.parse`. Never in the
# lowered code: the value pipe lowering replaces them.
PIPE_SENTINELS = {"|>": "__xoxo_vp__", "<|": "__xoxo_lp__", "|$": "__xoxo_up__"}
DOTTED = "__xoxo_dot__"  # `.name` as a function side: the value, before the dot
PAREN = "__xoxo_paren__"  # a grouping bracket that holds a value pipe

METHODS = (
    CMD,
    TEST,
    RUN,
    FEED,
    WORD,
    GLOB,
    REDIR,
    LAST,
    RESET,
    CAPTURE,
    PROCSUB,
    RESULT,
    UNCAPTURED,
    START,
    STAGE,
    SUBSHELL,
    BLOCK,
    REDIRECTED,
    CHECK,
    TEXT,
    DISPLAY,
    PATH,
    UNSET,
    ONE_WORD,
    ASSIGNED,
    ASSIGN,
    EXPORTS,
    EXPORT,
    BEFORE,
    EXPORT_NAME,
    HIDES,
    READ,
    INHERIT,
    MAYBE,
    OWN,
    OWN_ENV,
    OWN_PART,
    SEED,
    DROP,
)
ATTRIBUTES = (ENV,)

from xoxo.compiler import abi
from xoxo.runtime.ops import Ops
from xoxo.runtime.variables import COUNT

# Names that are not the name of an `Ops` member: the instance, the lists, and the
# sentinels that only stand in the text handed to `ast.parse`.
NOT_OPS_NAMES = (
    "OPS",
    "ALIAS",
    "ALIAS_ARGS",
    "SESSION",
    "OUTER",
    "METHODS",
    "ATTRIBUTES",
    "PIPE_SENTINELS",
    "DOTTED",
    "PAREN",
    "LAYERS",
)


def test_the_runtime_keeps_the_global_that_the_guard_reads() -> None:
    assert abi.LAYERS == COUNT


def test_every_abi_method_exists_on_ops() -> None:
    assert abi.METHODS
    for name in abi.METHODS:
        assert callable(getattr(Ops, name)), name


def test_every_abi_attribute_exists_on_ops() -> None:
    for name in abi.ATTRIBUTES:
        assert isinstance(getattr(Ops, name), property), name


def test_every_method_constant_is_listed() -> None:
    constants = {
        value
        for name, value in vars(abi).items()
        if name.isupper() and name not in NOT_OPS_NAMES
    }
    assert constants == {*abi.METHODS, *abi.ATTRIBUTES}

from xoxo.compiler import abi
from xoxo.runtime.ops import Ops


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
        if name.isupper() and name not in ("OPS", "METHODS", "ATTRIBUTES")
    }
    assert constants == {*abi.METHODS, *abi.ATTRIBUTES}

from typing import Any

from operations.core import Operation

OperationClass = type[Operation[Any, Any]]

_registered: dict[str, OperationClass] = {}


def register[T: OperationClass](op: T) -> T:
    """Marks an operation as callable over the API (and, from M10, by agents)."""
    if op.name in _registered:
        raise ValueError(f"Operation {op.name} is registered twice.")
    _registered[op.name] = op
    return op


def registered_operations() -> list[OperationClass]:
    return sorted(_registered.values(), key=lambda op: op.name)

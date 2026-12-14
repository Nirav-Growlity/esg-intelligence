"""OpenAPI names a schema by its class name, so two different shapes under one name would
silently share one component and the generated client would send the wrong body."""

import config.api  # noqa: F401  (imports every app's operations)
from operations.registry import registered_operations


def test_operation_schemas_with_the_same_name_have_the_same_shape() -> None:
    seen: dict[str, tuple[str, dict[str, object]]] = {}
    clashes = []
    for op in registered_operations():
        for model in (op.input, op.output):
            shape = model.model_json_schema()
            first = seen.setdefault(model.__name__, (op.name, shape))
            if first[1] != shape:
                clashes.append(f"{model.__name__}: {first[0]} and {op.name}")

    assert clashes == []

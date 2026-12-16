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


def test_schemas_with_the_same_name_have_the_same_shape() -> None:
    """Ninja keeps one schema per class name, so two shapes under one name break the client."""
    from config.api import api

    api.get_openapi_schema()  # mounts the nested routers
    seen: dict[str, tuple[str, object]] = {}
    clashes = set()
    for _prefix, router in api._routers:
        for path, view in router.path_operations.items():
            for operation in view.operations:
                for wrapper in (operation.response_models or {}).values():
                    if wrapper is None:
                        continue
                    defs = wrapper.model_json_schema(ref_template="{model}").get("$defs", {})
                    for name, shape in defs.items():
                        first = seen.setdefault(name, (path, shape))
                        if first[1] != shape:
                            clashes.add(f"{name}: {first[0]} and {path}")

    assert sorted(clashes) == []

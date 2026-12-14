from ninja import Schema as NinjaSchema
from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


class Schema(NinjaSchema):
    """Base for every API schema: snake_case in Python, camelCase on the wire."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

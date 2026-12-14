from django.apps import apps
from django.conf import settings

from core.db import UUIDv7


def test_every_model_uses_a_uuidv7_primary_key() -> None:
    models = [m for name in settings.LOCAL_APPS for m in apps.get_app_config(name).get_models()]

    wrong = [m.__name__ for m in models if not isinstance(m._meta.pk.db_default, UUIDv7)]

    assert models
    assert wrong == []

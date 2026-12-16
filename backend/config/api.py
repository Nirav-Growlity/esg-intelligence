from importlib import import_module
from importlib.util import find_spec

from django.conf import settings
from django.utils.module_loading import autodiscover_modules
from ninja import Router

from operations.http import build_api
from operations.registry import registered_operations

# Writes: each app registers its operations in <app>/operations.py.
autodiscover_modules("operations")
# Reads: each app may expose a `router` in <app>/api.py, mounted at /<app>. Anything that saves is
# an operation; a POST here (ghg validate) only reads. Agent write limits key on the operation
# registry, never on the HTTP method.
read_routers: dict[str, Router] = {
    app: import_module(f"{app}.api").router
    for app in settings.LOCAL_APPS
    # core.api is the root router (health, csrf), which build_api mounts at /.
    if app != "core" and find_spec(f"{app}.api") is not None
}

api = build_api(registered_operations(), read_routers=read_routers)

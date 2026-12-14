from django.utils.module_loading import autodiscover_modules

from operations.http import build_api
from operations.registry import registered_operations

# Each app registers its operations in <app>/operations.py.
autodiscover_modules("operations")

api = build_api(registered_operations())

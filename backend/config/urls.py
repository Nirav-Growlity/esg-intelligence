from django.conf import settings
from django.urls import URLPattern, URLResolver, path, re_path

from config.api import api
from core.views import spa_index

urlpatterns: list[URLPattern | URLResolver] = [
    path("api/v1/", api.urls),
]
if settings.FRONTEND_DIST:
    urlpatterns.append(re_path(r"^(?!api/|static/).*$", spa_index))

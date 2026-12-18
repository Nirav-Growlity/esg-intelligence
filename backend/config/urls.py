from django.conf import settings
from django.urls import URLPattern, URLResolver, include, path, re_path

from config.api import api
from core.views import spa_index

api_patterns, app_name, namespace = api.urls
for pattern in api_patterns:
    # ATOMIC_REQUESTS opens a transaction before the view runs, so a down database would
    # answer 500 instead of the health check's 503.
    if isinstance(pattern, URLPattern) and pattern.name == "health":
        pattern.callback._non_atomic_requests = {"default"}  # type: ignore[attr-defined]

urlpatterns: list[URLPattern | URLResolver] = [
    path("api/v1/", (api_patterns, app_name, namespace)),
    # Sign-in, codes and password reset: allauth headless, cut down (accounts/auth_urls.py).
    path("api/auth/", include("accounts.auth_urls")),
    # Outside agents: the MCP endpoint and the OAuth server they sign in through.
    path("", include("agents.urls")),
]
if settings.FRONTEND_DIST:
    urlpatterns.append(re_path(r"^(?!api/|static/|identity/|\.well-known/|mcp$).*$", spa_index))

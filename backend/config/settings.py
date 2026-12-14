import importlib.util
from pathlib import Path

import structlog

from config.env import Env

env = Env()  # values come from the environment

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = env.django_secret_key
DEBUG = env.django_debug
# Development-only endpoints: the OpenAPI schema and docs page at /api/v1/docs (the frontend
# client is generated from the export) and the M0 sandbox operation.
DEV_ENDPOINTS = DEBUG
ALLOWED_HOSTS = env.django_allowed_hosts
CSRF_TRUSTED_ORIGINS = env.django_csrf_trusted_origins

# Every Django app we own; CI requires an AGENTS.md in each.
LOCAL_APPS = ["core", "operations", "sandbox"]
INSTALLED_APPS = [
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "django_structlog",
    "ninja",
    *LOCAL_APPS,
]
# Migration tooling is a dev dependency, absent from the production image.
for dev_app in ("django_linear_migrations", "django_migration_linter"):
    if importlib.util.find_spec(dev_app):
        INSTALLED_APPS.append(dev_app)

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django_structlog.middlewares.RequestMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.ApiProblemMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

_db = env.database_url.hosts()[0]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": (env.database_url.path or "/").lstrip("/"),
        "USER": _db["username"] or "",
        "PASSWORD": _db["password"] or "",
        "HOST": _db["host"] or "",
        "PORT": str(_db["port"] or 5432),
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# In the production image the built SPA lives here and WhiteNoise serves it from "/".
FRONTEND_DIST = Path(env.frontend_dist) if env.frontend_dist else None
if FRONTEND_DIST:
    WHITENOISE_ROOT = FRONTEND_DIST
    WHITENOISE_INDEX_FILE = True
# Content-hashed names, cacheable forever: Vite's assets/name-<hash>.ext and the manifest's
# static/name.<hash>.ext. Setting this replaces WhiteNoise's default, so it covers both.
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/(assets/.+-[\w-]{8,}|static/.+\.[0-9a-f]{12})\.\w+$"
STORAGES = {
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

CSRF_COOKIE_NAME = "csrftoken"
CSRF_HEADER_NAME = "HTTP_X_CSRFTOKEN"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    # TLS ends at the host's proxy or load balancer (ADR 0009).
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health$"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

NINJA_PAGINATION_PER_PAGE = 50

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.filter_by_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "structured": {
            "()": structlog.stdlib.ProcessorFormatter,
            "processor": (
                structlog.processors.JSONRenderer()
                if env.log_format == "json"
                else structlog.dev.ConsoleRenderer()
            ),
        },
    },
    "handlers": {"stdout": {"class": "logging.StreamHandler", "formatter": "structured"}},
    "root": {"handlers": ["stdout"], "level": "INFO"},
    "loggers": {"django_structlog": {"level": "INFO"}},
}

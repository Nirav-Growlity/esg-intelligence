import importlib.util
from pathlib import Path

import structlog

from config.env import Env

env = Env()  # values come from the environment

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = env.django_secret_key
DEBUG = env.django_debug
# Development-only endpoints: the OpenAPI schema and docs page at /api/v1/docs (the frontend
# client is generated from the export).
DEV_ENDPOINTS = DEBUG
ALLOWED_HOSTS = env.django_allowed_hosts
CSRF_TRUSTED_ORIGINS = env.django_csrf_trusted_origins

# Every Django app we own; CI requires an AGENTS.md in each.
LOCAL_APPS = [
    "core",
    "tenancy",
    "operations",
    "orgs",
    "accounts",
    "audit",
    "geo",
    "sites",
    "factors",
    "ghg",
    "approvals",
    "dashboard",
    "intensity",
    "reports",
    "files",
    "notifications",
    "legacy",
    "agents",
    "documents",
    "assistant",
]
INSTALLED_APPS = [
    "whitenoise.runserver_nostatic",
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "django_structlog",
    "ninja",
    "allauth",
    "allauth.account",
    "allauth.headless",
    "allauth.idp.oidc",
    "procrastinate.contrib.django",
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
    "django.contrib.sessions.middleware.SessionMiddleware",
    "accounts.sessions.SessionLimitMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "tenancy.middleware.ScopeResetMiddleware",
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
        # Every request runs in one transaction, so the org scope set by API auth covers its
        # reads as well as its writes, and ends with the request (tenancy/AGENTS.md).
        "ATOMIC_REQUESTS": True,
    }
}
DATABASE_APP_ROLE = env.database_app_role

# Models outside our apps declare their tenancy here (tenancy/kinds.py).
TENANCY_THIRD_PARTY = {
    "contenttypes.contenttype": "global",
    "auth.permission": "global",
    "auth.group": "global",
    "auth.group_permissions": "global",
    "sessions.session": "global",
    "account.emailaddress": "identity",
    "account.emailconfirmation": "global",
    # Agent sign-in (agents/AGENTS.md). A bearer token is looked up before anyone is known, so
    # no scope could guard these; tokens and codes are stored only as hashes.
    "allauth_idp_oidc.client": "global",
    "allauth_idp_oidc.token": "global",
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

# --- Accounts and sign-in (ADR 0010) ---
# Emails are unique case-insensitively, by a constraint on Lower(email) (accounts.User), which
# the field-level check can't see.
SILENCED_SYSTEM_CHECKS = ["auth.W004"]
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["accounts.backends.Backend"]
# Argon2id for every new hash (ADR 0026). The rest only verify, and Django re-hashes with the
# first at the next sign-in: PBKDF2 from before the ADR, and the hashes imported from today's
# app (accounts/hashers.py).
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "accounts.hashers.LegacyBcryptHasher",
    "accounts.hashers.LegacySha256Hasher",
]
# The server rule is 8 to 128 characters (auth-and-permissions.md); the reset, invite and settings
# forms add the capital, digit and special-character rule (accounts/passwords.py).
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "accounts.passwords.MaximumLengthValidator", "OPTIONS": {"max_length": 128}},
]
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# "Keep me signed in": 7 days without activity, renewed on each signed-in request.
SESSION_COOKIE_AGE = 7 * 24 * 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
# Rate limits for sign-in, codes and resets are shared by every server process.
# Agent call limits share it too; Django's default of 300 entries would cull sign-in counts
# early.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache",
        "OPTIONS": {"MAX_ENTRIES": 10_000},
    }
}

ACCOUNT_ADAPTER = "accounts.adapter.AccountAdapter"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
ACCOUNT_PREVENT_ENUMERATION = True
ACCOUNT_LOGIN_ON_PASSWORD_RESET = False
ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_TIMEOUT = 10 * 60
ACCOUNT_LOGIN_BY_CODE_MAX_ATTEMPTS = 5
ACCOUNT_LOGIN_BY_CODE_FORMAT = {"length": 6, "numeric": True, "dashed": False}
ACCOUNT_PASSWORD_RESET_TOKEN_GENERATOR = "accounts.links.ResetTokenGenerator"  # noqa: S105
ACCOUNT_RATE_LIMITS = {
    "login": "30/m/ip",
    "login_failed": "10/m/ip,5/5m/key",
    "request_login_code": "20/m/ip,3/m/key",
    "reset_password": "20/m/ip,5/m/key",
    "reset_password_from_key": "20/m/ip",
}
HEADLESS_ONLY = True
HEADLESS_CLIENTS = ("browser",)
HEADLESS_FRONTEND_URLS = {
    "account_reset_password_from_key": f"{env.app_url}/reset-password/{{key}}",
    "account_reset_password": f"{env.app_url}/reset-password",
    "account_signup": f"{env.app_url}/login",
}
APP_URL = env.app_url

# --- Outside agents: OAuth sign-in on behalf of a person (agents/AGENTS.md, ADR 0025) ---
IDP_OIDC_ADAPTER = "agents.idp.IdpAdapter"
# Required in production (`check --deploy`); with DEBUG on, agents.idp makes one per process.
IDP_OIDC_PRIVATE_KEY = env.agent_signing_key
# Clients identify by the URL of their metadata document, on hosts Growlity trusts; nobody
# registers clients through the API.
IDP_OIDC_CIMD_ENABLED = True
IDP_OIDC_CIMD_ALLOWED_HOSTS = env.agent_client_hosts
IDP_OIDC_DCR_ENABLED = False
IDP_OIDC_SCOPE_CHOICES = [
    ("ghg:read", "Read GHG sites, forms and entries"),
    ("ghg:propose", "Propose GHG entries for you to confirm"),
]
IDP_OIDC_DEFAULT_SCOPES = ["ghg:read"]
IDP_OIDC_CIMD_DEFAULT_SCOPES = ["ghg:read"]
IDP_OIDC_ACCESS_TOKEN_EXPIRES_IN = 60 * 60
IDP_OIDC_REFRESH_TOKEN_EXPIRES_IN = 30 * 24 * 60 * 60
IDP_OIDC_ROTATE_REFRESH_TOKEN = True
# The authorize step needs a signed-in browser; the SPA signs in and comes back.
LOGIN_URL = f"{env.app_url}/login"
TRUSTED_PROXY_HOPS = env.trusted_proxy_hops
# ICU message files shared with the frontend (ADR 0004, C1).
MESSAGES_DIR = Path(env.messages_dir) if env.messages_dir else BASE_DIR.parent / "messages"

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": env.email_host,
            "port": env.email_port,
            "username": env.email_host_user,
            "password": env.email_host_password,
            "use_tls": env.email_use_tls,
            # Operations send inside their transaction (accounts.mail.send_now); a stalled
            # server must not hold its row locks for long.
            "timeout": 10,
        },
    }
}
DEFAULT_FROM_EMAIL = env.default_from_email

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
# Reading request.user outside the request's transaction would skip the tenancy scope.
DJANGO_STRUCTLOG_USER_ID_FIELD = None

# Reports (ADRs 0020 to 0022).
GOTENBERG_URL = env.gotenberg_url
REPORT_PRINT_DIR = env.report_print_dir or None
STORAGE = {
    "endpoint_url": env.storage_endpoint_url,
    "public_endpoint_url": env.storage_public_endpoint_url or env.storage_endpoint_url,
    "bucket": env.storage_bucket,
    "access_key": env.storage_access_key,
    "secret_key": env.storage_secret_key,
    "region": env.storage_region,
}
LEGACY_STORAGE = {
    "endpoint_url": env.legacy_storage_endpoint_url,
    "public_endpoint_url": env.legacy_storage_endpoint_url,
    "bucket": env.legacy_storage_bucket,
    "access_key": env.legacy_storage_access_key,
    "secret_key": env.legacy_storage_secret_key,
    "region": env.legacy_storage_region,
}
REPORT_AI = {
    "claude_api_key": env.claude_api_key,
    "claude_model": env.claude_model,
    "openai_api_key": env.openai_api_key,
    "cover_planner_model": env.openai_cover_planner_model,
    "cover_image_model": env.openai_cover_image_model,
}

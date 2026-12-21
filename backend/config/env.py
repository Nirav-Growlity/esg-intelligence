from typing import Annotated, Literal

from pydantic import PostgresDsn, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Env(BaseSettings):
    """Every setting that varies between machines. Names are listed in .env.example."""

    # Blank values (as left by copying .env.example) mean "use the default".
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    django_secret_key: str
    django_debug: bool = False
    django_allowed_hosts: Annotated[list[str], NoDecode] = []
    django_csrf_trusted_origins: Annotated[list[str], NoDecode] = []
    # The role the app serves as (no table ownership, subject to RLS). Migrations connect as the
    # owner role instead, through MIGRATE_DATABASE_URL in place of DATABASE_URL.
    database_url: PostgresDsn
    database_app_role: str = "esg_app"
    log_format: Literal["json", "console"] = "json"
    frontend_dist: str = ""
    messages_dir: str = ""
    # Address the SPA is served from; links in mails point here.
    # Reverse proxies in front of the app; 0 takes the client address from the socket.
    trusted_proxy_hops: int = 0
    app_url: str = "http://localhost:5173"
    email_host: str = "localhost"
    email_port: int = 1025
    email_host_user: str = ""
    email_host_password: str = ""
    email_use_tls: bool = False
    # Quoted: an unquoted "." in the display name is rejected by the SMTP backend.
    default_from_email: str = '"ESGtech.ai" <no-reply@esgtech.ai>'
    # PDF rendering (ADR 0005 D7). Reachable only inside the compose network.
    gotenberg_url: str = "http://localhost:3000"
    # The built dashboard print entry (default: frontend/dist-print in the repository).
    report_print_dir: str = ""
    # Object storage, S3 API (R2 in production, RustFS locally; ADR 0020). The public endpoint
    # signs download links when the browser reaches storage at another address than the app.
    storage_endpoint_url: str = ""
    storage_public_endpoint_url: str = ""
    storage_bucket: str = ""
    storage_access_key: str = ""
    storage_secret_key: str = ""
    storage_region: str = "auto"
    # Today's bucket, read once by `copy_legacy_objects` at cut-over (ADR 0026). No bucket means
    # the objects are already in the app's bucket under the same keys, and the command only checks.
    legacy_storage_endpoint_url: str = ""
    legacy_storage_bucket: str = ""
    legacy_storage_access_key: str = ""
    legacy_storage_secret_key: str = ""
    legacy_storage_region: str = "auto"
    # Report text and cover art (ADR 0021). No key means template text and no cover.
    claude_api_key: str = ""
    claude_model: str = "claude-haiku-5-5"
    openai_api_key: str = ""
    openai_cover_planner_model: str = "gpt-6-luna"
    openai_cover_image_model: str = "gpt-image-2.5-flare"
    # Outside agents (agents/AGENTS.md). The RSA private key (PEM) that signs ID tokens; unset
    # means a key made at start-up, which only one process can use (local development).
    agent_signing_key: str = ""
    # Host names whose client metadata documents (CIMD) are trusted, e.g. claude.ai. Empty
    # means no outside agent can sign in.
    agent_client_hosts: Annotated[list[str], NoDecode] = []

    @field_validator(
        "django_allowed_hosts", "django_csrf_trusted_origins", "agent_client_hosts", mode="before"
    )
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

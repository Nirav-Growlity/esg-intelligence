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

    @field_validator("django_allowed_hosts", "django_csrf_trusted_origins", mode="before")
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

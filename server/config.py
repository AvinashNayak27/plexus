from functools import lru_cache

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    cognee_api_key: str = Field(default="", validation_alias="COGNEE_API_KEY")
    cognee_service_url: str = Field(default="", validation_alias="COGNEE_SERVICE_URL")
    default_dataset: str = "default_dataset"

    supabase_url: str = Field(default="", validation_alias="SUPABASE_URL")
    supabase_service_role_key: str = Field(
        default="",
        validation_alias="SUPABASE_SERVICE_ROLE_KEY",
    )
    cors_origins: str = Field(
        default="http://localhost:3000,https://plexus-zeta.vercel.app",
        validation_alias="CORS_ORIGINS",
    )
    cors_origin_regex: str = Field(
        default=r"https://.*\.vercel\.app",
        validation_alias="CORS_ORIGIN_REGEX",
    )
    decodo_auth_header: str = Field(default="", validation_alias="DECODO_AUTH_HEADER")
    cron_secret: str = Field(default="", validation_alias="CRON_SECRET")
    public_server_url: str = Field(default="", validation_alias="PUBLIC_SERVER_URL")

    @property
    def cognee_url(self) -> str:
        return (self.cognee_service_url or "").rstrip("/")

    @property
    def cognee_configured(self) -> bool:
        return bool(self.cognee_url and self.cognee_api_key)

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_role_key)

    @property
    def decodo_configured(self) -> bool:
        return bool(self.decodo_auth_header.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def cors_origin_regex_pattern(self) -> str | None:
        pattern = self.cors_origin_regex.strip()
        return pattern or None


@lru_cache
def get_settings() -> Settings:
    return Settings()

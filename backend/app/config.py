from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")
    app_env: Literal["development", "test", "production"] = "development"
    cors_origins: list[str] | None = None
    database_url: SecretStr | None = None
    neon_dns_resolver: str | None = None
    firebase_project_id: str | None = None
    google_application_credentials: SecretStr | None = None
    ollama_model: Literal["qwen2.5:0.5b", "qwen2.5:1.5b"] | None = None
    gemini_synthetic_demo: bool = False
    gemini_api_key: SecretStr | None = None

    @property
    def origins(self) -> list[str]:
        if self.cors_origins is not None:
            if "*" in self.cors_origins:
                raise ValueError("Use explicit CORS origins")
            return self.cors_origins
        if self.app_env == "development":
            return ["http://localhost:5173", "http://127.0.0.1:5173"]
        return []

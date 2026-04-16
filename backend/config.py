from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/hivemind"
    OPENAI_API_KEY: str = ""
    API_KEY: str = "changeme"
    OPENAI_MODEL: str = "gpt-4o-mini"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Discord — used by web-app flows (bot install URL, guild/channel lookup,
    # posting welcome message via Discord REST API)
    DISCORD_CLIENT_ID: str = ""
    DISCORD_BOT_TOKEN: str = ""
    WEB_APP_URL: str = "http://localhost:3000"

    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def async_database_url(self) -> str:
        """Ensure the URL uses asyncpg driver."""
        url = self.DATABASE_URL
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url


settings = Settings()

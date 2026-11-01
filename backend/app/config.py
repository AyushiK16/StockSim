from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "sqlite:///./stocksim.db"
    FINNHUB_API_KEY: str = ""
    MARKET_MODE: Literal["mock", "live"] = "mock"
    QUOTE_TTL_SECONDS: int = 60
    STARTING_BALANCE: Decimal = Decimal("10000")
    FRONTEND_ORIGIN: str = "http://localhost:5173"


settings = Settings()

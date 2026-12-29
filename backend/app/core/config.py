"""Application settings, read once from environment variables.

Secrets (API keys, database passwords, signing keys) are NEVER written in code.
They live in a `.env` file locally and in the hosting provider's
"Environment Variables" screen in production.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# MailGenAI/backend/app/core/config.py -> parents[3] is the MailGenAI/ folder.
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Read MailGenAI/.env if it exists. Variables already set in the real
# environment win (override=False), which is what we want in production.
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _split_csv(value: str) -> list[str]:
    """Turn 'a, b ,c' into ['a', 'b', 'c'] and drop empty items."""
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    """All configuration values the application needs, in one place."""

    environment: str
    groq_api_key: str
    groq_model: str
    groq_temperature: float
    groq_max_completion_tokens: int
    groq_timeout_seconds: float
    mongodb_uri: str
    mongodb_db_name: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    allowed_origins: list[str]
    generation_rate_limit_per_minute: int

    @classmethod
    def from_env(cls) -> "Settings":
        """Build a Settings object from environment variables (with safe defaults)."""
        return cls(
            environment=os.getenv("ENVIRONMENT", "development"),
            groq_api_key=os.getenv("GROQ_API_KEY", ""),
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            groq_temperature=float(os.getenv("GROQ_TEMPERATURE", "0.7")),
            groq_max_completion_tokens=int(os.getenv("GROQ_MAX_COMPLETION_TOKENS", "600")),
            groq_timeout_seconds=float(os.getenv("GROQ_TIMEOUT_SECONDS", "30")),
            mongodb_uri=os.getenv("MONGODB_URI", ""),
            mongodb_db_name=os.getenv("MONGODB_DB_NAME", "mailgenai"),
            jwt_secret_key=os.getenv("JWT_SECRET_KEY", ""),
            jwt_algorithm="HS256",
            access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")),
            allowed_origins=_split_csv(
                os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000")
            ),
            generation_rate_limit_per_minute=int(os.getenv("GENERATION_RATE_LIMIT_PER_MINUTE", "10")),
        )

    def missing_required(self) -> list[str]:
        """Return the names of required variables that are empty."""
        required = {
            "GROQ_API_KEY": self.groq_api_key,
            "MONGODB_URI": self.mongodb_uri,
            "JWT_SECRET_KEY": self.jwt_secret_key,
        }
        return [name for name, value in required.items() if not value]


settings = Settings.from_env()

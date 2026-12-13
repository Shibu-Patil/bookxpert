from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Sales & Inventory System"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "change-me-in-production-at-least-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_COOKIE_NAME: str = "sims_refresh"
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174,http://localhost:3000"
    APPROVAL_THRESHOLD: float = 10000

    DATABASE_URL: str = "sqlite:///./sims.db"

    EMAIL_PROVIDER: str = "preview"
    EMAIL_FROM: str = "Sales & Inventory <no-reply@bookexpert.com>"
    APP_BASE_URL: str = "http://localhost:5173"
    MAIL_WEBHOOK_URL: str = ""
    MAIL_WEBHOOK_SECRET: str = ""
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_SECURE: bool = False
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    # DB outbox worker (email_logs PENDING rows are sent by a background thread)
    EMAIL_WORKER_ENABLED: bool = True
    EMAIL_POLL_SECONDS: int = 3
    EMAIL_MAX_ATTEMPTS: int = 5
    EMAIL_RETRY_BASE_SECONDS: int = 15

    MANAGER_EMAIL: str = "manager@bookexpert.com"
    MANAGER_PASSWORD: str = "Manager@123"
    MANAGER_NAME: str = "Store Manager"
    SALES_EMAIL: str = "sales@bookexpert.com"
    SALES_PASSWORD: str = "Sales@123"
    SALES_NAME: str = "Sales Executive"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
# Production fail-fast guards (same philosophy as the hrms backend boot checks).
if settings.is_production:
    problems = []
    if settings.EMAIL_PROVIDER in {"preview", "console", "noop"}:
        problems.append("EMAIL_PROVIDER=preview/console/noop is refused in production; use webhook or smtp")
    if settings.SECRET_KEY == "change-me-in-production-at-least-32-chars" or len(settings.SECRET_KEY) < 32:
        problems.append("SECRET_KEY must be set to a random value of at least 32 characters")
    if settings.DATABASE_URL.startswith("sqlite"):
        problems.append("DATABASE_URL must point to MySQL in production (sqlite is a local-dev fallback only)")
    if settings.MANAGER_PASSWORD == "Manager@123" or settings.SALES_PASSWORD == "Sales@123":
        problems.append("Seed passwords must be changed from defaults via MANAGER_PASSWORD/SALES_PASSWORD")
    if "*" in settings.cors_origins:
        problems.append("CORS_ORIGINS must list explicit frontend origins in production, not '*'")
    if problems:
        raise RuntimeError("Production config invalid: " + "; ".join(problems))

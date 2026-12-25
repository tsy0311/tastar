"""
Application Configuration
"""
from pydantic_settings import BaseSettings
from typing import List
import os
from pathlib import Path
import secrets

_DEBUG = os.getenv("DEBUG", "False").lower() == "true"  # Secure by default; set DEBUG=true for local development
_PLACEHOLDER_MARKER = "change-in-production"


def _required_secret(name: str) -> str:
    """Return the secret from the environment. No hardcoded fallback.

    Outside DEBUG a missing or placeholder value is a startup error. In DEBUG a random,
    per-process value is generated (tokens do not survive a restart).
    """
    value = os.getenv(name, "")
    if value and _PLACEHOLDER_MARKER not in value:
        return value
    if not _DEBUG:
        raise RuntimeError(f"{name} must be set to a strong random value (DEBUG is off)")
    return secrets.token_urlsafe(48)


class Settings(BaseSettings):
    """Application settings"""
    
    # App
    APP_NAME: str = "Unified AI Business Assistant"
    VERSION: str = "1.0.0"
    DEBUG: bool = _DEBUG
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # API
    API_V1_PREFIX: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/unified_ai"
    )
    DB_ECHO: bool = False
    
    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    
    # JWT
    JWT_SECRET: str = _required_secret("JWT_SECRET")
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # Security
    SECRET_KEY: str = _required_secret("SECRET_KEY")
    
    # AI Services
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    
    # Email
    SENDGRID_API_KEY: str = os.getenv("SENDGRID_API_KEY", "")
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    
    # File Storage
    STORAGE_TYPE: str = os.getenv("STORAGE_TYPE", "local")
    AWS_S3_BUCKET: str = os.getenv("AWS_S3_BUCKET", "")
    AWS_S3_REGION: str = os.getenv("AWS_S3_REGION", "")
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Integration Settings
    ERP_TYPE: str = os.getenv("ERP_TYPE", "")
    ERP_API_KEY: str = os.getenv("ERP_API_KEY", "")
    ERP_BASE_URL: str = os.getenv("ERP_BASE_URL", "")
    
    ACCOUNTING_TYPE: str = os.getenv("ACCOUNTING_TYPE", "")
    ACCOUNTING_API_KEY: str = os.getenv("ACCOUNTING_API_KEY", "")
    ACCOUNTING_BASE_URL: str = os.getenv("ACCOUNTING_BASE_URL", "")
    
    # Multi-Tenant
    MULTI_TENANT_ENABLED: bool = os.getenv("MULTI_TENANT_ENABLED", "False").lower() == "true"
    TENANT_ISOLATION_STRICT: bool = os.getenv("TENANT_ISOLATION_STRICT", "True").lower() == "true"
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # Ignore extra fields in .env

settings = Settings()


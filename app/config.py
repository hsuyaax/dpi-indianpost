"""
DHRUVA Address Validation System - Configuration Management

All configuration is loaded from environment variables.
Never use hardcoded values for secrets.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database
    database_url: str = Field(..., description="PostgreSQL connection string")
    
    # Encryption
    encryption_key: str = Field(..., description="32-byte AES key, base64 encoded")
    
    # JWT
    jwt_secret_key: str = Field(..., description="JWT signing secret")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60)
    refresh_token_expire_days: int = Field(default=7)
    
    # Verifiable Credentials
    vc_signing_key: str = Field(..., description="Ed25519 private key, base64 encoded")
    vc_issuer_id: str = Field(default="did:dhruva:issuer:aava")
    
    # External APIs
    mapmyindia_api_key: str = Field(..., description="MapMyIndia API key")
    digipin_api_url: str = Field(default="https://api.digipin.gov.in")
    digipin_api_key: Optional[str] = Field(default=None)
    
    # Application
    app_env: str = Field(default="development")
    debug: bool = Field(default=False)
    log_level: str = Field(default="INFO")
    
    # Server
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """
    Returns cached settings instance.
    Use dependency injection in FastAPI routes.
    """
    return Settings()

"""
Production Configuration for Customer Success AI Agent
"""

import os
from typing import Dict, Any, Optional


class Config:
    """Configuration class for the Customer Success AI Agent."""

    # Database settings
    DATABASE_URL: str = os.getenv(
        'DATABASE_URL',
        'postgresql://customer_success_user:password@localhost:5432/customer_success_db'
    )

    # OpenAI settings (for future integration)
    OPENAI_API_KEY: Optional[str] = os.getenv('OPENAI_API_KEY')
    OPENAI_MODEL: str = os.getenv('OPENAI_MODEL', 'gpt-4-turbo')

    # Vector database settings (for knowledge base)
    VECTOR_DB_URL: Optional[str] = os.getenv('VECTOR_DB_URL')
    VECTOR_DIMENSION: int = int(os.getenv('VECTOR_DIMENSION', '1536'))  # For OpenAI embeddings

    # Application settings
    DEBUG: bool = os.getenv('DEBUG', 'False').lower() == 'true'
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    MAX_CONCURRENT_REQUESTS: int = int(os.getenv('MAX_CONCURRENT_REQUESTS', '100'))

    # Channel integration settings
    GMAIL_CREDENTIALS_PATH: Optional[str] = os.getenv('GMAIL_CREDENTIALS_PATH')
    TWILIO_ACCOUNT_SID: Optional[str] = os.getenv('TWILIO_ACCOUNT_SID')
    TWILIO_AUTH_TOKEN: Optional[str] = os.getenv('TWILIO_AUTH_TOKEN')
    TWILIO_PHONE_NUMBER: Optional[str] = os.getenv('TWILIO_PHONE_NUMBER')

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = int(os.getenv('RATE_LIMIT_REQUESTS', '100'))
    RATE_LIMIT_WINDOW: int = int(os.getenv('RATE_LIMIT_WINDOW', '3600'))  # in seconds

    # Sentiment analysis thresholds
    SENTIMENT_NEGATIVE_THRESHOLD: float = float(os.getenv('SENTIMENT_NEGATIVE_THRESHOLD', '0.7'))
    SENTIMENT_URGENCY_THRESHOLD: float = float(os.getenv('SENTIMENT_URGENCY_THRESHOLD', '0.5'))

    # Escalation settings
    ESCALATION_INTERACTION_THRESHOLD: int = int(os.getenv('ESCALATION_INTERACTION_THRESHOLD', '3'))
    ENTERPRISE_ESCALATION_THRESHOLD: float = float(os.getenv('ENTERPRISE_ESCALATION_THRESHOLD', '0.4'))

    # Cache settings
    CACHE_TTL_KNOWLEDGE_BASE: int = int(os.getenv('CACHE_TTL_KNOWLEDGE_BASE', '3600'))  # 1 hour
    CACHE_TTL_CUSTOMER_DATA: int = int(os.getenv('CACHE_TTL_CUSTOMER_DATA', '1800'))   # 30 minutes

    # Security settings
    SECRET_KEY: str = os.getenv('SECRET_KEY', 'your-secret-key-here-change-in-production')
    ALLOWED_ORIGINS: str = os.getenv('ALLOWED_ORIGINS', '*')

    # Email settings for notifications
    SMTP_SERVER: Optional[str] = os.getenv('SMTP_SERVER')
    SMTP_PORT: int = int(os.getenv('SMTP_PORT', '587'))
    SMTP_USERNAME: Optional[str] = os.getenv('SMTP_USERNAME')
    SMTP_PASSWORD: Optional[str] = os.getenv('SMTP_PASSWORD')
    NOTIFICATION_EMAIL: Optional[str] = os.getenv('NOTIFICATION_EMAIL')


class DevelopmentConfig(Config):
    """Development-specific configuration."""
    DEBUG = True
    LOG_LEVEL = 'DEBUG'
    DATABASE_URL = os.getenv(
        'DATABASE_URL',
        'postgresql://dev_user:dev_password@localhost:5432/customer_success_dev'
    )


class ProductionConfig(Config):
    """Production-specific configuration."""
    DEBUG = False
    LOG_LEVEL = 'WARNING'

    # In production, these must be set via environment variables
    assert os.getenv('DATABASE_URL'), "DATABASE_URL must be set in production"
    assert os.getenv('SECRET_KEY'), "SECRET_KEY must be set in production"
    assert os.getenv('OPENAI_API_KEY'), "OPENAI_API_KEY must be set in production"


class TestingConfig(Config):
    """Testing-specific configuration."""
    DEBUG = True
    TESTING = True
    DATABASE_URL = os.getenv(
        'TEST_DATABASE_URL',
        'postgresql://test_user:test_password@localhost:5432/customer_success_test'
    )


def get_config() -> Config:
    """Get configuration based on environment."""
    env = os.getenv('ENVIRONMENT', 'development').lower()

    if env == 'production':
        return ProductionConfig()
    elif env == 'testing':
        return TestingConfig()
    else:
        return DevelopmentConfig()


# Global config instance
config = get_config()


# Validation function to ensure required settings are present
def validate_config():
    """Validate that required configuration is present."""
    errors = []

    if not config.DATABASE_URL:
        errors.append("DATABASE_URL is required")

    if not config.SECRET_KEY or config.SECRET_KEY == 'your-secret-key-here-change-in-production':
        errors.append("SECRET_KEY must be set to a secure value")

    # In production, OpenAI key is required
    if os.getenv('ENVIRONMENT', 'development').lower() == 'production':
        if not config.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY is required in production")

    if errors:
        raise ValueError("Configuration validation failed: " + "; ".join(errors))


# Validate config on import
validate_config()


if __name__ == "__main__":
    print("Current configuration:")
    print(f"Environment: {os.getenv('ENVIRONMENT', 'development')}")
    print(f"Debug mode: {config.DEBUG}")
    print(f"Database URL: {'***' if config.DATABASE_URL else 'Not set'}")
    print(f"Log level: {config.LOG_LEVEL}")
    print("Configuration validation passed!")
"""
Configuration settings for AI Career Planner Bot
"""
import os
from typing import Optional
from pydantic import BaseSettings, validator
from enum import Enum


class Environment(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    # Environment
    environment: Environment = Environment.DEVELOPMENT
    debug: bool = True
    log_level: str = "INFO"
    
    # Telegram Bot
    telegram_bot_token: str
    telegram_webhook_url: Optional[str] = None
    
    # Database
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    
    # AI/ML
    openai_api_key: str
    openai_model: str = "gpt-4-turbo-preview"
    
    # Security
    secret_key: str
    jwt_secret: str
    
    # External APIs
    coursera_api_key: Optional[str] = None
    udemy_api_key: Optional[str] = None
    linkedin_api_key: Optional[str] = None
    
    # Monitoring
    sentry_dsn: Optional[str] = None
    analytics_enabled: bool = True
    
    # Rate Limiting
    rate_limit_requests_per_minute: int = 60
    rate_limit_burst: int = 10
    
    # AI Model Configuration
    max_tokens: int = 2000
    temperature: float = 0.7
    conversation_memory_limit: int = 10
    
    # Recommendation Engine
    min_similarity_threshold: float = 0.3
    max_recommendations: int = 10
    recommendation_refresh_hours: int = 24
    
    # Goal Tracking
    goal_reminder_frequency_hours: int = 168  # Weekly
    milestone_check_frequency_hours: int = 24  # Daily
    
    @validator('environment', pre=True)
    def validate_environment(cls, v):
        if isinstance(v, str):
            return Environment(v.lower())
        return v
    
    @validator('database_url')
    def validate_database_url(cls, v):
        if not v.startswith(('postgresql://', 'postgres://')):
            raise ValueError('Database URL must be PostgreSQL')
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
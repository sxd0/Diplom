from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://careerflow:careerflow@127.0.0.1:15432/careerflow"
    analysis_provider: str = "stub"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    deepseek_timeout: int = Field(default=60, ge=5, le=120)
    ai_daily_token_limit: int = Field(default=30000, ge=0, le=1000000)
    ai_max_input_chars: int = Field(default=16000, ge=1000, le=100000)
    ai_max_output_tokens: int = Field(default=1200, ge=256, le=4000)
    ai_global_daily_token_limit: int = Field(default=100000, ge=0, le=10000000)
    ai_max_analyses_per_user_day: int = Field(default=10, ge=1, le=1000)
    ai_global_max_analyses_per_day: int = Field(default=30, ge=1, le=10000)
    ai_max_pending_per_user: int = Field(default=2, ge=1, le=20)
    hh_enabled: bool = False
    hh_app_registered: bool = False
    hh_agreement_version: str = "hh-offer-v1"
    hh_agreement_url: str = "https://hh.ru/account/agreement"
    hh_user_agent: str = ""
    hh_timeout: int = Field(default=10, ge=1, le=30)
    auth_register_limit: int = Field(default=10, ge=1, le=1000)
    auth_login_limit: int = Field(default=30, ge=1, le=1000)
    jwt_secret: str = ""
    jwt_issuer: str = "careerflow"
    jwt_audience: str = "careerflow-web"
    jwt_ttl_minutes: int = Field(default=60, ge=1, le=1440)
    run_worker: bool = True
    seed_demo: bool = False
    cookie_secure: bool = False
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"
    )


settings = Settings()

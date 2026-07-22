from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # App
    app_name: str = "FundPilot AI"
    app_version: str = "1.0.0"
    debug: bool = True
    log_level: str = "INFO"
    timezone: str = "Asia/Shanghai"

    # Database
    database_url: str = "postgresql+asyncpg://fundpilot:fundpilot@localhost:5432/fundpilot"
    database_url_sync: str = "postgresql+psycopg2://fundpilot:fundpilot@localhost:5432/fundpilot"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret: str = "change-this-to-a-random-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24

    # AI Providers
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    qwen_api_key: str = ""
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-turbo"

    ai_provider: Literal["openai", "deepseek", "qwen"] = "deepseek"

    # Data
    data_dir: str = "./data"
    cache_ttl: int = 300

    # Scheduler
    scheduler_enabled: bool = False
    daily_report_hour: int = 17
    weekly_report_day: int = 5
    monthly_report_day: int = 1

    # Auth
    auth_require_token: bool = False

    # Pipeline schedule (24h hour:minute, Asia/Shanghai)
    pipeline_collect_time: str = "06:00"
    pipeline_morning_time: str = "09:00"
    pipeline_midday_time: str = "14:50"
    pipeline_evening_time: str = "20:00"
    pipeline_optimization_time: str = "03:00"
    pipeline_evaluation_time: str = "22:00"
    pipeline_user_id: int = 1
    pipeline_collect_navs: bool = True
    pipeline_send_email: bool = True

    # Advice evaluation
    advice_evaluation_days: int = 7
    advice_noise_threshold: float = 0.01  # 1%

    # Market indices to track (semicolon separated codes)
    tracked_indices: str = "sh000001,sz399001,sz399006,sh000688,sh000016,sh000300,sh000905"

    # SMTP / Email notification
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_to: str = ""
    smtp_use_ssl: bool = True

    # Telegram notification (reserved; set token + chat_id to enable)
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # WeChat notification (ServerChan or PushPlus)
    wechat_sendkey: str = ""
    wechat_pushplus_token: str = ""

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir)

    @property
    def is_debug(self) -> bool:
        return self.debug


settings = Settings()

import logging
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    llm_base_url: str = "http://127.0.0.1:1235/v1"
    llm_model: str = "gigachat3.1-lightning-uncensored"
    llm_api_key: SecretStr = SecretStr("lm-studio")
    llm_temperature: float = 0.2
    llm_timeout: float = 120.0

    rabbitmq_worker_username: str = ""
    rabbitmq_worker_password: str = ""
    rabbitmq_host: str = ""
    exchange_name: str = "zing.chat.messages.v1"
    newcomers_queue: str = "newcomers"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8765
    backend_customer_path: str = "/customer"
    backend_support_path: str = "/support"

    log_dir: Path = Path(__file__).resolve().parent.parent.parent / "logs"
    logger_level: int = logging.INFO

    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="ZING_", extra="ignore"
    )

    @property
    def amqp_url(self):
        return f"amqp://{self.rabbitmq_worker_username}:{self.rabbitmq_worker_password}@{self.rabbitmq_host}/"

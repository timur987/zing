from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    llm_base_url: str = "http://127.0.0.1:1235/v1"
    llm_model: str = "gigachat3.1-lightning-uncensored"
    llm_api_key: SecretStr = SecretStr("lm-studio")
    llm_temperature: float = 0.2
    llm_timeout: float = 120.0

    backend_host: str = "127.0.0.1"
    backend_port: int = 8765
    backend_ws_base_url: str = f"ws://{backend_host}:{backend_port}/ws"
    backend_customer_path: str = "/customer"
    backend_support_path: str = "/support"

    model_config = SettingsConfigDict(env_file=".env", env_prefix="ZING_")

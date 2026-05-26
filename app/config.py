from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str
    azure_search_endpoint: str
    azure_search_api_key: str
    azure_search_index_name: str = "rl-envs"
    acr_login_server: str = "dummyregistry.azurecr.io"
    app_env: str = "development"
    log_level: str = "info"


settings = Settings()

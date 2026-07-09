from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    GEMINI_API_KEY: str = ""
    MODEL: str = "gemini-2.5-pro"
    APP_NAME: str = "DevPilot AI"
    APP_VERSION: str = "1.0.0"
    GENERATED_OUTPUT_DIR: str = "generated"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_env: str = "development"
    allow_demo_auth: bool = True
    frontend_origin: str = "http://localhost:5173"
    firebase_project_id: str = ""
    firebase_credentials_path: str = ""
    grok_api_key: str = ""
    grok_model: str = "grok-3-mini"
    judge0_api_url: str = ""
    judge0_api_key: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

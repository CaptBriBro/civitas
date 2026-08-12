import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PORT: int = 8069
    HOST: str = "0.0.0.0"
    CIVITAS_MODE: str = "dev"  # "dev" or "remote"
    CIVITAS_DEV_SERVER: str = "http://localhost:8030/api/v1"
    CIVITAS_REMOTE_SERVER: str = "https://api.civitas.org/api/v1"
    OLLAMA_URL: str = "http://localhost:11434"
    DATABASE_URL: str = "sqlite:///./civitas_client.db"
    
    @property
    def civitas_server_url(self) -> str:
        if self.CIVITAS_MODE.lower() == "dev":
            return self.CIVITAS_DEV_SERVER
        return self.CIVITAS_REMOTE_SERVER

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()

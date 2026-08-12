import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PORT: int = 8069
    HOST: str = "0.0.0.0"
    TARGET_CIVITAS_URL: str = "http://localhost:8030"
    OLLAMA_URL: str = "http://localhost:11434"
    DATABASE_URL: str = "sqlite:///./civitas_client.db"
    
    @property
    def civitas_server_url(self) -> str:
        return self.TARGET_CIVITAS_URL

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()

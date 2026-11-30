from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    AUTH_SERVICE_URL: str = "http://auth_service:8000"
    ALGORITHM: str = "HS256"
    SERVICE_NAME: str

    # Для Billing сервиса добавим ключ для внутренних запросов (webhook)
    SERVICE_API_KEY: str = ""

    class Config:
        env_file = "config.env"


settings = Settings()
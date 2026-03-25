from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # MySQL DSN example:
    # mysql+pymysql://root:root@localhost:3306/game_data?charset=utf8mb4
    DATABASE_URL: str = "mysql+pymysql://root:root@localhost:3306/game_data?charset=utf8mb4"

    # allow calling from Vue dev server
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Local image cache root directory (absolute path).
    # If DB stores relative paths like "ac\\ea\\xxxx.jpg", backend will join this root.
    # Example: F:\\data\\img_cache
    IMG_CACHE_ROOT: str = "F:\data\img_cache"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_api_key: str = ""
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model: str = "qwen-plus"
    llm_backup_model: str = "qwen-turbo"
    llm_max_retries: int = 3
    llm_timeout: int = 30

    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_device: str = "cpu"

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "restaurant"
    mysql_password: str = "restaurant123"
    mysql_database: str = "restaurant_ops"

    redis_host: str = "127.0.0.1"
    redis_port: int = 6379
    redis_db: int = 0
    redis_cache_ttl: int = 3600

    milvus_host: str = "127.0.0.1"
    milvus_port: int = 19530
    milvus_collection: str = "restaurant_knowledge"
    milvus_dim: int = 512

    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = True
    store_id: str = "store_001"
    log_level: str = "INFO"

    rag_chunk_size: int = 500
    rag_chunk_overlap: int = 50
    rag_top_k: int = 5
    rag_score_threshold: float = 0.3

    @property
    def mysql_url(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

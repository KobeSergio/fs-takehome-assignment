from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLAlchemy URL using the psycopg 3 driver (works for both sync and async engines).
    database_url: str = "postgresql+psycopg://pharma:pharma@localhost:5432/pharma"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    # Seconds to cache the bestsellers response in-process (0 disables; enabled in the "scaled" profile).
    bestsellers_cache_ttl: int = 0
    # Chatbot (stage C). Without an API key the endpoint answers with a templated, retrieval-only reply.
    anthropic_api_key: str | None = None
    chat_model: str = "claude-sonnet-5-5"
    chat_top_k: int = 5
    # Abuse limits for the paid LLM call: requests per minute per client IP (0 disables; in-process, per worker),
    # history forwarded to the model (last N messages, total characters), and the model's output token cap.
    chat_rate_limit_per_minute: int = 10
    chat_history_max_messages: int = 10
    chat_history_max_chars: int = 8000
    chat_max_tokens: int = 500
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()

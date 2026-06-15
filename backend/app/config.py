from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

# Explicitly load environment variables into os.environ so LangSmith picks them up
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)
load_dotenv(dotenv_path=BASE_DIR / "secrets/.env.local", override=True)


class Settings(BaseSettings):
    app_name: str = "Multi-Agent Debate"
    app_env: str = "local"
    api_host: str = "http://localhost:8000"
    frontend_origin: str = "http://localhost:3000"

    jwt_secret: str = "replace-this-local-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    openai_api_key: str | None = None
    openai_model: str = "gpt-5-mini"

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-flash-lite-latest"
    debate_max_rounds: int = 3

    tavily_api_key: str | None = None

    pinecone_api_key: str | None = None
    pinecone_index_name: str = "debate-context"

    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensionality: int = 3072
    rag_chunk_size: int = 512
    rag_chunk_overlap: int = 80

    database_url: str = "postgresql://postgres:postgres@localhost:5432/debate_db"
    redis_url: str = "redis://localhost:6379/0"

    langchain_tracing_v2: bool = False
    langchain_api_key: str | None = None
    langchain_project: str = "multi-agent-debate"

    model_config = SettingsConfigDict(
        env_file=(
            BASE_DIR / ".env",
            BASE_DIR / "secrets/.env.local",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

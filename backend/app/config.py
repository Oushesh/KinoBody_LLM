from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    database_url: str = "sqlite+aiosqlite:///./kinobody.db"

    ncbi_api_key: str = ""
    semantic_scholar_api_key: str = ""

    rust_transcriber_bin: str = "../transcriber/target/release/candle-transcriber"
    rust_whisper_model: str = "openai/whisper-tiny.en"

    cors_origins: str = "http://localhost:3000"
    gemini_max_concurrency: int = 2
    max_claims_per_video: int = 12
    grading_batch_size: int = 4

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_rust_bin(self) -> Path:
        path = Path(self.rust_transcriber_bin)
        if not path.is_absolute():
            return (Path(__file__).resolve().parent.parent / path).resolve()
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()

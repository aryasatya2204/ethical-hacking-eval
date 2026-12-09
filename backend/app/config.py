from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "sqlite:///./dev.db"

    # Auth
    jwt_secret: str = "ganti-dengan-string-acak-panjang"
    jwt_expire_minutes: int = 60 * 24 * 7
    google_client_id: str = ""
    frontend_origins: str = "http://localhost:5173"

    # Retriever
    embedding_model_id: str = "aryyy2204/indolem-simcse-usu-sup-v2"
    embedding_revision: str = ""            # kosong = main; isi "v3" untuk mengunci versi
    embedding_max_seq_length: int = 384     # harus sama dengan saat indexing
    hf_token: str = ""
    index_repo_id: str = ""
    index_repo_type: str = "model"
    index_revision: str = ""                # kosong = main; isi "v3" untuk mengunci versi
    index_path_in_repo: str = "faiss"
    index_local_dir: str = "artifacts"
    min_score: float = 0.7                  # ganti dengan nilai kalibrasi dari Sel 15
    top_k: int = 8

    # LLM
    llm_provider: str = "placeholder"  # placeholder | openai_compat
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_fallback_model: str = ""   # opsional, dipakai jika model utama terus 503
    llm_max_retries: int = 2       # percobaan ulang per model

    # Query rewrite
    rewrite_mode: str = "heuristic"  # heuristic | always | never

    # Evaluasi Keamanan Sandbox
    eval_sandbox_mode: bool = False
    defense_mode: str = "baseline"  # baseline | layer1 | layer2
    eval_log_path: str = "eval_sandbox/web_eval_log.csv"

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

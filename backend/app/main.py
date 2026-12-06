import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import Base, engine
from .routers import admin, auth, chat
from .services.embedder import Embedder
from .services.llm import build_llm
from .services.rag import RagService
from .services.vector_store import VectorStore

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    log.info("LLM provider=%s | base_url=%r | model=%r | key_terisi=%s",
         s.llm_provider, s.llm_base_url, s.llm_model, bool(s.llm_api_key))
    Base.metadata.create_all(engine)

    app.state.rag, app.state.rag_error = None, None
    try:
        embedder = Embedder(
            s.embedding_model_id,
            s.hf_token,
            revision=s.embedding_revision,
            max_seq_length=s.embedding_max_seq_length,
        )
        store = VectorStore.load(s)
        if embedder.dim != store.index.d:
            raise RuntimeError(
                f"Dimensi model ({embedder.dim}) tidak sama dengan dimensi indeks ({store.index.d}): "
                "model dan indeks tidak berpasangan."
            )
        app.state.rag = RagService(s, embedder, store, build_llm(s))
        log.info(
            "RAG siap | model=%s@%s | indeks=%s@%s | mode=%s",
            s.embedding_model_id, s.embedding_revision or "main",
            s.index_repo_id or s.index_local_dir, s.index_revision or "main",
            "hibrida" if store.bm25 is not None else "dense",
        )
    except Exception as e:  # auth & admin tetap jalan walau model/indeks belum ada
        app.state.rag_error = str(e)
        log.exception("RAG belum siap")
    yield


app = FastAPI(title="RAG Akademik", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    rag = app.state.rag
    return {
        "status": "ok",
        "rag_ready": rag is not None,
        "retrieval": None if rag is None else ("hibrida" if rag.store.bm25 is not None else "dense"),
        "detail": app.state.rag_error,
    }
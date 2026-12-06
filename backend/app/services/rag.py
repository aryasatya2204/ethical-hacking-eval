import logging
from dataclasses import dataclass

from ..config import Settings
from .embedder import Embedder
from .llm import LLMClient
from .vector_store import VectorStore

log = logging.getLogger(__name__)

REFUSAL = (
    "Maaf, pertanyaan Anda tidak dapat dijawab karena tidak ditemukan informasi yang relevan "
    "pada dokumen akademik yang tersedia. Silakan perjelas pertanyaan Anda atau hubungi "
    "bagian akademik program studi."
)


@dataclass
class RagResult:
    answer: str
    rewritten_query: str | None
    retrieved: list[dict]


class RagService:
    def __init__(self, settings: Settings, embedder: Embedder, store: VectorStore, llm: LLMClient):
        self.s, self.embedder, self.store, self.llm = settings, embedder, store, llm

    def answer(self, question: str) -> RagResult:
        hits = self.store.search(self.embedder.encode([question])[0], self.s.top_k)
        for h in hits:
            h["used"] = h["score"] > self.s.min_score  # disimpan semua agar admin bisa menilai threshold

        relevant = [h for h in hits if h["used"]]
        if not relevant:
            return RagResult(REFUSAL, None, hits)  # LLM tidak dipanggil

        # nomor konteks diurut ulang 1..n agar sitasi [n] rapi
        ctx = [{**h, "rank": i} for i, h in enumerate(relevant, start=1)]
        text = self.llm.answer(question, ctx).strip()
        return RagResult(text, None, hits)
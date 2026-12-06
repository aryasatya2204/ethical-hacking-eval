import json
import logging
import re
from pathlib import Path

import faiss
import numpy as np

from ..config import Settings

log = logging.getLogger(__name__)


class SastrawiTokenizer:
    """Tokenisasi BM25 yang sama dengan notebook (tok_sastrawi): huruf kecil, buang stopword, stem."""

    def __init__(self):
        from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory
        from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

        self._stem = StemmerFactory().create_stemmer()
        self._stop = set(StopWordRemoverFactory().get_stop_words())
        self._cache: dict[str, str] = {}

    def __call__(self, text: str) -> list[str]:
        out = []
        for w in re.findall(r"\w+", text.lower()):
            if w in self._stop:
                continue
            if w not in self._cache:
                self._cache[w] = self._stem.stem(w)
            out.append(self._cache[w])
        return out


def _minmax(x: np.ndarray) -> np.ndarray:
    return (x - x.min()) / (x.max() - x.min() + 1e-9)


class VectorStore:
    """Indeks FAISS + chunks.jsonl (baris ke-i == vektor ke-i) + BM25 opsional untuk pencarian hibrida."""

    def __init__(self, index: faiss.Index, chunks: list[dict],
                 bm25_tokens: list[list[str]] | None = None, alpha: float = 0.5):
        if index.ntotal != len(chunks):
            raise ValueError(
                f"Indeks ({index.ntotal} vektor) dan chunks.jsonl ({len(chunks)} baris) tidak sinkron."
            )
        self.index = index
        self.chunks = chunks
        self.alpha = alpha
        self.bm25 = self.tokenize = None
        if bm25_tokens is not None:
            if len(bm25_tokens) != len(chunks):
                raise ValueError(f"bm25_tokens ({len(bm25_tokens)}) dan chunks ({len(chunks)}) tidak sinkron.")
            from rank_bm25 import BM25Okapi

            self.bm25 = BM25Okapi(bm25_tokens)
            self.tokenize = SastrawiTokenizer()

    @classmethod
    def load(cls, s: Settings) -> "VectorStore":
        bm25_path = cfg_path = None
        if s.index_repo_id:
            from huggingface_hub import hf_hub_download
            from huggingface_hub.utils import EntryNotFoundError

            prefix = s.index_path_in_repo.strip("/")
            revision = getattr(s, "index_revision", "") or None

            def fetch(name: str, wajib: bool = True):
                try:
                    return hf_hub_download(
                        repo_id=s.index_repo_id,
                        repo_type=s.index_repo_type,
                        filename=f"{prefix}/{name}" if prefix else name,
                        revision=revision,
                        token=s.hf_token or None,
                    )
                except EntryNotFoundError:
                    if wajib:
                        raise
                    return None

            index_path, chunks_path = fetch("index.faiss"), fetch("chunks.jsonl")
            bm25_path, cfg_path = fetch("bm25_tokens.json", False), fetch("rag_config.json", False)
            log.info("Indeks diunduh dari HF Hub: %s (revision=%s)", s.index_repo_id, revision or "main")
        else:
            d = Path(s.index_local_dir)
            index_path, chunks_path = d / "index.faiss", d / "chunks.jsonl"
            if not index_path.exists() or not chunks_path.exists():
                raise FileNotFoundError(
                    f"{index_path} / {chunks_path} tidak ditemukan. Jalankan `python -m scripts.ingest` dulu."
                )
            bm25_path = d / "bm25_tokens.json" if (d / "bm25_tokens.json").exists() else None
            cfg_path = d / "rag_config.json" if (d / "rag_config.json").exists() else None

        index = faiss.read_index(str(index_path))
        with open(chunks_path, encoding="utf-8") as f:
            chunks = [json.loads(line) for line in f if line.strip()]

        bm25_tokens, alpha = None, 0.5
        if bm25_path:
            with open(bm25_path, encoding="utf-8") as f:
                bm25_tokens = json.load(f)
        else:
            log.warning("bm25_tokens.json tidak ada: pencarian DENSE SAJA (recall lebih rendah).")
        if cfg_path:
            with open(cfg_path, encoding="utf-8") as f:
                alpha = float(json.load(f).get("alpha_bm25", alpha))

        store = cls(index, chunks, bm25_tokens, alpha)
        log.info("Vector store siap: %d chunk | mode=%s | alpha_bm25=%s",
                 len(chunks), "hibrida" if store.bm25 else "dense", alpha)
        return store

    def search(self, query_vec: np.ndarray, k: int, query_text: str | None = None) -> list[dict]:
        n = self.index.ntotal
        sc, ix = self.index.search(np.ascontiguousarray(query_vec, dtype="float32").reshape(1, -1), n)
        dense = np.zeros(n, dtype="float32")
        dense[ix[0]] = sc[0]                                   # cosine ke SEMUA chunk (embedding ternormalisasi)

        if self.bm25 is not None and query_text:
            bm = np.asarray(self.bm25.get_scores(self.tokenize(query_text)), dtype="float32")
            fused = self.alpha * _minmax(bm) + (1 - self.alpha) * _minmax(dense)
        else:
            fused = dense

        def pick(c, *keys, default=None):
            for key in keys:
                if c.get(key) not in (None, ""):
                    return c[key]
            return default

        dense_top1 = round(float(dense.max()), 4)
        hits = []
        for rank, j in enumerate(np.argsort(-fused)[: min(k, n)], start=1):
            c = self.chunks[int(j)]
            cid = str(c.get("chunk_id", ""))
            hits.append(
                {
                    "rank": rank,
                    "score": round(float(fused[j]), 4),        # skor hibrida (untuk urutan)
                    "cosine": round(float(dense[j]), 4),       # cosine dense chunk ini
                    "dense_top1": dense_top1,                  # cosine tertinggi di seluruh korpus (untuk ambang)
                    "chunk_id": cid,
                    "doc": pick(c, "doc", "source", "filename", "file", "document", "title",
                                default=cid.split(":")[0] or "dokumen"),
                    "page": pick(c, "page", "page_number", "page_num", "halaman", default="-"),
                    "text": pick(c, "text", "content", "chunk", "chunk_text", "page_content", "embed_text", default=""),
                }
            )
        return hits
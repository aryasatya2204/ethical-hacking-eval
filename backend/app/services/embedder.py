import logging

import numpy as np

log = logging.getLogger(__name__)


class Embedder:
    """Membungkus model embedding dari Hugging Face Hub.

    PLACEHOLDER: default `indobenchmark/indobert-base-p1` (mean pooling otomatis).
    Setelah IndoBERT-SimCSE Anda jadi, cukup ganti EMBEDDING_MODEL_ID.
    Pooling saat inference HARUS sama dengan pooling saat training/indexing.
    """

    def __init__(self, model_id: str, hf_token: str = "", revision: str = "", max_seq_length: int = 384):
        from sentence_transformers import SentenceTransformer

        log.info("Memuat model embedding: %s (revision=%s)", model_id, revision or "main")
        self.model = SentenceTransformer(
            model_id, device="cpu", token=hf_token or None, revision=revision or None
        )
        self.model.max_seq_length = max_seq_length        # harus sama dengan saat indexing (384)
        self.dim = self.model.get_sentence_embedding_dimension()
        
    def encode(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        vecs = self.model.encode(
            texts,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,  # inner product == cosine similarity
            show_progress_bar=False,
        )
        return vecs.astype("float32")

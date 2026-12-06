"""Fase 1 (offline): PDF -> cleaning -> chunking 384 token (overlap 50) -> embedding -> FAISS.

Contoh:
    python -m scripts.ingest --pdf-dir data/pdf --out-dir artifacts
Keluaran:
    artifacts/index.faiss   (IndexFlatIP, vektor ternormalisasi => cosine similarity)
    artifacts/chunks.jsonl  (baris ke-i == vektor ke-i; berisi doc, page, text)
"""
import argparse
import bisect
import json
import re
from collections import Counter
from pathlib import Path

import faiss
from pypdf import PdfReader
from transformers import AutoTokenizer

from app.config import get_settings
from app.services.embedder import Embedder


def clean_pages(pages: list[str]) -> list[str]:
    """Hapus header/footer (baris pendek yang berulang di >40% halaman), nomor halaman, noise PDF."""
    line_count = Counter()
    for p in pages:
        for ln in {l.strip() for l in p.splitlines() if l.strip()}:
            line_count[ln] += 1
    threshold = max(3, int(0.4 * len(pages)))
    repeated = {ln for ln, c in line_count.items() if c >= threshold and len(ln) < 90}

    out = []
    for p in pages:
        lines = [l.strip() for l in p.splitlines()]
        lines = [l for l in lines if l and l not in repeated and not re.fullmatch(r"(hal(aman)?\.?\s*)?\d{1,3}", l, re.I)]
        text = "\n".join(lines)
        text = re.sub(r"-\n(?=[a-z])", "", text)        # sambung kata yang terpotong
        text = re.sub(r"(?<![.:;!?\n])\n(?!\n)", " ", text)  # satukan baris dalam paragraf
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        out.append(text.strip())
    return out


def chunk_document(tok, pages: list[str], size: int, overlap: int):
    """Chunk berbasis token model; teks chunk diambil dari teks asli lewat offset (casing terjaga)."""
    full, page_starts, pos = "", [], 0
    for i, p in enumerate(pages):
        if not p:
            continue
        page_starts.append((pos, i + 1))
        full += p + "\n\n"
        pos = len(full)
    if not full.strip():
        return []

    enc = tok(full, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    offsets = enc["offset_mapping"]
    n, stride = len(offsets), size - overlap
    starts = [s for s, _ in page_starts]

    chunks, i = [], 0
    while i < n:
        j = min(i + size, n)
        c0, c1 = offsets[i][0], offsets[j - 1][1]
        text = full[c0:c1].strip()
        if text and (j - i >= 20 or not chunks):
            page = page_starts[max(bisect.bisect_right(starts, c0) - 1, 0)][1]
            chunks.append({"page": page, "text": text})
        if j == n:
            break
        i += stride
    return chunks


def main():
    s = get_settings()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", default="data/pdf")
    ap.add_argument("--out-dir", default=s.index_local_dir)
    ap.add_argument("--model", default=s.embedding_model_id)
    ap.add_argument("--chunk-tokens", type=int, default=384)
    ap.add_argument("--overlap", type=int, default=50)
    a = ap.parse_args()

    pdfs = sorted(Path(a.pdf_dir).glob("*.pdf"))
    if not pdfs:
        raise SystemExit(f"Tidak ada PDF di {a.pdf_dir}")

    tok = AutoTokenizer.from_pretrained(a.model, token=s.hf_token or None)
    tok.model_max_length = 10**9  # kita memotong sendiri; hindari peringatan panjang

    records = []
    for pdf in pdfs:
        reader = PdfReader(str(pdf))
        pages = clean_pages([(pg.extract_text() or "") for pg in reader.pages])
        chs = chunk_document(tok, pages, a.chunk_tokens, a.overlap)
        for c in chs:
            records.append({"doc": pdf.stem, "page": c["page"], "text": c["text"]})
        print(f"{pdf.name}: {len(reader.pages)} halaman -> {len(chs)} chunk")

    print(f"Total {len(records)} chunk. Menghitung embedding dengan {a.model} ...")
    embedder = Embedder(a.model, s.hf_token)
    vecs = embedder.encode([r["text"] for r in records])

    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(out / "index.faiss"))
    with open(out / "chunks.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Selesai -> {out}/index.faiss dan {out}/chunks.jsonl")


if __name__ == "__main__":
    main()

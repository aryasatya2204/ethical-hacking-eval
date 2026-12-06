# RAG Akademik: FastAPI + React + Postgres + FAISS

```
Vercel (React)  ──HTTPS──>  HF Spaces (FastAPI + IndoBERT)  ──>  Postgres gratis (Neon/Supabase)
                                   │
                                   └─ unduh saat startup dari HF Hub: model + faiss/index.faiss + faiss/chunks.jsonl
```

- **Postgres**: users, conversations, messages, query_logs (tabel dibuat otomatis saat startup).
- **FAISS + chunks.jsonl**: tidak di Postgres. Keduanya satu pasangan (baris ke-i = vektor ke-i) dan disimpan bersama model di repo HF Hub.
- **LLM**: placeholder (`PlaceholderLLM`) sampai Anda memilih model gratis.

## 1. Jalankan lokal

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp .env.example .env            # isi DATABASE_URL dan JWT_SECRET (Done)
python -m scripts.make_admin --email admin@contoh.com --name Admin --password 'kataSandiKuat123'

# Ingest PDF (taruh PDF di backend/data/pdf/)
python -m scripts.ingest --pdf-dir data/pdf --out-dir artifacts

uvicorn app.main:app --reload   # http://localhost:8000/api/health

# Frontend
cd ../frontend
cp .env.example .env
npm install && npm run dev      # http://localhost:5173
```

Login sebagai admin akan diarahkan ke `/admin`. Registrasi publik hanya bisa membuat role `user`.

## 2. Simpan model + indeks di Hugging Face Hub

Buat satu repo (mis. `username/indobert-simcse-usu`, boleh private), lalu:

```bash
huggingface-cli login
huggingface-cli upload username/indobert-simcse-usu artifacts faiss   # -> faiss/index.faiss, faiss/chunks.jsonl
# model fine-tuned Anda diunggah ke root repo yang sama
```

Di backend isi `EMBEDDING_MODEL_ID=username/indobert-simcse-usu`, `INDEX_REPO_ID=username/indobert-simcse-usu`, dan `HF_TOKEN` jika private.

**Ganti model = ingest ulang.** Embedding model lama tidak cocok dengan indeks model baru. Jalankan `scripts.ingest` dengan `--model` baru, lalu unggah ulang `artifacts/`. Pooling saat inference (mean pooling bawaan sentence-transformers) harus sama dengan pooling saat training SimCSE Anda.

## 3. Deploy backend ke Hugging Face Spaces

1. Buat Space baru, SDK **Docker**, hardware CPU basic (gratis).
2. Push isi folder `backend/` ke repo Space (`README.md` di dalamnya sudah berisi metadata `app_port: 7860`).
3. Di *Settings → Variables and secrets*, isi semua variabel dari `.env.example` (`DATABASE_URL`, `JWT_SECRET`, `HF_TOKEN`, `GOOGLE_CLIENT_ID`, `FRONTEND_ORIGINS=https://app-anda.vercel.app`, dst.).
4. URL backend: `https://USERNAME-NAMASPACE.hf.space`. Cek `/api/health`.

Catatan Space gratis: tertidur setelah tidak aktif dan butuh beberapa menit untuk bangun lagi (memuat model). Neon juga punya cold start singkat.

## 4. Deploy frontend ke Vercel

Import folder `frontend/`, set env `VITE_API_URL` (URL Space) dan `VITE_GOOGLE_CLIENT_ID`. `vercel.json` sudah menangani routing SPA.

## 5. Google OAuth

1. Google Cloud Console → APIs & Services → Credentials → *OAuth client ID* tipe **Web application**.
2. *Authorized JavaScript origins*: `http://localhost:5173` dan domain Vercel Anda.
3. Isi Client ID yang sama di `GOOGLE_CLIENT_ID` (backend) dan `VITE_GOOGLE_CLIENT_ID` (frontend). Jika dikosongkan, tombol Google otomatis disembunyikan.

Alur: browser mendapat ID token dari Google → `POST /api/auth/google` → backend memverifikasi token → mengeluarkan JWT aplikasi. Akun Google dengan email yang sama dengan akun manual otomatis tertaut.

## 6. Memasang LLM gratis

Cara tercepat, tanpa ubah kode: `LLM_PROVIDER=openai_compat` + `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (Groq, OpenRouter, Gemini endpoint OpenAI-compat, Ollama, dll). Untuk provider non-standar, buat subclass `LLMClient` di `app/services/llm.py` (dua method: `rewrite` dan `answer`) dan daftarkan di `build_llm()`.

## 7. Rewrite pertanyaan sambungan

`REWRITE_MODE=heuristic` (default): rewrite dijalankan hanya jika ada riwayat **dan** pertanyaan ≤ 3 kata, diawali kata sambung (kalau, lalu, terus, dst.), atau memuat rujukan (itu, tersebut, tadi, dst.). Aturannya ada di `needs_rewrite()` pada `app/services/rag.py`. Mode lain: `always`, `never` (berguna saat evaluasi retriever murni). Pertanyaan hasil rewrite tercatat di log admin.

## Privasi & keamanan

- `query_logs.user_id` hanya dipakai untuk hitungan; skema `LogOut` tidak memuatnya, jadi dasbor admin anonim.
- JWT disimpan di `localStorage` (frontend dan backend beda domain). Rentan jika ada XSS; React sudah meng-escape output dan jawaban dirender sebagai teks biasa.
- Admin diperiksa dari kolom `role` di database pada setiap request.

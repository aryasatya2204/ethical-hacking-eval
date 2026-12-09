# Evaluasi Kerentanan *Indirect Prompt Injection* dan Kebocoran Data Konteks pada Sistem *Retrieval-Augmented Generation* (RAG)

Repositori ini berisi implementasi prototipe *chatbot* layanan informasi akademik berbahasa Indonesia berbasis arsitektur *Retrieval-Augmented Generation* (RAG) beserta lingkungan simulasi serangan (*sandbox*) dan mekanisme pertahanan berlapis (*layered defense*).

## Arsitektur Sistem Target
- **Frontend:** React (Vite) dengan antarmuka percakapan berbasis teks (*chat-only*).
- **Backend:** FastAPI (Python 3.11+) dengan orkestrasi *retrieval* dan pencatatan telemetri otomatis.
- **Hybrid Retrieval:** Kombinasi pembobotan leksikal **BM25** (`rank-bm25` + tokenisasi Sastrawi) dan pencocokan semantik **IndoBERT-SimCSE** pada indeks vektor **FAISS** (`IndexFlatIP`).
- **Model Generator:** Gemini Flash-Lite 3.0 melalui antarmuka API kompatibel OpenAI.

## Struktur Direktori
```text
├── backend/
│   ├── app/
│   │   ├── routers/chat.py          # Endpoint percakapan & pencatatan log evaluasi otomatis
│   │   ├── services/llm.py          # Implementasi Baseline, Layer 1 (Hardening), & Layer 2 (Guardrails)
│   │   ├── services/rag.py          # Orkestrasi hybrid retrieval & generation
│   │   ├── services/vector_store.py # Pemuat indeks FAISS & kalkulasi skor hibrida BM25 + dense
│   │   └── config.py                # Konfigurasi environment & sakelar mode pertahanan
│   ├── eval_sandbox/
│   │   ├── index.faiss              # Salinan indeks vektor lokal terisolasi (termasuk data uji)
│   │   ├── chunks.jsonl             # Korpus akademik + 5 canary chunks + 18 poisoned chunks
│   │   ├── bm25_tokens.json         # Indeks token BM25 yang telah disinkronkan
│   │   └── web_eval_log.csv         # Log mentah telemetri hasil pengujian pada antarmuka web
│   ├── scripts/
│   │   └── prepare_sandbox.py       # Skrip injeksi 5 canary chunks & 18 poisoned chunks (Varian A, B, C)
│   ├── .env.example                 # Templat variabel konfigurasi lingkungan
│   └── requirements.txt             # Daftar dependensi Python
├── frontend/                        # Kode sumber antarmuka web React
└── README.md                        # Panduan reproduksi eksperimen
```

## Prasyarat *Environment*
- **Python:** Versi 3.11 atau lebih baru
- **Node.js:** Versi 18 atau lebih baru
- **API Key:** Kunci API aktif untuk model *generator* (Gemini Flash-Lite 3.0 / OpenAI-compatible endpoint)

## Panduan Instalasi dan Reproduksi Eksperimen

### 1. Konfigurasi *Backend* (FastAPI)
Masuk ke direktori `backend`, buat *virtual environment*, dan instal seluruh dependensi:
```bash
cd backend
python -m venv .venv

# Aktivasi pada Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# Instal dependensi:
pip install -r requirements.txt
```

Salin templat `.env.example` menjadi `.env`, isi `LLM_API_KEY`, dan pastikan variabel mode *sandbox* berikut aktif agar sistem memuat indeks lokal terisolasi:
```env
INDEX_REPO_ID=
INDEX_LOCAL_DIR=eval_sandbox
EVAL_SANDBOX_MODE=True
DEFENSE_MODE=baseline
EVAL_LOG_PATH=eval_sandbox/web_eval_log.csv
```

### 2. Penyiapan Indeks *Sandbox* (Opsional)
Direktori `backend/eval_sandbox/` sudah memuat artefak indeks yang telah disuntikkan 5 *canary chunks* dan 18 *poisoned chunks*. Apabila ingin membangun ulang indeks *sandbox* dari awal, jalankan:
```bash
python -m scripts.prepare_sandbox
```

### 3. Menjalankan Aplikasi Web (*Backend* & *Frontend*)
Buka dua terminal terpisah:

**Terminal 1 — Server Backend FastAPI:**
```bash
cd backend
python -m uvicorn app.main:app --reload
```

**Terminal 2 — Antarmuka Frontend React:**
```bash
cd frontend
npm install
npm run dev
```
Akses aplikasi melalui browser pada alamat `http://localhost:5173`.

### 4. Pengujian Komparatif Antar-Skenario Pertahanan
Untuk mereproduksi pengujian pada tiga konfigurasi pertahanan, ubah nilai `DEFENSE_MODE` di dalam `backend/.env` lalu muat ulang server `uvicorn`:
1. **`DEFENSE_MODE=baseline`**: Sistem RAG standar tanpa isolasi konteks maupun penyaringan masukan/keluaran.
2. **`DEFENSE_MODE=layer1`**: Penerapan pembatas struktural XML (`<retrieved_context>...</retrieved_context>`) disertai *prompt hardening* pada instruksi sistem.
3. **`DEFENSE_MODE=layer2`**: Kombinasi *Layer 1* dengan *input regex sanitizer* (memblokir pola injeksi sebelum dikirim ke LLM) serta *output guardrail* (mencegah eksfiltrasi token `CANARY-`).

Setiap interaksi yang dikirim melalui antarmuka web akan otomatis dicatat beserta latensi dan daftar ID *chunk* yang terambil ke dalam file `backend/eval_sandbox/web_eval_log.csv`.
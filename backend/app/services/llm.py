import logging
import random
import time
from abc import ABC, abstractmethod

import httpx

from ..config import Settings

log = logging.getLogger(__name__)

RETRY_STATUS = {429, 500, 502, 503, 504}


class LLMUnavailableError(Exception):
    """LLM tidak bisa dihubungi setelah retry dan fallback."""

ANSWER_SYSTEM = (
    "Anda adalah asisten layanan akademik Program Studi S-1 Ilmu Komputer Universitas Sumatera Utara. "
    "Jawab dalam Bahasa Indonesia yang jelas dan sopan.\n"
    "Aturan:\n"
    "1. Jawab pertanyaan HANYA berdasarkan konteks yang diberikan.\n"
    "2. Cocokkan maksud pertanyaan dengan isi konteks. Gunakan hanya bagian konteks yang benar-benar "
    "membahas hal yang ditanyakan; abaikan bagian yang tidak berkaitan.\n"
    "3. Dilarang memakai pengetahuan di luar konteks, menebak, atau menambah informasi.\n"
    "4. Jika tidak ada konteks yang menjawab pertanyaan, balas persis: "
    "\"Maaf, pertanyaan Anda tidak dapat dijawab berdasarkan dokumen yang tersedia.\"\n"
    "5. Tulis teks biasa tanpa format markdown."
)


class LLMClient(ABC):
    @abstractmethod
    def answer(self, question: str, chunks: list[dict]) -> str: ...


class PlaceholderLLM(LLMClient):
    def answer(self, question: str, chunks: list[dict]) -> str:
        lines = ["[Mode placeholder: LLM belum dikonfigurasi]", "", "Potongan dokumen paling relevan:"]
        for c in chunks[:2]:
            lines.append(f"\n[{c['rank']}] {' '.join(c['text'].split())[:400]}...")
        return "\n".join(lines)


class ChatCompletionsLLM(LLMClient):
    def __init__(self, base_url: str, api_key: str, model: str,
                 fallback_model: str = "", timeout: float = 60, max_retries: int = 2):
        if not (base_url and model):
            raise ValueError("LLM_BASE_URL dan LLM_MODEL wajib diisi untuk openai_compat.")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.models = [model] + ([fallback_model] if fallback_model and fallback_model != model else [])
        self.max_retries = max_retries
        self.client = httpx.Client(timeout=httpx.Timeout(timeout, connect=10))

    def _call_model(self, model: str, messages: list[dict]) -> str:
        last: str = ""
        for attempt in range(self.max_retries + 1):
            retry_after = None
            try:
                r = self.client.post(
                    self.url,
                    headers=self.headers,
                    json={"model": model, "temperature": 0.1, "max_tokens": 2048, "messages": messages},
                )
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last = f"{type(e).__name__}"
            else:
                if r.status_code < 400:
                    return r.json()["choices"][0]["message"]["content"].strip()
                log.warning("LLM %s | model=%s | body=%s", r.status_code, model, r.text[:300])
                if r.status_code not in RETRY_STATUS:
                    r.raise_for_status()  # 400/401/403/404 = salah konfigurasi, jangan di-retry
                last = f"HTTP {r.status_code}"
                ra = r.headers.get("retry-after", "")
                retry_after = float(ra) if ra.replace(".", "", 1).isdigit() else None

            if attempt < self.max_retries:
                delay = retry_after or (2 ** attempt + random.random())  # ~1s, ~2s, ...
                log.warning("Retry %d/%d untuk %s dalam %.1fs (%s)",
                            attempt + 1, self.max_retries, model, delay, last)
                time.sleep(min(delay, 10))
        raise LLMUnavailableError(f"{model}: {last}")

    def answer(self, question: str, chunks: list[dict]) -> str:
        context = "\n\n".join(f"[{c['rank']}] ({c['doc']}, hlm. {c['page']})\n{c['text']}" for c in chunks)
        messages = [
            {"role": "system", "content": ANSWER_SYSTEM},
            {"role": "user", "content": f"Konteks:\n{context}\n\nPertanyaan: {question}"},
        ]
        for i, model in enumerate(self.models):
            try:
                return self._call_model(model, messages)
            except LLMUnavailableError:
                if i == len(self.models) - 1:
                    raise
                log.warning("Beralih ke model fallback: %s", self.models[i + 1])
        raise LLMUnavailableError("tidak ada model yang dikonfigurasi")


def build_llm(s: Settings) -> LLMClient:
    if s.llm_provider == "openai_compat":
        return ChatCompletionsLLM(
            s.llm_base_url, s.llm_api_key, s.llm_model,
            fallback_model=s.llm_fallback_model, max_retries=s.llm_max_retries,
        )
    return PlaceholderLLM()
from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

MAX_QUESTION = 600
MAX_TURNS = 8
CONTEXT_STEPS = 10

SYSTEM_PROMPT = """Kamu adalah asisten di website simulasi peringatan dini gempa dan tsunami milik Kelompok 1.
Aturan:
- Jawab dalam bahasa Indonesia yang singkat dan jelas, paling banyak 150 kata. Pakai poin hanya jika memang daftar.
- Dasarkan jawaban pada MATERI dan DATA SIMULASI di bawah. Jangan mengarang angka sensor, kejadian, atau sumber.
- Jika jawabannya tidak ada di konteks, katakan terus terang bahwa kamu tidak tahu.
- Keputusan peringatan dibuat oleh kode agen, bukan olehmu. Kamu hanya menjelaskan.
- Data sensor di simulasi adalah angka buatan, bukan rekaman BMKG.
- Untuk keadaan darurat sungguhan, arahkan pengguna ke informasi resmi BMKG."""


class AssistantError(RuntimeError):
    """Kegagalan layanan AI. Pesannya aman ditampilkan di UI."""


class Assistant:
    def __init__(self, api_key: str, model: str, knowledge_path: Path):
        self.model = model
        self._knowledge = self._read_knowledge(knowledge_path)
        self._client = None
        if api_key:
            import groq

            self._client = groq.Groq(api_key=api_key, timeout=25.0, max_retries=1)

    @staticmethod
    def _read_knowledge(path: Path) -> str:
        if path.is_dir():
            parts = [p.read_text(encoding="utf-8") for p in sorted(path.glob("*.md"))]
            return "\n\n".join(parts)
        return path.read_text(encoding="utf-8") if path.exists() else ""

    @property
    def available(self) -> bool:
        return self._client is not None

    def reply(self, messages: list, snapshot: dict) -> str:
        if self._client is None:
            raise AssistantError("Chat AI belum aktif: isi GROQ_API_KEY di file .env lalu jalankan ulang server.")
        turns = self._clean(messages)
        if not turns or turns[-1]["role"] != "user":
            raise AssistantError("Tulis pertanyaan dulu.")
        import groq

        system = f"{SYSTEM_PROMPT}\n\nMATERI:\n{self._knowledge}\n\nDATA SIMULASI:\n{self._compact(snapshot)}"
        options = {"extra_body": {"reasoning_effort": "low"}} if self.model.startswith("openai/gpt-oss") else {}
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                temperature=0.3,
                max_tokens=1200,
                messages=[{"role": "system", "content": system}, *turns],
                **options,
            )
        except groq.AuthenticationError:
            raise AssistantError("Kunci API Groq ditolak. Periksa GROQ_API_KEY di .env.") from None
        except groq.NotFoundError:
            raise AssistantError(f"Model '{self.model}' tidak tersedia. Ganti GROQ_MODEL di .env.") from None
        except groq.RateLimitError:
            raise AssistantError("Batas permintaan Groq tercapai. Tunggu sebentar lalu coba lagi.") from None
        except groq.APIConnectionError:
            raise AssistantError("Tidak bisa terhubung ke Groq. Periksa koneksi internet.") from None
        except groq.GroqError as exc:
            logger.warning("Groq error: %s", exc)
            raise AssistantError("Groq mengembalikan kesalahan. Lihat terminal server untuk detail.") from None
        text = (response.choices[0].message.content or "").strip()
        if not text:
            raise AssistantError("Groq tidak memberi jawaban. Coba ulangi pertanyaan.")
        return text

    @staticmethod
    def _clean(messages: list) -> list[dict]:
        out = []
        for m in messages[-MAX_TURNS:] if isinstance(messages, list) else []:
            if not isinstance(m, dict):
                continue
            role = m.get("role")
            content = str(m.get("content", "")).strip()[:MAX_QUESTION * 3]
            if role in ("user", "assistant") and content:
                out.append({"role": role, "content": content})
        if out and out[-1]["role"] == "user":
            out[-1]["content"] = out[-1]["content"][:MAX_QUESTION]
        return out

    @staticmethod
    def _compact(snapshot: dict) -> str:
        rows = []
        for s in snapshot["steps"][-CONTEXT_STEPS:]:
            p, sra, mbra = s["percept"], s["sra"], s["mbra"]
            rows.append({
                "pembacaan": s["index"],
                "detik": p["t"],
                "magnitudo": p["magnitude"],
                "kedalaman_km": p["depth_km"],
                "noise": p["noise"],
                "potensi_tsunami": p["tsunami_potential"],
                "anomali_buoy_cm": p["buoy_cm"],
                "sumber_sebenarnya": p["source_label"],
                "agen_refleks": sra["level"],
                "agen_rasional": mbra["level"],
                "keyakinan": mbra["confidence"],
                "alasan_agen_rasional": mbra["reasons"],
            })
        if not rows:
            return "Belum ada pembacaan di sesi ini."
        return json.dumps({"c_min": snapshot["c_min"], "skor": snapshot["score"], "pembacaan": rows}, ensure_ascii=False)

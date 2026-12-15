# Simulasi Peringatan Dini Gempa & Tsunami + Multi-Agen RAG

Aplikasi web lokal (Python + Flask) Kelompok 1 yang menggabungkan:
1. **Simulator Peringatan Dini EAS**: membandingkan **Simple Reflex Agent** (aturan `>= 4.0 SR`) dan **Model-Based Rational Agent** (riwayat 6 pembacaan, penyaringan noise non-tektonik, evaluasi `confidence >= C_MIN`), dilengkapi **Monitor TV Digital EAS** dan **break-in layar penuh** dengan sirene Web Audio API.
2. **Arsitektur Multi-Agen RAG**: adaptasi *Salve et al. (arXiv:2412.05838v1, 2024)* dengan 3 agen spesialis (SQL Telemetri Seismik, NoSQL InaTEWS/InaBuoy, Graph Materi), lingkungan eksekusi terpusat, dan sintesis Agen Generatif (Groq + fallback lokal otomatis).
3. **Panel Tanya AI (Groq)**: menjawab pertanyaan seputar materi Kelompok 1, arsitektur Multi-Agent RAG, dan log sesi simulasi aktif.

## Cara menjalankan di Visual Studio Code

1. Buka folder `c:\Users\cyber\Downloads\earthquake_project` di VS Code.
2. *(Opsional untuk chat AI Groq)* Isi `GROQ_API_KEY` di berkas `.env`. Tanpa kunci API, simulator, layar EAS, dan Multi-Agen RAG (mode fallback lokal) tetap berjalan penuh.
3. Jalankan server dari terminal VS Code (`python app.py`) atau tekan **F5** pada `app.py`.
4. Buka `http://127.0.0.1:5000` di peramban.

## Menjalankan pengujian

```powershell
python -m unittest -v
```

## Struktur berkas

| Bagian | Berkas | Peran |
|---|---|---|
| Percept & validasi | `simulator/percept.py` | Validasi Seismometer, InaTEWS, InaBuoy, dan indikator noise |
| Logika agen EAS | `simulator/agents.py` | `SimpleReflexAgent` dan `ModelBasedRationalAgent` |
| Aktuator TV EAS | `simulator/eas.py` | Pesan break-in bahasa Indonesia singkat untuk `EARTHQUAKE` dan `TSUNAMI` |
| Skenario uji | `simulator/scenarios.py` | 7 skenario (normal, truk, tambang, gempa darat, Palu 2018, Jayapura 2023, tsunami samar) |
| Sesi simulasi | `simulator/session.py` | Menjalankan kedua agen pada percept yang sama dan menghitung alarm palsu |
| Multi-Agen RAG | `simulator/rag_agents.py` | 3 agen spesialis (SQL, NoSQL, Graph/Dokumen), eksekusi terpusat, sintesis + fallback |
| Asisten Groq | `simulator/assistant.py` | Layanan chat Groq berbasis `knowledge/` dan snapshot sesi |
| Server Flask | `app.py` | Endpoint `/`, `/api/meta`, `/api/state`, `/api/step`, `/api/reset`, `/api/config`, `/api/rag`, `/api/chat` |
| Arah desain | `DESIGN.md` | Palet basal/ember dari Stitch yang disaring dengan antislop |

## Catatan kejujuran data

- Seluruh angka sensor pada skenario bawaan adalah data simulasi buatan kelompok, bukan rekaman resmi BMKG.
- Bobot keyakinan (`ConfidenceWeights`) dan ambang skor tsunami (`0.6`) adalah parameter eksperimen kelas.

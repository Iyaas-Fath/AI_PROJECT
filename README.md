# 🌏 Earthquake Early Warning System – Multi-Agent RAG

Aplikasi web simulasi **Peringatan Dini Gempa Bumi dan Tsunami** yang mengimplementasikan konsep Artificial Intelligence (AI), Intelligent Agent, Digital TV Emergency Alert System (EAS), dan Multi-Agent Retrieval-Augmented Generation (RAG).

Proyek ini membandingkan dua pendekatan Intelligent Agent dalam mendeteksi potensi gempa, menyaring gangguan sensor, serta menghasilkan peringatan dini melalui simulasi interaktif.

## 🚀 Fitur Utama

### 1. Earthquake Early Warning Simulator
- Simulasi pembacaan sensor gempa.
- Perbandingan Simple Reflex Agent dan Model-Based Rational Agent.
- Penyaringan noise atau gangguan sensor.
- Evaluasi tingkat keyakinan (*confidence*).
- Riwayat pembacaan sensor.

### 2. Digital TV Emergency Alert System (EAS)
- Monitor TV digital berbasis simulasi.
- Tampilan peringatan gempa dan tsunami.
- Simulasi layar peringatan penuh (*break-in alert*).
- Efek suara sirene menggunakan Web Audio API.

### 3. Multi-Agent RAG Architecture
Menggunakan tiga agen spesialis:
- **SQL Agent:** Menganalisis data telemetri seismik.
- **NoSQL Agent:** Mengolah informasi InaTEWS dan InaBuoy.
- **Graph/Document Agent:** Mengakses materi dan pengetahuan terkait gempa.

Hasil dari ketiga agen diproses melalui lingkungan eksekusi terpusat dan disusun menjadi jawaban menggunakan Generative Agent.

### 4. AI Assistant
- Tanya jawab seputar materi gempa bumi.
- Penjelasan arsitektur Multi-Agent RAG.
- Analisis berdasarkan informasi simulasi aktif.
- Integrasi Groq API dengan mekanisme fallback lokal.

### 5. Simulation Scenarios
Tersedia tujuh skenario simulasi:
- Kondisi normal.
- Truk besar melintas.
- Peledakan tambang.
- Gempa darat M 5.4.
- Studi kasus Palu 2018.
- Studi kasus Jayapura 2023.
- Sinyal tsunami belum jelas.

## 🛠️ Tech Stack

| Teknologi | Penggunaan |
|---|---|
| Python | Bahasa pemrograman utama |
| Flask | Backend dan web server |
| HTML | Struktur halaman web |
| CSS | Tampilan dan desain antarmuka |
| JavaScript | Interaksi dan simulasi frontend |
| Groq API | Integrasi AI Generatif |
| Web Audio API | Simulasi suara sirene |
| Python Unittest | Pengujian sistem |

## 📂 Project Structure

```text
earthquake_project/
│
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
│
├── knowledge/
│   ├── materi_kelompok1.md
│   └── referensi_multi_agent_rag.md
│
├── simulator/
│   ├── agents.py
│   ├── assistant.py
│   ├── eas.py
│   ├── percept.py
│   ├── rag_agents.py
│   ├── scenarios.py
│   └── session.py
│
├── static/
│   ├── css/
│   ├── fonts/
│   ├── img/
│   └── js/
│
├── templates/
│   └── index.html
│
└── tests/
    └── test_agents.py
```

## 💻 Installation & Setup

### 1. Clone Repository

```bash
git clone https://github.com/Iyaas-Fath/AI_PROJECT.git
```

### 2. Masuk ke Folder Project

```bash
cd AI_PROJECT
```

### 3. Buat Virtual Environment

```bash
python -m venv venv
```

Aktifkan virtual environment:

**Windows CMD:**

```cmd
venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Konfigurasi Environment

Buat file `.env` berdasarkan `.env.example`.

```env
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
APP_HOST=127.0.0.1
APP_PORT=5000
```

Masukkan Groq API Key jika ingin menggunakan layanan AI Groq. Tanpa API Key, fitur yang mendukung fallback lokal tetap dapat digunakan.

### 6. Jalankan Aplikasi

```bash
python app.py
```

Buka browser dan akses:

```text
http://127.0.0.1:5000
```

## 🧪 Running Tests

Untuk menjalankan pengujian:

```bash
python -m unittest -v
```

## 📌 Catatan

- Proyek ini merupakan aplikasi simulasi untuk kebutuhan pembelajaran dan demonstrasi konsep Artificial Intelligence.
- Data sensor pada skenario bawaan merupakan data simulasi, bukan data real-time resmi BMKG.
- Sistem ini bukan pengganti sistem peringatan dini resmi maupun sumber informasi kebencanaan pemerintah.
- Parameter confidence dan ambang peringatan merupakan bagian dari eksperimen pembelajaran.

## 📚 References

Salve, A., Deshmukh, M., Attar, S., Shivpuje, S., & Utsab, A. M. (2024). *A Collaborative Multi-Agent Approach to Retrieval-Augmented Generation Across Diverse Data Sources*. arXiv:2412.05838v1.

---

**Project Category:** Artificial Intelligence / Intelligent Agent / Multi-Agent RAG

**Development:** Academic Group Project

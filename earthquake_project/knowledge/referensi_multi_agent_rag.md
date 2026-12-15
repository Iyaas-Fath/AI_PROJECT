# Referensi Arsitektur: Multi-Agent RAG (Salve et al., 2024)

Sumber: Aniruddha Salve, Mahesh Deshmukh, Saba Attar, Sayali Shivpuje, Arnab Mitra Utsab. "A Collaborative Multi-Agent Approach to Retrieval-Augmented Generation Across Diverse Data Sources." arXiv:2412.05838v1 [cs.AI], 8 Desember 2024.

## Masalah pada Single-Agent RAG
- Sistem RAG tradisional memakai satu agen tunggal untuk membuat query, mengambil data, dan menyusun jawaban.
- Saat menghadapi sumber data heterogen (relasional/SQL, dokumen/NoSQL, graf/Neo4j, teks), satu agen harus membawa seluruh skema sekaligus sehingga boros token, lambat, dan rawan salah query.

## Arsitektur Multi-Agent RAG yang Diusulkan
1. **Query Generation Agents (Agen Spesialis)**:
   - Setiap agen khusus untuk satu jenis sumber data dan dibekali skema ringkas serta contoh few-shot.
   - Rumus: `Q_generated = f_agent(Q_user, S_schema)`.
   - Adaptasi di proyek gempa ini: Agen Telemetri Seismik (SQL / time-series), Agen InaTEWS & InaBuoy (NoSQL / maritim), dan Agen Materi & Studi Kasus (Graph / dokumen).
2. **Centralized Query Execution Environment**:
   - Lingkungan terpusat menjalankan query dari tiap agen ke driver/sumber data masing-masing agar kompatibel lintas format (polyglot data environment).
   - Rumus: `R_query = g_db(Q_generated, D_connection)`.
3. **Generative Agent (Sintesis Jawaban)**:
   - Menggabungkan pertanyaan pengguna dan hasil pengambilan data (`R_query`) menjadi jawaban yang ringkas dan sesuai konteks.
   - Rumus: `A_response = h_gen(Q_user, R_query)`.
4. **Error Handling & Fallback**:
   - Jika layanan generatif atau eksekusi mengalami kendala, sistem otomatis beralih ke mekanisme fallback agar pengguna tetap mendapat jawaban berbasis data terambil.

## Perbandingan Ringkas (Tabel 2 Paper)
- Efisiensi token: Multi-Agent mendesentralisasi skema per agen spesialis agar konteks tiap query tetap ramping.
- Penanganan konteks: Agen spesialis lebih tepat pada tiap tipe data, namun integrasi lintas sumber memerlukan koordinasi terpusat.
- Skalabilitas: Sumber data baru dapat ditambah dengan menambah agen spesialis tanpa membongkar seluruh sistem.
- Sumber data beragam: Mendukung data relasional, dokumen NoSQL, graf, dan teks secara bersamaan.

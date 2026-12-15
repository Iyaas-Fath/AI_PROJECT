# Materi Kelompok 1: Gempa Bumi, Dampak dan Langkah Perlindungan

## Latar belakang
- Indonesia memiliki aktivitas seismik tinggi yang dapat memicu gempa bumi, tsunami, dan likuifaksi.
- Gempa Palu 2018: gempa M 7,4 di Palu dan Donggala disusul tsunami serta likuifaksi, yang memperbesar dampak bencana. Berkaitan dengan Sesar Palu Koro.
- Jayapura 2023: rangkaian gempa terus-menerus. BMKG mengaitkannya dengan aktivitas sesar multiaktif dan menyebutnya Black Swan Earthquake. Magnitudonya tidak setinggi Palu sehingga lebih rumit untuk peringatan dini.

## Tantangan
- Human behavioral constraint: respons masyarakat beragam. Pesan di TV harus singkat, lugas, bahasa Indonesia sederhana, dan instruktif, misalnya "Merunduk, Lindungi Kepala, Menjauh dari Kaca!", bukan formula saintifik.
- Sensor noise vs real seismic: getaran non-tektonik (truk besar, peledakan tambang) harus difilter agar tidak memicu alarm palsu.
- Computational dan network latency: transmisi data telemetri dari kabel dasar laut atau stasiun seismik ke server pusat bisa terkena jitter dan packet loss.

## PEAS
- Performance: peringatan dini sangat cepat (kurang dari 30 detik), akurasi deteksi (confidence >= C_MIN), alarm palsu minimal, korban jiwa berkurang, pesan singkat dan jelas.
- Environment: wilayah rawan gempa dan tsunami di Indonesia, getaran non-tektonik, latency dan packet loss telemetri, masyarakat dengan respons beragam.
- Actuators: TV Digital EAS dengan break-in, layar merah kontras, teks singkat, sirene. Level peringatan: "TSUNAMI / EVACUATE", "EARTHQUAKE / PROTECT YOURSELF", "MONITORING". Agen juga menyimpan state.
- Sensors: seismometer (jaringan BMKG), InaTEWS, InaBuoy, sensor getar.

## Karakteristik sensor
- Seismometer: jaringan stasiun BMKG mendeteksi getaran tanah real-time dan menghitung estimasi magnitudo serta episenter.
- InaTEWS: Indonesia Tsunami Early Warning System, mengintegrasikan data seismik untuk menilai potensi tsunami dari kedalaman, magnitudo, dan mekanisme sesar.
- InaBuoy: pelampung pendeteksi perubahan tinggi dan tekanan gelombang laut, mengonfirmasi pergerakan gelombang tsunami menuju pantai.
- Ketiganya menjadi percept yang terus memperbarui state internal agen. Lingkungan bersifat partially observable.

## Simple Reflex Agent (SRA)
- Hanya memakai persepsi saat ini dengan aturan IF-THEN, tanpa riwayat.
- Rule 1: jika getaran >= 4.0 SR maka kirim break-in ke TV Digital (layar merah dan sirene).
- Rule 2: jika getaran < 4.0 SR maka diam, siaran TV normal.
- Kelemahan: getaran truk atau tambang yang melewati 4.0 SR tetap memicu alarm palsu.

## Model-Based Rational Agent
- Menyimpan riwayat di internal state, menyaring noise, menghitung confidence, lalu membandingkannya dengan C_MIN (misalnya 85%).
- Jika confidence >= C_MIN dan risiko tsunami tinggi: "TSUNAMI / EVACUATE". Jika ancaman gempa cukup: "EARTHQUAKE / PROTECT YOURSELF". Selain itu: "MONITORING".
- Jika perlu warning publik: aktifkan TV EAS dan status ACTIVE. Lalu simpan state dan tunggu update sensor berikutnya.

## Tanya jawab saat presentasi
- Pertanyaan Ferdy: jika data tsunami belum cukup kuat, apakah agen langsung memperingatkan atau menunggu? Jawaban kelompok: confidence >= C_MIN berarti sistem yakin 85% atau lebih bahwa getaran itu gempa sungguhan. Barulah break-in TV dan sirene dikirim. Jika keyakinan di bawah 85% (misalnya pola mirip truk lewat), sistem hanya masuk mode Monitoring agar masyarakat tidak panik tanpa alasan jelas.
- Pertanyaan Pak Guson: flowchart cocoknya ke Palu atau Jayapura? Jawaban kelompok: niatnya untuk keduanya, tetapi Jayapura lebih rumit karena magnitudonya tidak setinggi Palu.

## Kesimpulan kelompok
1. Model-Based Rational Agent menjadi solusi yang lebih baik karena memutuskan dari riwayat data internal, bukan satu pembacaan sensor saja.
2. Infrastruktur: jaringan sensor (INA-CBoT/buoy, sensor getar, seismometer) terjangkau dan tersedia.
3. Keputusan real-time kurang dari 30 detik, lalu peringatan multi-modal lewat TV Digital EAS.
4. Cetak biru Palu 2018 bisa diterapkan di wilayah rawan lain.

## Dampak lingkungan gempa (dari slide)
Tanah longsor, perubahan aliran sungai, rusaknya habitat flora dan fauna, peningkatan aktivitas vulkanik, peningkatan erosi tanah, pencemaran bahan kimia dari industri terdampak.

## Kesiapsiagaan komunitas (dari slide)
Rencana darurat (evakuasi, titik kumpul, tim tanggap), infrastruktur tahan gempa, peralatan darurat (P3K, alat pemadam, radio), evakuasi cepat korban, tempat penampungan sementara, komunikasi efektif antara warga, tim, dan pihak berwenang.

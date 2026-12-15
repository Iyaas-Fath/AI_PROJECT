from __future__ import annotations

from .percept import Level, Percept


def render_tv(level: Level, p: Percept) -> dict:
    """Isi layar TV Digital EAS. Bahasa singkat, tanpa istilah saintifik."""
    if level is Level.TSUNAMI:
        return {
            "break_in": True,
            "siren": True,
            "kicker": "PERINGATAN DINI TSUNAMI",
            "headline": "Segera jauhi pantai",
            "actions": ["Lari ke tempat tinggi", "Jangan kembali ke pantai", "Ikuti jalur evakuasi"],
            "detail": f"Gempa kuat terasa (M {p.magnitude:.1f}). Gelombang tsunami bisa datang dalam hitungan menit.",
        }
    if level is Level.EARTHQUAKE:
        return {
            "break_in": True,
            "siren": True,
            "kicker": "PERINGATAN DINI GEMPA BUMI",
            "headline": "Merunduk, lindungi kepala, menjauh dari kaca!",
            "actions": ["Berlindung di bawah meja kokoh", "Jauhi jendela dan lemari", "Keluar setelah guncangan berhenti"],
            "detail": f"Guncangan terdeteksi (M {p.magnitude:.1f}). Tetap tenang.",
        }
    return {
        "break_in": False,
        "siren": False,
        "kicker": "SIARAN NORMAL",
        "headline": "Tidak ada peringatan",
        "actions": [],
        "detail": "",
    }

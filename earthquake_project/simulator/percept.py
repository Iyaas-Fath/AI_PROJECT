from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import IntEnum


class InputError(ValueError):
    """Input pengguna tidak valid. Pesannya aman ditampilkan di UI."""


class Level(IntEnum):
    MONITORING = 0
    EARTHQUAKE = 1
    TSUNAMI = 2

    @property
    def label(self) -> str:
        return {
            Level.MONITORING: "MONITORING",
            Level.EARTHQUAKE: "EARTHQUAKE / PROTECT YOURSELF",
            Level.TSUNAMI: "TSUNAMI / EVACUATE",
        }[self]


# Sumber getaran adalah "kebenaran simulasi": dipakai untuk menghitung alarm palsu,
# tidak pernah dibaca oleh agen.
SOURCES = {
    "tektonik": "Gempa tektonik",
    "truk": "Truk besar melintas",
    "tambang": "Peledakan tambang",
    "tidak_diketahui": "Tidak diketahui",
}

_FIELDS = {
    "t": ("Waktu", 0.0, 3600.0),
    "magnitude": ("Magnitudo seismometer", 0.0, 10.0),
    "depth_km": ("Kedalaman", 0.0, 700.0),
    "tsunami_potential": ("Potensi tsunami InaTEWS", 0.0, 1.0),
    "buoy_cm": ("Anomali InaBuoy", 0.0, 500.0),
    "noise": ("Indikator noise", 0.0, 1.0),
}


@dataclass(frozen=True)
class Percept:
    """Satu pembacaan gabungan seismometer, InaTEWS, dan InaBuoy."""

    t: float
    magnitude: float
    depth_km: float
    tsunami_potential: float
    buoy_cm: float
    noise: float
    source: str = "tidak_diketahui"

    @classmethod
    def parse(cls, raw: object) -> "Percept":
        if not isinstance(raw, dict):
            raise InputError("Data pembacaan harus berupa objek JSON.")
        values: dict = {}
        for key, (label, low, high) in _FIELDS.items():
            try:
                value = float(raw[key])
            except (KeyError, TypeError, ValueError):
                raise InputError(f"{label} wajib diisi angka.") from None
            if value != value or not low <= value <= high:
                raise InputError(f"{label} harus di antara {low:g} dan {high:g}.")
            values[key] = value
        source = str(raw.get("source", "tidak_diketahui"))
        if source not in SOURCES:
            raise InputError("Sumber getaran tidak dikenal.")
        return cls(**values, source=source)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["source_label"] = SOURCES[self.source]
        return data

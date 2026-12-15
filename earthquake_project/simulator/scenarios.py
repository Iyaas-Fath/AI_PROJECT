from __future__ import annotations

from dataclasses import dataclass

from .percept import Percept


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    group: str
    summary: str
    expectation: str
    steps: tuple[Percept, ...]
    case_note: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "group": self.group,
            "summary": self.summary,
            "expectation": self.expectation,
            "case_note": self.case_note,
            "source": self.steps[0].source,
            "steps": [p.to_dict() for p in self.steps],
        }


def _series(times, mags, depth, potential, buoy, noise, source) -> tuple[Percept, ...]:
    def at(v, i):
        return v[i] if isinstance(v, (list, tuple)) else v

    return tuple(
        Percept(
            t=times[i],
            magnitude=mags[i],
            depth_km=at(depth, i),
            tsunami_potential=at(potential, i),
            buoy_cm=at(buoy, i),
            noise=at(noise, i),
            source=source,
        )
        for i in range(len(times))
    )


# Semua angka di bawah adalah data simulasi, bukan rekaman sensor BMKG.
SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        id="normal",
        title="Kondisi normal",
        group="Uji noise",
        summary="Getaran latar kecil dan stabil.",
        expectation="Kedua agen diam. TV tetap siaran biasa.",
        steps=_series([0, 3, 6], [1.8, 2.1, 1.9], 12, 0.05, 0, 0.1, "tektonik"),
    ),
    Scenario(
        id="truk",
        title="Truk besar melintas",
        group="Uji noise",
        summary="Getaran di atas 4 SR dari truk di dekat sensor, pola noise tinggi.",
        expectation="Agen refleks membunyikan alarm palsu. Agen rasional tidak terpancing.",
        steps=_series([0, 3, 6, 9, 12], [4.3, 4.4, 4.2, 4.5, 4.3], 2, 0.0, 0, 0.9, "truk"),
    ),
    Scenario(
        id="tambang",
        title="Peledakan tambang",
        group="Uji noise",
        summary="Ledakan singkat di tambang, getaran cepat hilang.",
        expectation="Agen refleks bunyi dua kali. Agen rasional tidak pernah cukup yakin.",
        steps=_series([0, 3, 6, 9, 12], [4.8, 4.5, 3.2, 2.6, 2.2], 1, 0.0, 0, [0.8, 0.75, 0.4, 0.2, 0.1], "tambang"),
    ),
    Scenario(
        id="darat",
        title="Gempa darat M 5.4",
        group="Gempa nyata",
        summary="Gempa tektonik di darat, getaran naik lalu bertahan.",
        expectation="Agen rasional menunggu konfirmasi, lalu bunyi di pembacaan ketiga.",
        steps=_series([0, 3, 6, 9], [4.6, 5.2, 5.4, 5.4], 15, 0.05, 0, 0.05, "tektonik"),
    ),
    Scenario(
        id="palu",
        title="Palu 2018",
        group="Studi kasus",
        summary="Gempa besar dan dangkal, potensi tsunami naik, pelampung mulai bereaksi.",
        expectation="Agen rasional langsung ke level tsunami di pembacaan ketiga.",
        case_note="Gempa M 7,4 di Palu dan Donggala disusul tsunami dan likuifaksi. Terkait Sesar Palu Koro.",
        steps=_series([0, 2, 4, 6, 8], [6.9, 7.2, 7.4, 7.4, 7.4], 10, [0.5, 0.7, 0.85, 0.9, 0.9], [0, 0, 22, 48, 70], 0.03, "tektonik"),
    ),
    Scenario(
        id="jayapura",
        title="Jayapura 2023",
        group="Studi kasus",
        summary="Gempa susul-menyusul bermagnitudo sedang dari sesar multiaktif.",
        expectation="Lebih sulit: keyakinan naik pelan, alarm baru bunyi di pembacaan keenam.",
        case_note="Rangkaian gempa terus-menerus yang oleh BMKG disebut Black Swan Earthquake.",
        steps=_series([0, 5, 10, 15, 20, 25], [4.2, 4.8, 4.5, 5.1, 4.9, 5.3], 8, 0.05, 0, 0.1, "tektonik"),
    ),
    Scenario(
        id="tsunami_samar",
        title="Sinyal tsunami belum jelas",
        group="Gempa nyata",
        summary="Gempa kuat di laut. Data tsunami awalnya lemah, lalu pelampung mengonfirmasi.",
        expectation="Peringatan gempa dulu. Perintah evakuasi baru keluar setelah data InaBuoy jelas.",
        steps=_series([0, 3, 6, 9, 12, 15], [6.8] * 6, 25, [0.45, 0.5, 0.5, 0.55, 0.8, 0.85], [0, 0, 5, 12, 30, 45], 0.05, "tektonik"),
    ),
)


def find(scenario_id: str) -> Scenario | None:
    return next((s for s in SCENARIOS if s.id == scenario_id), None)

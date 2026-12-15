from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field

from .percept import Level, Percept

CANDIDATE_MAGNITUDE = 4.0  # Rule 1 SRA dan syarat kandidat gempa untuk agen rasional
TSUNAMI_HIGH = 0.6
QUIET_TO_CLEAR = 3
HISTORY_SIZE = 6


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def tsunami_score(p: Percept) -> float:
    """InaTEWS berbobot 70%, InaBuoy 30% (jenuh di anomali 50 cm)."""
    return 0.7 * p.tsunami_potential + 0.3 * clamp(p.buoy_cm / 50.0)


@dataclass(frozen=True)
class ConfidenceWeights:
    """Parameter simulasi buatan kelompok, bukan standar BMKG."""

    mag_floor: float = 3.0
    mag_full: float = 5.5
    confirm_count: int = 3
    w_signal: float = 0.55
    w_persistence: float = 0.45
    noise_penalty: float = 0.9

    def score(self, history: list[Percept], current: Percept) -> tuple[float, dict]:
        signal = clamp((current.magnitude - self.mag_floor) / (self.mag_full - self.mag_floor))
        hits = sum(1 for p in history if p.magnitude >= CANDIDATE_MAGNITUDE)
        persistence = clamp(hits / self.confirm_count)
        recent = history[-self.confirm_count:]
        noise_factor = 1.0 - self.noise_penalty * (sum(p.noise for p in recent) / len(recent))
        confidence = clamp((self.w_signal * signal + self.w_persistence * persistence) * noise_factor)
        return confidence, {
            "signal": round(signal, 3),
            "persistence": round(persistence, 3),
            "noise_factor": round(noise_factor, 3),
        }


@dataclass
class Decision:
    level: Level
    public_warning: bool
    reasons: list[str]
    processing_ms: float
    confidence: float | None = None
    components: dict = field(default_factory=dict)
    state: dict | None = None

    def to_dict(self) -> dict:
        return {
            "level": self.level.name,
            "level_label": self.level.label,
            "public_warning": self.public_warning,
            "reasons": self.reasons,
            "processing_ms": self.processing_ms,
            "confidence": None if self.confidence is None else round(self.confidence, 4),
            "components": self.components,
            "state": self.state,
        }


class SimpleReflexAgent:
    """Condition-action rule pada pembacaan saat ini. Tidak punya ingatan."""

    def __init__(self, threshold: float = CANDIDATE_MAGNITUDE):
        self.threshold = threshold

    def reset(self) -> None:
        pass

    def decide(self, p: Percept) -> Decision:
        started = time.perf_counter()
        if p.magnitude >= self.threshold:
            level = Level.EARTHQUAKE
            reason = f"Rule 1: getaran {p.magnitude:.1f} SR ≥ {self.threshold:.1f} SR, kirim break-in ke TV."
        else:
            level = Level.MONITORING
            reason = f"Rule 2: getaran {p.magnitude:.1f} SR < {self.threshold:.1f} SR, siaran tetap normal."
        return Decision(
            level=level,
            public_warning=level is not Level.MONITORING,
            reasons=[reason],
            processing_ms=_elapsed(started),
        )


class ModelBasedRationalAgent:
    """Simpan riwayat, saring noise, bandingkan keyakinan dengan C_MIN."""

    def __init__(self, c_min: float = 0.85, weights: ConfidenceWeights | None = None):
        self.c_min = c_min
        self.weights = weights or ConfidenceWeights()
        self.reset()

    def reset(self) -> None:
        self.history: deque[Percept] = deque(maxlen=HISTORY_SIZE)
        self.level = Level.MONITORING
        self.quiet_streak = 0

    def decide(self, p: Percept) -> Decision:
        started = time.perf_counter()
        self.history.append(p)
        reasons: list[str] = []
        confidence = None
        components: dict = {}
        proposed = Level.MONITORING

        if p.magnitude >= CANDIDATE_MAGNITUDE:
            self.quiet_streak = 0
            confidence, components = self.weights.score(list(self.history), p)
            tsunami = tsunami_score(p)
            components["tsunami_score"] = round(tsunami, 3)
            reasons += self._explain(confidence, components)
            if confidence >= self.c_min:
                proposed = Level.TSUNAMI if tsunami >= TSUNAMI_HIGH else Level.EARTHQUAKE
        else:
            self.quiet_streak += 1
            reasons.append(f"Getaran {p.magnitude:.1f} SR di bawah {CANDIDATE_MAGNITUDE:.1f} SR, bukan kandidat gempa.")

        self.level = self._merge(proposed, reasons)
        warning = self.level is not Level.MONITORING
        return Decision(
            level=self.level,
            public_warning=warning,
            reasons=reasons,
            processing_ms=_elapsed(started),
            confidence=confidence,
            components=components,
            state={
                "mode": "ACTIVE" if warning else "NORMAL",
                "quiet_streak": self.quiet_streak,
                "history": [round(h.magnitude, 1) for h in self.history],
                "history_size": HISTORY_SIZE,
            },
        )

    def _explain(self, confidence: float, c: dict) -> list[str]:
        out = []
        if c["noise_factor"] < 0.5:
            out.append("Noise non-tektonik tinggi (pola truk atau peledakan), keyakinan dipotong.")
        if c["persistence"] < 1.0:
            out.append("Getaran kuat belum muncul berulang di riwayat, perlu konfirmasi.")
        if confidence >= self.c_min:
            out.append(f"Keyakinan {confidence:.0%} sudah mencapai C_MIN {self.c_min:.0%}.")
            if c["tsunami_score"] >= TSUNAMI_HIGH:
                out.append(f"Skor tsunami {c['tsunami_score']:.2f} tinggi, perintahkan evakuasi.")
            else:
                out.append(f"Skor tsunami {c['tsunami_score']:.2f} masih rendah, cukup peringatan gempa.")
        else:
            out.append(f"Keyakinan {confidence:.0%} di bawah C_MIN {self.c_min:.0%}, tahan sirene dan pantau.")
        return out

    def _merge(self, proposed: Level, reasons: list[str]) -> Level:
        if proposed > self.level:
            return proposed
        if proposed < self.level:
            if self.quiet_streak >= QUIET_TO_CLEAR:
                reasons.append("Tenang tiga pembacaan berturut-turut, peringatan dicabut.")
                return proposed
            reasons.append("Peringatan tetap aktif sampai kondisi tenang terkonfirmasi.")
        return self.level


def _elapsed(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)

from __future__ import annotations

import threading
import time
from collections import OrderedDict

from .agents import CANDIDATE_MAGNITUDE, ModelBasedRationalAgent, SimpleReflexAgent
from .eas import render_tv
from .percept import InputError, Percept

DEFAULT_C_MIN = 0.85
NON_TECTONIC = {"truk", "tambang"}
AGENT_KEYS = ("sra", "mbra")


class Session:
    """Satu sesi simulasi: kedua agen menerima percept yang sama."""

    def __init__(self, c_min: float = DEFAULT_C_MIN):
        self.lock = threading.Lock()
        self.sra = SimpleReflexAgent()
        self.mbra = ModelBasedRationalAgent(c_min=c_min)
        self.reset()

    @property
    def c_min(self) -> float:
        return self.mbra.c_min

    def set_c_min(self, value: float) -> None:
        if not 0.5 <= value <= 0.99:
            raise InputError("C_MIN harus di antara 50% dan 99%.")
        self.mbra.c_min = round(value, 2)

    def reset(self) -> None:
        self.sra.reset()
        self.mbra.reset()
        self.log: list[dict] = []
        self.onset_t: float | None = None
        self.first_warning: dict[str, float] = {}
        self.score = {k: {"break_in_steps": 0, "false_alarms": 0} for k in AGENT_KEYS}

    def step(self, p: Percept) -> dict:
        started = time.perf_counter()
        if self.onset_t is None and p.magnitude >= CANDIDATE_MAGNITUDE:
            self.onset_t = p.t
        entry: dict = {"index": len(self.log) + 1, "percept": p.to_dict(), "c_min": self.c_min}
        for key, agent in (("sra", self.sra), ("mbra", self.mbra)):
            d = agent.decide(p)
            out = d.to_dict()
            out["tv"] = render_tv(d.level, p)
            if d.public_warning:
                self.score[key]["break_in_steps"] += 1
                if p.source in NON_TECTONIC:
                    self.score[key]["false_alarms"] += 1
                self.first_warning.setdefault(key, p.t)
            out["delay_s"] = self._delay(key)
            entry[key] = out
        entry["score"] = {k: dict(v) for k, v in self.score.items()}
        entry["server_ms"] = round((time.perf_counter() - started) * 1000, 3)
        self.log.append(entry)
        return entry

    def snapshot(self) -> dict:
        return {"c_min": self.c_min, "steps": list(self.log), "score": self.score}

    def _delay(self, key: str) -> float | None:
        if key in self.first_warning and self.onset_t is not None:
            return round(self.first_warning[key] - self.onset_t, 1)
        return None


class SessionStore:
    """Sesi per tab browser, dibatasi supaya memori server tidak membengkak."""

    def __init__(self, limit: int = 200):
        self._items: OrderedDict[str, Session] = OrderedDict()
        self._limit = limit
        self._lock = threading.Lock()

    def get(self, session_id: str) -> Session:
        sid = (session_id or "default")[:64]
        with self._lock:
            session = self._items.pop(sid, None) or Session()
            self._items[sid] = session
            while len(self._items) > self._limit:
                self._items.popitem(last=False)
            return session

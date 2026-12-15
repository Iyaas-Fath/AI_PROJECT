from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from simulator.agents import CANDIDATE_MAGNITUDE, HISTORY_SIZE, TSUNAMI_HIGH
from simulator.assistant import Assistant, AssistantError
from simulator.percept import SOURCES, InputError, Percept
from simulator.rag_agents import MultiAgentRagOrchestrator
from simulator.scenarios import SCENARIOS
from simulator.session import SessionStore

BASE = Path(__file__).resolve().parent
logger = logging.getLogger("ews")


def create_app(assistant: Assistant | None = None) -> Flask:
    load_dotenv(BASE / ".env")
    app = Flask(__name__, static_folder="static", template_folder="templates")
    store = SessionStore()
    if assistant is None:
        assistant = Assistant(
            os.getenv("GROQ_API_KEY", "").strip(),
            os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip(),
            BASE / "knowledge",
        )
    rag = MultiAgentRagOrchestrator(BASE / "knowledge", assistant=assistant)

    def ok(data, status=200):
        return jsonify({"ok": True, "data": data}), status

    def fail(code, message, status):
        return jsonify({"ok": False, "error": {"code": code, "message": message}}), status

    def body() -> dict:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise InputError("Body permintaan harus JSON.")
        return data

    def session():
        return store.get(request.headers.get("X-Session", ""))

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/meta")
    def meta():
        return ok({
            "ai_available": assistant.available,
            "ai_model": assistant.model if assistant.available else None,
            "scenarios": [s.to_dict() for s in SCENARIOS],
            "sources": SOURCES,
            "params": {
                "candidate_magnitude": CANDIDATE_MAGNITUDE,
                "tsunami_high": TSUNAMI_HIGH,
                "history_size": HISTORY_SIZE,
            },
        })

    @app.get("/api/state")
    def state():
        s = session()
        with s.lock:
            return ok(s.snapshot())

    @app.post("/api/step")
    def step():
        percept = Percept.parse(body())
        s = session()
        with s.lock:
            return ok(s.step(percept))

    @app.post("/api/reset")
    def reset():
        s = session()
        with s.lock:
            s.reset()
            return ok(s.snapshot())

    @app.post("/api/config")
    def config():
        try:
            value = float(body()["c_min"])
        except (KeyError, TypeError, ValueError):
            raise InputError("C_MIN wajib angka antara 0.5 dan 0.99.") from None
        s = session()
        with s.lock:
            s.set_c_min(value)
            return ok({"c_min": s.c_min})

    @app.post("/api/chat")
    def chat():
        messages = body().get("messages")
        s = session()
        with s.lock:
            snap = s.snapshot()
        return ok({"text": assistant.reply(messages, snap)})

    @app.post("/api/rag")
    def run_rag():
        question = str(body().get("question", "")).strip()
        if not question:
            raise InputError("Tulis pertanyaan terlebih dahulu untuk Multi-Agen RAG.")
        s = session()
        with s.lock:
            snap = s.snapshot()
        return ok(rag.run(question[:600], snap))

    @app.errorhandler(InputError)
    def on_input(exc):
        return fail("input_error", str(exc), 400)

    @app.errorhandler(AssistantError)
    def on_ai(exc):
        return fail("ai_unavailable", str(exc), 503)

    @app.errorhandler(404)
    def on_404(exc):
        return fail("not_found", "Alamat tidak ditemukan.", 404)

    @app.errorhandler(Exception)
    def on_error(exc):
        logger.exception("Kesalahan tak terduga")
        return fail("internal_error", "Terjadi kesalahan di server. Lihat terminal.", 500)

    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = create_app()
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "5000"))
    print(f"Simulator berjalan di http://{host}:{port}")
    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()

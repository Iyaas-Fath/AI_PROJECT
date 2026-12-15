from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

from .agents import CANDIDATE_MAGNITUDE, TSUNAMI_HIGH
from .scenarios import SCENARIOS


@dataclass(frozen=True)
class AgentTrace:
    id: str
    tag: str
    title: str
    badge: str
    schema: str
    query: str
    result: str
    records_found: int
    accent: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "tag": self.tag,
            "title": self.title,
            "badge": self.badge,
            "schema": self.schema,
            "query": self.query,
            "result": self.result,
            "records_found": self.records_found,
            "accent": self.accent,
        }


class MultiAgentRagOrchestrator:
    """Adaptasi Algorithm 1-4 Salve et al. (arXiv:2412.05838v1) ke domain gempa & EAS."""

    def __init__(self, knowledge_dir: Path, assistant=None):
        self._knowledge_dir = knowledge_dir
        self._assistant = assistant
        self._corpus_sections = self._load_sections()

    def _load_sections(self) -> list[dict]:
        sections: list[dict] = []
        for path in sorted(self._knowledge_dir.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            blocks = re.split(r"\n(?=## )", raw)
            for block in blocks:
                lines = [ln.strip() for ln in block.strip().splitlines() if ln.strip()]
                if not lines:
                    continue
                heading = lines[0].lstrip("# ").strip()
                body = " ".join(lines[1:]) if len(lines) > 1 else lines[0]
                sections.append({"file": path.name, "heading": heading, "text": body})
        return sections

    def run(self, question: str, snapshot: dict) -> dict:
        started = time.perf_counter()
        q = question.strip()
        topic = self._detect_topic(q)

        # Phase 1 & 2: Specialized query generation + centralized execution across 3 data stores.
        sql_agent = self._run_seismic_sql_agent(topic, snapshot)
        buoy_agent = self._run_maritime_nosql_agent(topic, snapshot)
        doc_agent = self._run_graph_doc_agent(q, topic)
        agents = [sql_agent, buoy_agent, doc_agent]

        retrieved_text = "\n".join(f"[{a.title}] {a.result}" for a in agents)
        full_corpus_chars = sum(len(s["text"]) for s in self._corpus_sections) + 600
        context_chars = len(retrieved_text)

        decision_badge, decision_level = self._derive_decision(topic, snapshot)
        answer, mode = self._synthesize(q, retrieved_text, snapshot, topic, decision_badge)

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        total_records = sum(a.records_found for a in agents)
        return {
            "question": q,
            "topic": topic,
            "pipeline": [
                {
                    "phase": "Algoritma 1 · Query Generation",
                    "formula": "Q_generated = f_agent(Q_user, S_schema)",
                    "detail": "Delegasi ke 3 agen spesialis (SQL, NoSQL, Graph/Dokumen)",
                },
                {
                    "phase": "Algoritma 2 · Centralized Execution",
                    "formula": "R_query = g_db(Q_generated, D_connection)",
                    "detail": f"Eksekusi lintas sumber terpusat ({total_records} rekaman terambil)",
                },
                {
                    "phase": "Algoritma 3 · Generative Synthesis",
                    "formula": "A_response = h_gen(Q_user, R_query)",
                    "detail": f"Sintesis lewat {mode}",
                },
            ],
            "agents": [a.to_dict() for a in agents],
            "synthesis": {
                "answer": answer,
                "mode": mode,
                "decision_badge": decision_badge,
                "decision_level": decision_level,
                "c_min_pct": round(snapshot.get("c_min", 0.85) * 100),
            },
            "metrics": {
                "latency_ms": elapsed_ms,
                "records_retrieved": total_records,
                "context_chars": context_chars,
                "corpus_chars": full_corpus_chars,
            },
        }

    @staticmethod
    def _detect_topic(question: str) -> str:
        low = question.lower()
        if "jayapura" in low or "black swan" in low or "swarm" in low:
            return "jayapura"
        if "truk" in low or "tambang" in low or "noise" in low or "palsu" in low or "4,4" in low or "4.4" in low:
            return "noise"
        if "palu" in low or "tsunami" in low or "7,4" in low or "7.4" in low or "buoy" in low:
            return "palu"
        if "sesi" in low or "terakhir" in low or "hasil" in low or "simulasi" in low:
            return "session"
        if "rag" in low or "multi-agen" in low or "single-agent" in low or "paper" in low:
            return "architecture"
        return "session"

    def _run_seismic_sql_agent(self, topic: str, snapshot: dict) -> AgentTrace:
        schema = "Table riwayat_seismometer(bacaan, waktu_dtk, wilayah, magnitudo, kedalaman_km, noise)"
        steps = snapshot.get("steps") or []
        if topic == "jayapura":
            jayapura = next(s for s in SCENARIOS if s.id == "jayapura")
            palu = next(s for s in SCENARIOS if s.id == "palu")
            j_mags = [p.magnitude for p in jayapura.steps]
            p_max = max(p.magnitude for p in palu.steps)
            query = (
                "SELECT wilayah, magnitudo, kedalaman_km, noise\n"
                "FROM riwayat_seismometer\n"
                "WHERE wilayah IN ('Jayapura', 'Palu')\n"
                "ORDER BY waktu DESC LIMIT 6;"
            )
            result = (
                f"Skenario Jayapura 2023 mencatat {len(j_mags)} getaran beruntun M {min(j_mags):.1f} sampai "
                f"{max(j_mags):.1f} SR (kedalaman 8 km), tanpa satu puncak tunggal seperti Palu M {p_max:.1f} SR."
            )
            return AgentTrace("sql", "AGEN 01 · SQL / TIME-SERIES", "Agen Telemetri Seismik", "BMKG", schema, query, result, len(j_mags), "ember")

        if topic == "noise":
            if steps and steps[-1]["percept"]["source"] in ("truk", "tambang"):
                last = steps[-1]
                p = last["percept"]
                conf = last["mbra"]["confidence"]
                conf_txt = f"{round(conf * 100)}%" if conf is not None else "tidak dihitung"
                query = (
                    "SELECT bacaan, magnitudo, kedalaman_km, noise\n"
                    "FROM sesi_seismometer\n"
                    "ORDER BY bacaan DESC LIMIT 3;"
                )
                result = (
                    f"Bacaan sesi #{last['index']}: M {p['magnitude']:.1f} SR di kedalaman {p['depth_km']:g} km "
                    f"dengan noise {round(p['noise'] * 100)}% ({p['source_label']}). Keyakinan agen rasional {conf_txt}."
                )
                return AgentTrace("sql", "AGEN 01 · SQL / TIME-SERIES", "Agen Telemetri Seismik", "BMKG", schema, query, result, min(len(steps), 3), "ember")

            truk = next(s for s in SCENARIOS if s.id == "truk")
            mags = [p.magnitude for p in truk.steps]
            query = (
                "SELECT sumber, magnitudo, kedalaman_km, noise\n"
                "FROM skenario_uji\n"
                "WHERE sumber IN ('truk', 'tambang')\n"
                "ORDER BY waktu ASC LIMIT 5;"
            )
            result = (
                f"Pada skenario truk melintas, magnitudo mencapai M {min(mags):.1f} sampai {max(mags):.1f} SR "
                f"(melewati ambang {CANDIDATE_MAGNITUDE:.1f} SR) di kedalaman dangkal 2 km dengan noise 90%."
            )
            return AgentTrace("sql", "AGEN 01 · SQL / TIME-SERIES", "Agen Telemetri Seismik", "BMKG", schema, query, result, len(mags), "ember")

        if topic == "palu":
            palu = next(s for s in SCENARIOS if s.id == "palu")
            mags = [p.magnitude for p in palu.steps]
            query = (
                "SELECT waktu_dtk, magnitudo, kedalaman_km, noise\n"
                "FROM riwayat_seismometer\n"
                "WHERE wilayah = 'Palu'\n"
                "ORDER BY waktu_dtk ASC LIMIT 6;"
            )
            result = (
                f"Skenario Palu 2018 naik cepat dari M {mags[0]:.1f} ke M {max(mags):.1f} SR pada kedalaman dangkal 10 km "
                f"dengan noise sangat rendah (3%), sehingga konsistensi 3 bacaan >= {CANDIDATE_MAGNITUDE:.1f} SR tercapai di detik ke-4."
            )
            return AgentTrace("sql", "AGEN 01 · SQL / TIME-SERIES", "Agen Telemetri Seismik", "BMKG", schema, query, result, len(mags), "ember")

        if steps:
            last = steps[-1]
            p = last["percept"]
            recent = [s["percept"]["magnitude"] for s in steps[-6:]]
            query = (
                "SELECT bacaan, waktu_dtk, magnitudo, noise\n"
                "FROM sesi_seismometer\n"
                "ORDER BY bacaan DESC LIMIT 6;"
            )
            result = (
                f"Tercatat {len(steps)} pembacaan di sesi aktif. Terakhir (#{last['index']}): M {p['magnitude']:.1f} SR, "
                f"kedalaman {p['depth_km']:g} km, noise {round(p['noise'] * 100)}%, riwayat magnitudo {recent}."
            )
            return AgentTrace("sql", "AGEN 01 · SQL / TIME-SERIES", "Agen Telemetri Seismik", "BMKG", schema, query, result, len(recent), "ember")

        query = "SELECT COUNT(*) AS jumlah_skenario FROM skenario_uji;"
        result = (
            f"Belum ada pembacaan di sesi aktif. Tersedia {len(SCENARIOS)} skenario simulasi "
            "siap dijalankan di tab Simulator."
        )
        return AgentTrace("sql", "AGEN 01 · SQL / TIME-SERIES", "Agen Telemetri Seismik", "BMKG", schema, query, result, len(SCENARIOS), "ember")

    def _run_maritime_nosql_agent(self, topic: str, snapshot: dict) -> AgentTrace:
        schema = "Collection inabuoy { wilayah, waktu_dtk, potensi_inatews, anomali_cm }"
        steps = snapshot.get("steps") or []
        if topic == "palu":
            palu = next(s for s in SCENARIOS if s.id == "palu")
            pots = [round(p.tsunami_potential * 100) for p in palu.steps]
            buoys = [p.buoy_cm for p in palu.steps]
            query = (
                'db.inabuoy.find({\n'
                '  wilayah: "Palu",\n'
                '  potensi_inatews: { $gte: 0.5 }\n'
                '}).sort({ waktu_dtk: 1 });'
            )
            result = (
                f"InaTEWS meningkat dari {pots[0]}% ke {max(pots)}% dan pelampung InaBuoy mendeteksi anomali muka laut "
                f"hingga +{max(buoys):g} cm, melampaui ambang skor tsunami {TSUNAMI_HIGH}."
            )
            return AgentTrace("nosql", "AGEN 02 · NOSQL / TELEMETRI LAUT", "Agen InaTEWS & InaBuoy", "MARITIM", schema, query, result, len(buoys), "sulfur")

        if topic == "jayapura":
            jayapura = next(s for s in SCENARIOS if s.id == "jayapura")
            pot = round(jayapura.steps[-1].tsunami_potential * 100)
            buoy = jayapura.steps[-1].buoy_cm
            query = (
                'db.inabuoy.find({\n'
                '  wilayah: { $in: ["Jayapura", "Palu"] }\n'
                '}).sort({ waktu_dtk: -1 });'
            )
            result = (
                f"Potensi InaTEWS skenario Jayapura rendah ({pot}%) dan anomali InaBuoy {buoy:g} cm, "
                "berbeda dengan skenario Palu 2018 (potensi hingga 90%, buoy +70 cm)."
            )
            return AgentTrace("nosql", "AGEN 02 · NOSQL / TELEMETRI LAUT", "Agen InaTEWS & InaBuoy", "MARITIM", schema, query, result, 2, "sulfur")

        if topic == "noise":
            query = 'db.inabuoy.find({ anomali_cm: { $gt: 0 } }).limit(3);'
            result = (
                "Pada getaran truk atau tambang, potensi InaTEWS 0% dan anomali InaBuoy 0 cm, "
                "sehingga tidak ada indikasi tsunami dari sensor maritim."
            )
            return AgentTrace("nosql", "AGEN 02 · NOSQL / TELEMETRI LAUT", "Agen InaTEWS & InaBuoy", "MARITIM", schema, query, result, 1, "sulfur")

        if steps:
            last = steps[-1]
            p = last["percept"]
            ts = last["mbra"]["components"].get("tsunami_score")
            ts_txt = f"{ts:.2f}" if ts is not None else "belum dihitung"
            query = 'db.inabuoy.find({ sesi: "aktif" }).sort({ bacaan: -1 }).limit(1);'
            result = (
                f"Pembacaan terakhir mencatat potensi InaTEWS {round(p['tsunami_potential'] * 100)}% "
                f"dan anomali InaBuoy {p['buoy_cm']:g} cm (skor tsunami gabungan: {ts_txt}, ambang evakuasi {TSUNAMI_HIGH})."
            )
            return AgentTrace("nosql", "AGEN 02 · NOSQL / TELEMETRI LAUT", "Agen InaTEWS & InaBuoy", "MARITIM", schema, query, result, 1, "sulfur")

        query = 'db.inabuoy.find({ status: "standby" });'
        result = "Sensor InaTEWS (bobot 70%) dan InaBuoy (bobot 30%, jenuh di 50 cm) siap menerima data simulasi."
        return AgentTrace("nosql", "AGEN 02 · NOSQL / TELEMETRI LAUT", "Agen InaTEWS & InaBuoy", "MARITIM", schema, query, result, 1, "sulfur")

    def _run_graph_doc_agent(self, question: str, topic: str) -> AgentTrace:
        schema = "Graph Knowledge: (:Kasus)-[:SESAR]->(:Sesar), (:AturanAgen)-[:SARING]->(:Noise), Docs(*.md)"
        tokens = [t for t in re.findall(r"[a-z0-9_]+", question.lower()) if len(t) > 2]
        topic_boost = {
            "jayapura": ["jayapura", "black", "swan", "sesar", "multiaktif"],
            "noise": ["noise", "truk", "tambang", "c_min", "sra", "refleks", "palsu"],
            "palu": ["palu", "tsunami", "eas", "koro", "likuifaksi"],
            "architecture": ["multi-agent", "single-agent", "query", "fallback", "rag"],
            "session": ["model-based", "confidence", "c_min", "eas", "riwayat"],
        }.get(topic, [])
        search_terms = set(tokens + topic_boost)

        scored = []
        for sec in self._corpus_sections:
            hay = (sec["heading"] + " " + sec["text"]).lower()
            hits = sum(1 for t in search_terms if t in hay)
            if hits > 0:
                scored.append((hits, sec))
        scored.sort(key=lambda item: item[0], reverse=True)
        top = [s for _, s in scored[:2]]

        if topic == "jayapura":
            query = (
                "MATCH (k:Kasus)-[:SESAR]->(s:Sesar)\n"
                "WHERE k.nama IN ['Jayapura 2023', 'Palu 2018']\n"
                "RETURN k.karakteristik, s.mekanisme;"
            )
        elif topic == "noise":
            query = (
                "MATCH (r:AturanAgen)-[:SARING]->(n:Noise)\n"
                "WHERE n.jenis IN ['Truk', 'Tambang']\n"
                "RETURN r.ambang_cmin, r.aksi_tv_eas;"
            )
        elif topic == "architecture":
            query = (
                "MATCH (a:AgenSpesialis)-[:EKSEKUSI]->(e:EnvTerpusat)-[:SINTESIS]->(g:AgenGeneratif)\n"
                "RETURN a.peran, e.mode, g.fallback;"
            )
        else:
            query = (
                "MATCH (m:Materi)-[:MENJELASKAN]->(k:Komponen)\n"
                "RETURN m.bagian, k.ringkasan LIMIT 2;"
            )

        if top:
            excerpt = " ".join(f"[{s['heading']}] {s['text'][:180].rstrip()}." for s in top)
        else:
            excerpt = "Tidak ditemukan bagian dokumen yang cocok dengan kata kunci pertanyaan."
        return AgentTrace("graph", "AGEN 03 · DOKUMEN / GRAPH RAG", "Agen Materi & Referensi", "MD/PDF", schema, query, excerpt, len(top), "ember")

    @staticmethod
    def _derive_decision(topic: str, snapshot: dict) -> tuple[str, str]:
        steps = snapshot.get("steps") or []
        if topic == "palu":
            return "KEPUTUSAN: TSUNAMI / EVACUATE", "TSUNAMI"
        if topic == "noise":
            return "KEPUTUSAN: MONITORING (NOISE TERSARING)", "MONITORING"
        if topic == "jayapura":
            return "KEPUTUSAN: MONITORING / PANTAU SWARM", "EARTHQUAKE"
        if steps:
            last = steps[-1]["mbra"]
            return f"SESI AKTIF: {last['level_label']}", last["level"]
        return "STATUS: SIAP EKSEKUSI", "MONITORING"

    def _synthesize(self, question: str, retrieved_text: str, snapshot: dict, topic: str, badge: str) -> tuple[str, str]:
        if self._assistant is not None and self._assistant.available:
            prompt = (
                "Kamu berperan sebagai Agen Generatif pada arsitektur Multi-Agent RAG (Salve et al., 2024). "
                "Gabungkan hasil 3 agen spesialis di bawah menjadi jawaban singkat dalam bahasa Indonesia "
                "(maksimal 120 kata, tanpa em dash, tanpa mengarang angka baru).\n\n"
                f"Pertanyaan: {question}\n\n"
                f"Konteks Terambil:\n{retrieved_text}"
            )
            try:
                text = self._assistant.reply([{"role": "user", "content": prompt}], snapshot)
                return text, f"Groq ({self._assistant.model})"
            except Exception:
                pass

        # Section 3.4.6 fallback when Groq API key is not configured or unavailable.
        c_min_pct = round(snapshot.get("c_min", 0.85) * 100)
        steps = snapshot.get("steps") or []
        if topic == "jayapura":
            text = (
                "Berdasarkan gabungan 3 agen spesialis: Jayapura 2023 mengalami rangkaian gempa bermagnitudo sedang "
                "(M 4,2 sampai 5,3 SR di skenario simulasi) akibat sesar multiaktif yang disebut BMKG sebagai "
                "Black Swan Earthquake. Karena magnitudonya tidak setinggi Palu 2018 (M 7,4 SR dengan lonjakan InaBuoy), "
                f"keyakinan Model-Based Rational Agent naik perlahan dan baru mencapai C_MIN ({c_min_pct}%) di pembacaan keenam."
            )
        elif topic == "noise":
            text = (
                "Berdasarkan gabungan data seismometer, sensor laut, dan aturan materi: getaran truk atau tambang "
                "bisa melewati 4,0 SR sehingga Simple Reflex Agent langsung memicu alarm palsu. Model-Based Rational Agent "
                f"memotong keyakinan karena indikator noise tinggi serta tidak ada dukungan InaTEWS/InaBuoy, "
                f"sehingga keyakinan tetap di bawah C_MIN ({c_min_pct}%) dan TV Digital EAS ditahan di status MONITORING."
            )
        elif topic == "palu":
            text = (
                "Pada skenario Palu 2018, seismometer mencatat gempa dangkal 10 km naik dari M 6,9 ke M 7,4 SR "
                "dengan noise sangat rendah (3%), diikuti lonjakan potensi InaTEWS (hingga 90%) dan anomali InaBuoy (+70 cm). "
                f"Pada pembacaan ketiga, keyakinan melampaui C_MIN ({c_min_pct}%) dan skor tsunami melewati 0,6, "
                "sehingga TV Digital EAS langsung masuk ke level TSUNAMI / EVACUATE."
            )
        elif topic == "architecture":
            text = (
                "Mengacu pada arsitektur Multi-Agent RAG (Salve et al., 2024), tugas retrieval dibagi ke 3 agen spesialis "
                "(SQL telemetri seismik, NoSQL InaTEWS/InaBuoy, dan Graph dokumen materi). Lingkungan eksekusi terpusat "
                "menjalankan query masing-masing secara modular, lalu Agen Generatif menyintesis hanya konteks relevan "
                "dengan mekanisme fallback otomatis bila API LLM belum aktif."
            )
        elif steps:
            last = steps[-1]
            p = last["percept"]
            m = last["mbra"]
            conf_txt = f"{round(m['confidence'] * 100)}%" if m["confidence"] is not None else "belum dihitung"
            text = (
                f"Ringkasan sesi aktif (pembacaan #{last['index']}, M {p['magnitude']:.1f} SR, noise {round(p['noise'] * 100)}%): "
                f"Simple Reflex Agent memutuskan {last['sra']['level']}, sedangkan Model-Based Rational Agent memutuskan "
                f"{m['level_label']} dengan keyakinan {conf_txt} terhadap ambang C_MIN {c_min_pct}%. "
                f"Total alarm palsu sejauh ini: Agen Refleks {last['score']['sra']['false_alarms']}, "
                f"Agen Rasional {last['score']['mbra']['false_alarms']}."
            )
        else:
            text = (
                "Ketiga agen spesialis (Telemetri Seismik, InaTEWS/InaBuoy, dan Materi Kelompok 1) sudah siap mengeksekusi "
                "query. Jalankan satu skenario di tab Simulator atau pilih salah satu pertanyaan uji di atas untuk melihat "
                "sintesis lintas sumber data."
            )
        return text, "Fallback Lokal (isi GROQ_API_KEY di .env untuk sintesis Groq)"

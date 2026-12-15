import unittest

from app import create_app
from simulator.agents import ModelBasedRationalAgent, SimpleReflexAgent
from simulator.assistant import Assistant
from simulator.percept import InputError, Level, Percept
from simulator.scenarios import find
from simulator.session import Session


def run(scenario_id, c_min=0.85):
    s = Session(c_min)
    return [s.step(p) for p in find(scenario_id).steps], s


class AgentTests(unittest.TestCase):
    def test_sra_rule_1_and_2(self):
        sra = SimpleReflexAgent()
        loud = Percept(0, 4.0, 10, 0, 0, 0)
        calm = Percept(0, 3.9, 10, 0, 0, 0)
        self.assertEqual(sra.decide(loud).level, Level.EARTHQUAKE)
        self.assertEqual(sra.decide(calm).level, Level.MONITORING)

    def test_truck_fools_reflex_but_not_rational(self):
        steps, s = run("truk")
        self.assertTrue(all(e["sra"]["public_warning"] for e in steps))
        self.assertFalse(any(e["mbra"]["public_warning"] for e in steps))
        self.assertEqual(s.score["sra"]["false_alarms"], 5)
        self.assertEqual(s.score["mbra"]["false_alarms"], 0)

    def test_mining_never_confident(self):
        steps, _ = run("tambang")
        self.assertFalse(any(e["mbra"]["public_warning"] for e in steps))
        self.assertEqual(sum(e["sra"]["public_warning"] for e in steps), 2)

    def test_inland_warns_on_third_reading(self):
        steps, _ = run("darat")
        first = next(e["index"] for e in steps if e["mbra"]["public_warning"])
        self.assertEqual(first, 3)
        self.assertEqual(steps[-1]["mbra"]["level"], "EARTHQUAKE")

    def test_palu_reaches_tsunami(self):
        steps, _ = run("palu")
        self.assertEqual(steps[2]["mbra"]["level"], "TSUNAMI")
        self.assertTrue(steps[2]["mbra"]["tv"]["break_in"])

    def test_jayapura_is_slow(self):
        steps, _ = run("jayapura")
        first = next(e["index"] for e in steps if e["mbra"]["public_warning"])
        self.assertEqual(first, 6)

    def test_unclear_tsunami_escalates(self):
        steps, _ = run("tsunami_samar")
        levels = [e["mbra"]["level"] for e in steps]
        self.assertIn("EARTHQUAKE", levels)
        self.assertEqual(levels[-1], "TSUNAMI")
        self.assertLess(levels.index("EARTHQUAKE"), levels.index("TSUNAMI"))

    def test_warning_needs_confidence_at_or_above_c_min(self):
        for sid in ("truk", "tambang", "darat", "palu", "jayapura", "tsunami_samar"):
            steps, _ = run(sid)
            for e in steps:
                m = e["mbra"]
                if m["public_warning"] and m["confidence"] is not None and m["reasons"][-1].startswith("Keyakinan"):
                    self.assertGreaterEqual(m["confidence"], e["c_min"])

    def test_warning_clears_after_three_quiet_readings(self):
        agent = ModelBasedRationalAgent()
        for m in (5.5, 5.5, 5.5):
            agent.decide(Percept(0, m, 10, 0, 0, 0))
        self.assertEqual(agent.level, Level.EARTHQUAKE)
        for _ in range(2):
            agent.decide(Percept(0, 2.0, 10, 0, 0, 0))
        self.assertEqual(agent.level, Level.EARTHQUAKE)
        agent.decide(Percept(0, 2.0, 10, 0, 0, 0))
        self.assertEqual(agent.level, Level.MONITORING)

    def test_validation(self):
        with self.assertRaises(InputError):
            Percept.parse({"t": 0, "magnitude": 11, "depth_km": 1, "tsunami_potential": 0, "buoy_cm": 0, "noise": 0})
        with self.assertRaises(InputError):
            Percept.parse({"t": 0, "magnitude": 5})


class ApiTests(unittest.TestCase):
    def setUp(self):
        from pathlib import Path

        self.client = create_app(Assistant("", "x", Path("missing.md"))).test_client()
        self.h = {"X-Session": "test"}

    def test_step_and_reset(self):
        r = self.client.post("/api/step", json={"t": 0, "magnitude": 4.4, "depth_km": 2, "tsunami_potential": 0,
                                                 "buoy_cm": 0, "noise": 0.9, "source": "truk"}, headers=self.h)
        data = r.get_json()["data"]
        self.assertEqual(data["sra"]["level"], "EARTHQUAKE")
        self.assertEqual(data["mbra"]["level"], "MONITORING")
        self.assertEqual(self.client.post("/api/reset", headers=self.h).get_json()["data"]["steps"], [])

    def test_bad_input_returns_400(self):
        r = self.client.post("/api/step", json={"magnitude": "x"}, headers=self.h)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.get_json()["ok"])

    def test_chat_without_key_returns_503(self):
        r = self.client.post("/api/chat", json={"messages": [{"role": "user", "content": "halo"}]}, headers=self.h)
        self.assertEqual(r.status_code, 503)

    def test_c_min_bounds(self):
        self.assertEqual(self.client.post("/api/config", json={"c_min": 0.3}, headers=self.h).status_code, 400)
        self.assertEqual(self.client.post("/api/config", json={"c_min": 0.9}, headers=self.h).get_json()["data"]["c_min"], 0.9)

    def test_multi_agent_rag_endpoint(self):
        r = self.client.post("/api/rag", json={"question": "Kenapa Jayapura 2023 lebih sulit dari Palu?"}, headers=self.h)
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(len(data["agents"]), 3)
        self.assertTrue(all(a.get("schema") for a in data["agents"]))
        self.assertEqual(len(data["pipeline"]), 3)
        self.assertEqual(data["topic"], "jayapura")
        self.assertIn("Black Swan Earthquake", data["synthesis"]["answer"])
        self.assertEqual(self.client.post("/api/rag", json={"question": "   "}, headers=self.h).status_code, 400)


if __name__ == "__main__":
    unittest.main()

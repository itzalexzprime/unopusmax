import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SRC / "scripts"))


class UomTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(SRC / "agents", self.tmp / "agents")
        os.environ["UNOPUSMAX_HOME"] = str(self.tmp / "home")
        import importlib
        import uom

        self.uom = importlib.reload(uom)
        self.uom.ROOT = self.tmp  # rewrite the copy, never the real agents

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def model(self, name):
        return self.uom.read_model(name)

    def test_big_fable_switches_architect_and_debugger_only(self):
        self.uom.cmd_big("fable")
        self.assertEqual(self.model("architect"), "fable")
        self.assertEqual(self.model("debugger"), "fable")
        self.assertEqual(self.model("tracker"), "haiku")
        self.assertEqual(self.model("scout"), "haiku")
        self.assertEqual(self.model("builder"), "sonnet")

    def test_back_to_opus_and_persisted(self):
        self.uom.cmd_big("fable")
        self.uom.cmd_big("opus")
        self.assertEqual(self.model("architect"), "opus")
        self.assertEqual(self.uom.load_config()["big"], "opus")

    def test_tracker_is_never_switchable(self):
        with self.assertRaises(ValueError):
            self.uom.write_model("tracker", "fable")

    def test_frontmatter_stays_valid_after_switch(self):
        self.uom.cmd_big("fable")
        text = (self.tmp / "agents" / "architect.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertEqual(len(re.findall(r"^model:", text, re.M)), 1)

    def test_bad_inputs_rejected(self):
        self.assertEqual(self.uom.cmd_big("gpt"), 1)
        self.assertEqual(self.uom.cmd_mode("turbo"), 1)

    def test_mode_persists(self):
        self.uom.cmd_mode("cheap")
        self.assertEqual(self.uom.load_config()["mode"], "cheap")

    def _transcript(self, model, rows):
        path = self.tmp / "t.jsonl"
        lines = []
        for i, (inp, out) in enumerate(rows):
            lines.append(json.dumps({"message": {"role": "assistant", "id": f"m{i}", "model": model,
                         "usage": {"input_tokens": inp, "output_tokens": out}}}))
        path.write_text("\n".join(lines), encoding="utf-8")
        return str(path)

    def test_log_stop_prices_with_and_baseline(self):
        tp = self._transcript("claude-haiku-5-5", [(1_000_000, 1_000_000)])
        ev = {"agent_type": "unopusmax:scout", "agent_transcript_path": tp, "session_id": "s"}
        with mock.patch("sys.stdin", io.StringIO(json.dumps(ev))):
            self.uom.cmd_log_stop()
        row = json.loads((self.tmp / "home" / "usage.jsonl").read_text().splitlines()[0])
        self.assertAlmostEqual(row["with_usd"], 0.60)       # 0.10 + 0.50
        self.assertAlmostEqual(row["baseline_usd"], 24.0)   # 4 + 20 at opus

    def test_streaming_duplicates_counted_once(self):
        path = self.tmp / "d.jsonl"
        rec = lambda out: json.dumps({"message": {"role": "assistant", "id": "same", "model": "claude-haiku-5-5",
                                      "usage": {"input_tokens": 10, "output_tokens": out}}})
        path.write_text(rec(0) + "\n" + rec(50), encoding="utf-8")
        per = self.uom.read_transcript(str(path))
        self.assertEqual(per["haiku"]["out"], 50)
        self.assertEqual(per["haiku"]["in"], 10)

    def test_tracker_has_no_baseline(self):
        tp = self._transcript("claude-haiku-5-5", [(1000, 1000)])
        ev = {"agent_type": "tracker", "agent_transcript_path": tp}
        with mock.patch("sys.stdin", io.StringIO(json.dumps(ev))):
            self.uom.cmd_log_stop()
        row = json.loads((self.tmp / "home" / "usage.jsonl").read_text().splitlines()[0])
        self.assertEqual(row["baseline_usd"], 0.0)
        self.assertGreater(row["with_usd"], 0)

    def test_unknown_agent_ignored(self):
        tp = self._transcript("claude-haiku-5-5", [(1, 1)])
        ev = {"agent_type": "Explore", "agent_transcript_path": tp}
        with mock.patch("sys.stdin", io.StringIO(json.dumps(ev))):
            self.uom.cmd_log_stop()
        self.assertFalse((self.tmp / "home" / "usage.jsonl").exists())

    def test_fable_fallback_reverts_to_opus(self):
        self.uom.cmd_big("fable")
        tp = self._transcript("claude-opus-5-5", [(100, 100)])
        ev = {"agent_type": "architect", "agent_transcript_path": tp}
        with mock.patch("sys.stdin", io.StringIO(json.dumps(ev))):
            self.uom.cmd_log_stop()
        self.assertEqual(self.uom.load_config()["big"], "opus")
        self.assertEqual(self.model("architect"), "opus")
        self.assertIn("Fable", self.uom.load_config()["notice"])

    def test_stats_summary_and_escalations(self):
        rows = [
            {"agent": "builder", "with_usd": 1.0, "baseline_usd": 4.0, "models": {"sonnet": {"in": 5, "out": 5, "cw": 0, "cr": 0}}},
            {"agent": "debugger", "with_usd": 2.0, "baseline_usd": 2.0, "models": {"opus": {"in": 5, "out": 5, "cw": 0, "cr": 0}}},
        ]
        s = self.uom.summarize(rows)
        self.assertEqual(s["escalations"], 1)
        self.assertAlmostEqual(s["saved_usd"], 3.0)
        self.assertEqual(s["saved_pct"], 50.0)

    def test_empty_stats_no_divide_by_zero(self):
        self.assertEqual(self.uom.summarize([])["saved_pct"], 0.0)


if __name__ == "__main__":
    unittest.main()

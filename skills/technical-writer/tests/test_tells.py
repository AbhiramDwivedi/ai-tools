import json
import subprocess
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "tells.py"
SAMPLE_AI = SKILL_DIR / "tests" / "sample-ai.md"
SAMPLE_HUMAN = SKILL_DIR / "tests" / "sample-human.md"


def run_tells(*args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class TellsLinterTests(unittest.TestCase):
    def test_sample_ai_lights_up(self):
        proc = run_tells("--json", str(SAMPLE_AI))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        result = data[str(SAMPLE_AI)]
        kinds = {h["kind"] for h in result["hits"]}
        self.assertIn("AI-favoured word", kinds)
        self.assertIn("em dash", kinds)
        self.assertIn("'matters' frame", kinds)
        self.assertIn("signposting", kinds)
        self.assertGreaterEqual(len(result["hits"]), 15)
        self.assertTrue(result["warnings"])

    def test_sample_human_stays_quiet(self):
        proc = run_tells("--json", str(SAMPLE_HUMAN))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        result = data[str(SAMPLE_HUMAN)]
        self.assertEqual(result["hits"], [])
        self.assertEqual(result["warnings"], [])

    def test_ordinary_prose_and_ranges_stay_quiet(self):
        prose = (
            "Between 2020\u20132025, our team shipped a dependable parser and test harness. "
            "That said, it really needed better tests, docs, and benchmarks.\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--json", "-"],
            input=prose,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)["-"]
        self.assertEqual(result["hits"], [])
        self.assertEqual(result["warnings"], [])

    def test_soft_self_narration_is_flagged(self):
        prose = "The part that interests me is the tracking.\n"
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--json", "-"],
            input=prose,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        kinds = {h["kind"] for h in json.loads(proc.stdout)["-"]["hits"]}
        self.assertIn("narrated significance", kinds)

    def test_x_is_y_not_z_contrast_is_flagged(self):
        prose = 'In incidents, "resolved" is a claim with a half-life, not a state.\n'
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--json", "-"],
            input=prose,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        kinds = {h["kind"] for h in json.loads(proc.stdout)["-"]["hits"]}
        self.assertIn("negative parallelism (X is Y, not Z)", kinds)

    def test_missing_file_returns_clean_error(self):
        proc = run_tells(str(SKILL_DIR / "tests" / "does-not-exist.md"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("cannot read", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_unknown_flag_returns_usage_error(self):
        proc = run_tells("--not-a-flag")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("unknown option", proc.stderr)


if __name__ == "__main__":
    unittest.main()

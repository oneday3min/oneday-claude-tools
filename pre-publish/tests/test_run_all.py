import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import ROOT

PY = [sys.executable, "-X", "utf8", "-I", "-B"]
EX = ROOT / "examples"


def run(script, *args):
    p = subprocess.run(PY + [str(ROOT / "scripts" / script), *map(str, args)], capture_output=True,
                       encoding="utf-8", cwd=ROOT)
    return p.returncode, p.stdout


def write(d, name, text):
    p = Path(d) / name
    p.write_text(text, encoding="utf-8")
    return p


class ExitCodeTest(unittest.TestCase):
    def test_codes(self):
        with tempfile.TemporaryDirectory() as d:
            crit = write(d, "c.md", "# 제목\n\n연락처 010-" + "0000-1234\n")
            major = write(d, "m.md", "# 제목\n\n획기적인 도구입니다.\n")
            minor = write(d, "n.md", "# 제목\n\n그냥 씁니다.\n")
            clean = write(d, "ok.md", "# 제목\n\n회의록을 3줄로 줄여 줍니다.\n")
            self.assertEqual(run("run_all.py", crit)[0], 2)
            self.assertEqual(run("run_all.py", major)[0], 1)
            self.assertEqual(run("run_all.py", minor)[0], 0)
            self.assertEqual(run("run_all.py", clean)[0], 0)
            self.assertEqual(run("run_all.py", minor, crit)[0], 2)          # worst file wins
            self.assertEqual(run("run_all.py", Path(d) / "missing.md")[0], 3)
            self.assertEqual(run("run_all.py", crit, "--stages", "2")[0], 0)  # stage 2 alone ignores the phone
            self.assertEqual(run("run_all.py", clean, "--stages", "9")[0], 3)
            for script in ("draft_check.py", "ai_tone.py", "privacy_check.py", "format_check.py"):
                with self.subTest(script=script):
                    self.assertEqual(run(script, clean)[0], 0)
                    self.assertEqual(run(script, Path(d) / "missing.md")[0], 3)
            self.assertEqual(run("privacy_check.py", crit)[0], 2)
            self.assertEqual(run("ai_tone.py", major)[0], 1)

    def test_json(self):
        code, out = run("run_all.py", EX / "before.md", "--json")
        data = json.loads(out)
        self.assertEqual(data["exit"], code)
        self.assertTrue(data["files"])


class ExamplesTest(unittest.TestCase):
    def counts(self, path):
        _, out = run("run_all.py", path, "--json")
        fs = next(iter(json.loads(out)["files"].values()))
        c = {}
        for f in fs:
            c[f["stage"]] = c.get(f["stage"], 0) + 1
        return c

    def test_before_has_hits_in_every_stage_and_after_is_clean(self):
        b, a = self.counts(EX / "before.md"), self.counts(EX / "after.md")
        for stage in ("1-draft", "2-ai-tone", "3-privacy", "4-format"):
            self.assertGreater(b.get(stage, 0), a.get(stage, 0), stage)
        self.assertEqual(a, {})
        self.assertEqual(run("run_all.py", EX / "after.md")[0], 0)
        self.assertEqual(run("run_all.py", EX / "before.md")[0], 2)

    def test_after_passes_the_stage2_rewrite_gate(self):
        import ai_tone
        before = (EX / "before.md").read_text(encoding="utf-8")
        after = (EX / "after.md").read_text(encoding="utf-8")
        fs = ai_tone.check(after, ai_tone.load_rules(), original=before)
        self.assertFalse([f for f in fs if f["id"] in ("REINJECTED",) or (f["id"] == "CHANGE_RATE" and f["sev"] == "Major")])
        # the only numbers that changed are the fake private ones removed in stage 3
        changed = [f for f in fs if f["id"] == "NUMBERS_CHANGED"]
        self.assertEqual(len(changed), 1)
        for n in changed[0]["match"].split():
            self.assertNotIn(n, after)

    def test_readme_numbers_match_a_live_run(self):
        _, out = run("run_all.py", EX / "after.md", "--before", EX / "before.md")
        table = [ln for ln in out.splitlines() if ln.startswith("| ") and "->" in ln]
        self.assertTrue(table)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for ln in table:
            self.assertIn(ln, readme)


if __name__ == "__main__":
    unittest.main()

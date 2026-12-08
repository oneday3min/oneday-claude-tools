import json
import tempfile
import unittest
from pathlib import Path

from tests import ROOT  # noqa: F401
import ai_tone as A
from _common import RuleError

RULES = A.load_rules()


def ids(fs):
    return [f["id"] for f in fs]


class AiToneTest(unittest.TestCase):
    def test_single_hit_rules(self):
        self.assertIn("KO_HYPE", ids(A.check("획기적인 도구입니다.", RULES)))
        self.assertIn("KO_WRAPUP", ids(A.check("결론적으로 좋습니다.", RULES)))
        self.assertIn("EN_VOCAB", ids(A.check("Let us delve into the logs.", RULES)))
        self.assertIn("EN_THROAT", ids(A.check("It's worth noting that it works.", RULES)))

    def test_density_threshold(self):
        one = "이 문서를 통해 배웁니다."
        self.assertNotIn("KO_THROUGH", ids(A.check(one, RULES)))
        three = "\n".join([one] * 3)
        self.assertEqual(ids(A.check(three, RULES)).count("KO_THROUGH"), 3)

    def test_protected_spans(self):
        self.assertEqual(A.check("예시 문장 「획기적인 변화」는 피하세요.", RULES), [])
        self.assertEqual(A.check("```\n획기적인 코드 주석\n```\n", RULES), [])
        self.assertEqual(A.check("`delve` is the word to avoid.", RULES), [])
        self.assertEqual(A.check("획기적인 예시 줄 <!-- pre-publish: allow -->", RULES), [])

    def test_heading_scanned_hashtags_not(self):
        self.assertIn("KO_HYPE", ids(A.check("# 획기적인 제목", RULES)))
        self.assertEqual(A.check("#획기적인 #태그", RULES), [])

    def test_rhythm_flat(self):
        flat = " ".join(["이 문장은 길이가 거의 같습니다."] * 6)
        self.assertIn("RHYTHM_FLAT", ids(A.check(flat, RULES)))

    def test_against_original(self):
        orig = "회의록을 3줄로 줄입니다. 매일 씁니다."
        self.assertEqual(A.check(orig, RULES, original=orig), [])
        re_injected = "회의록을 3줄로 줄입니다. 결론적으로 매일 씁니다."
        self.assertIn("REINJECTED", ids(A.check(re_injected, RULES, original=orig)))
        self.assertIn("NUMBERS_CHANGED", ids(A.check("회의록을 5줄로 줄입니다. 매일 씁니다.", RULES, original=orig)))
        self.assertIn("CHANGE_RATE", ids(A.check("완전히 다른 글이 되었고 내용도 새로 썼다.", RULES, original=orig)))

    def test_bad_rule_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.json"
            p.write_text(json.dumps({"rules": [{"id": "X", "sev": "Huge", "pattern": "a"}]}), encoding="utf-8")
            with self.assertRaises(RuleError):
                A.load_rules(p)
            p.write_text(json.dumps({"rules": [{"id": "X", "sev": "Minor", "pattern": "("}]}), encoding="utf-8")
            with self.assertRaises(RuleError):
                A.load_rules(p)


if __name__ == "__main__":
    unittest.main()

"""Sensitive-looking strings are glued together at run time so this file itself scans clean."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests import ROOT
import privacy_check as P

RULES = P.load_rules()
PHONE = "010-" + "0000-" + "1234"
KEY = "sk-" + "FAKE" * 6
WALLET = "0x" + "1" * 40
CLIENT = "가나다" + "랩"
FREE_MAIL = "someone" + "@" + "naver" + ".com"
ORG_MAIL = "help" + "@" + "example" + ".com"
USER_PATH = "C:" + "\\" + "Users" + "\\" + "someone" + "\\" + "notes.md"


def top(text, rules=RULES):
    fs = P.check(text, rules)
    return {(f["id"], f["sev"]) for f in fs}


class HitTest(unittest.TestCase):
    def test_each_rule_hits(self):
        cases = {
            ("SECRET", "Critical"): f"설정: API_KEY={KEY}",
            ("PHONE", "Critical"): f"연락처 {PHONE} 로 주세요",
            ("RRN", "Critical"): "번호 900101-" + "1234567",
            ("CARD", "Critical"): "카드 1234-" + "5678-9012-3456",
            ("ACCOUNT", "Critical"): "국민은행 123456-" + "01-234567 (예금주 홍길동)",
            ("WALLET", "Critical"): f"받는 주소 {WALLET}",
            ("MONEY_CLUE", "Critical"): "이번 달 제 수익 +312" + "만" + " 원",
            ("CUSTOMER", "Major"): f"고객사 {CLIENT} 요청으로 올렸어요",
            ("INTERNAL_PATH", "Major"): f"파일은 {USER_PATH}",
            ("EMAIL", "Major"): f"자료는 {FREE_MAIL} 로",
            ("EMAIL_ORG", "Minor"): f"문의 {ORG_MAIL}",
            ("PRIVATE_IP", "Minor"): "서버 192." + "168.0.10 에 접속",
            ("REF_LINK", "Minor"): "https://example.com/join?ref" + "=abc",
            ("TRACKING", "Minor"): "https://example.com/a?utm_source" + "=x",
        }
        for want, text in cases.items():
            with self.subTest(want=want):
                self.assertIn(want, top(text))

    def test_password(self):
        self.assertIn(("SECRET", "Critical"), top("아이디 tester / 비번" + ": Abcd1234!"))
        self.assertEqual(top("비번" + ": ****"), set())

    def test_trade_numbers(self):
        self.assertIn(("MONEY_CLUE", "Critical"), top("체결 금액 1,240,000" + "원 · 체결 시" + "각 09:31:" + "22"))
        self.assertIn(("MONEY_CLUE", "Critical"), top("I made $" + "3,200 last week"))

    def test_sponsor_rules_need_marker(self):
        neg = "솔직히 생각보다 느리고 실망했어요."
        self.assertEqual(top(neg), set())
        self.assertIn(("SPONSOR_NEG", "Major"), top("본 콘텐츠는 제작비를" + " 제공받아" + " 제작했습니다.\n" + neg))
        self.assertIn(("SPONSOR_MEASURE", "Major"), top("#" + "광고\n직접 재 보니 38초 걸렸어요."))
        self.assertIn(("SPONSOR_NEG", "Major"), top("#" + "ad\nHonestly it felt slow."))

    def test_relative_date_only_in_scheduled(self):
        self.assertEqual(top("이벤트는 내일 마감이에요."), set())
        self.assertIn(("RELATIVE_DATE", "Minor"), top("상태: 예약 2026-01-05 09:00\n\n이벤트는 내일 마감이에요."))


class NoFalseAlarmTest(unittest.TestCase):
    """Fake pass cases: official prices, maintenance times, 'my math' phrasing, examples, dates."""

    def test_pass_cases(self):
        clean = [
            "공식 요금은 월 30달러이고 연간 결제면 20% 할인돼요.",
            "점검은 09:01부터 11:00까지 진행됩니다.",
            "남은 상금은 12,750달러(제 셈)이에요.",
            "(1초 0.08달러, 2.5크레딧을 제가 곱한 값)",
            "고객센터 예시는 1,001원 입금에서 시작해요.\n매수가 체결돼 거래금액 999.9985원,",
            "국민은행 이벤트 2026-12-06 시작",
            "유료 광고에 쓰는 것까지 들어갑니다.\n제일 아쉬웠어요.",
            "우리 영상 33번을 세어 봤어요.",
            "Our plan costs $10 a month.",
            "버전 10.5.3 배포",
            "축약 주소 0x1234…abcd 로 보내요",
        ]
        for text in clean:
            with self.subTest(text=text):
                self.assertEqual(P.check(text, RULES), [])

    def test_allow_markers(self):
        self.assertEqual(P.check("pre-publish: allow" + "-money\n\n제 수익 +312" + "만" + " 원", RULES), [])
        self.assertEqual(P.check(f"예시 번호 {PHONE} <!-- pre-publish: allow -->", RULES), [])

    def test_same_line_counted_once(self):
        fs = P.check("제 계좌 잔액은 1,234,567" + "원", RULES)
        self.assertEqual([f["id"] for f in fs], ["MONEY_CLUE"])


class LocalListTest(unittest.TestCase):
    def test_local_json_merges_lists(self):
        with tempfile.TemporaryDirectory() as d:
            rules = Path(d) / "privacy.json"
            shutil.copy(ROOT / "rules" / "privacy.json", rules)
            (Path(d) / "privacy.local.json").write_text(
                json.dumps({"lists": {"customer_names": ["Zeta" + "Corp"], "public_emails": [ORG_MAIL]}}), encoding="utf-8")
            r = P.load_rules(rules)
            self.assertIn(("CUSTOMER", "Major"), top("met " + "Zeta" + "Corp today", r))
            self.assertEqual(top(f"문의 {ORG_MAIL}", r), set())


class RepoScanTest(unittest.TestCase):
    def test_ignore_file_and_skip_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.md").write_text(f"call {PHONE}\n", encoding="utf-8")
            (root / "b.md").write_text(f"call {PHONE}\n", encoding="utf-8")
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "c.md").write_text(f"call {PHONE}\n", encoding="utf-8")
            (root / ".prepublishignore").write_text("# fixtures\nb.md\n", encoding="utf-8")
            self.assertEqual(list(P.scan_repo(root, RULES)), ["a.md"])

    def test_this_repo_is_clean(self):
        self.assertEqual(P.scan_repo(ROOT, RULES), {})


if __name__ == "__main__":
    unittest.main()

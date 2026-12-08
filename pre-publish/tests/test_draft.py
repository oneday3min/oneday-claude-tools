import unittest

from tests import ROOT  # noqa: F401  (puts scripts/ on sys.path)
import draft_check as D


def ids(fs):
    return [f["id"] for f in fs]


class DraftTest(unittest.TestCase):
    def test_clean_article(self):
        self.assertEqual(D.check("# 짧은 제목\n\n핵심부터 말합니다. 둘째 문장입니다.\n"), [])

    def test_title_missing_and_post_kind(self):
        self.assertIn("TITLE_MISSING", ids(D.check("제목 없이 바로 본문.\n")))
        self.assertEqual(D.check("제목 없이 바로 본문.\n", kind="post"), [])

    def test_front_matter_title(self):
        self.assertEqual(D.check("---\ntitle: 앞머리 제목\n---\n\n본문 첫 줄입니다.\n"), [])

    def test_title_long_period_multi(self):
        fs = ids(D.check("# " + "가" * 61 + ".\n\n본문.\n\n# 두 번째\n"))
        for rid in ("TITLE_LONG", "TITLE_PERIOD", "TITLE_MULTI"):
            self.assertIn(rid, fs)

    def test_lead_lines(self):
        self.assertIn("LEAD_PREAMBLE", ids(D.check("# 제목\n\n이 글에서는 무엇을 알아보겠습니다.\n")))
        self.assertIn("LEAD_PREAMBLE", ids(D.check("# T\n\nIn this post, we look at logs.\n")))
        self.assertIn("LEAD_GREETING", ids(D.check("# 제목\n\n안녕하세요, 오늘도 왔어요.\n")))
        self.assertIn("LEAD_HANDLE", ids(D.check("@someone 새 기능 나왔네요\n", kind="post")))
        self.assertIn("LEAD_LONG", ids(D.check("# 제목\n\n" + "가" * 130 + ".\n")))

    def test_placeholder_skips_code_and_quotes(self):
        self.assertIn("PLACEHOLDER", ids(D.check("# 제목\n\n본문.\n\n자세한 건 [링크] 참고.\n")))
        self.assertIn("PLACEHOLDER", ids(D.check("# 제목\n\n본문.\n\nTODO: 그림\n")))
        self.assertEqual(D.check("# 제목\n\n본문.\n\n```\n# TODO in code\n```\n"), [])
        self.assertEqual(D.check("# 제목\n\n본문에서 「TODO」라는 낱말을 설명.\n"), [])

    def test_length(self):
        self.assertIn("LENGTH_OVER", ids(D.check("가" * 141, kind="post", x_mode=True)))   # 141 x 2 = 282 > 280
        self.assertEqual(D.check(("가나다. " * 35).strip(), kind="post", x_mode=True), [])   # 279 weighted
        self.assertIn("LENGTH_OVER", ids(D.check("# t\n\n" + "a" * 50, max_chars=40)))
        self.assertIn("LENGTH_UNDER", ids(D.check("# t\n\nshort", min_chars=100)))

    def test_xlen(self):
        self.assertEqual(D.xlen("ab가"), 4)
        self.assertEqual(D.xlen("https://example.com/" + "x" * 50), 23)

    def test_empty(self):
        self.assertEqual(ids(D.check("\n\n")), ["EMPTY"])


if __name__ == "__main__":
    unittest.main()

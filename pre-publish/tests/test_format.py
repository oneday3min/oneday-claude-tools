import unittest

from tests import ROOT  # noqa: F401
import format_check as F


def ids(fs):
    return [f["id"] for f in fs]


class FormatTest(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(F.check("# 제목\n\n첫 문장입니다. 둘째는 짧아요. 셋째도 끝.\n"), [])

    def test_ending_repeat(self):
        fs = F.check("편리해요. 간단해요. 정확해요.\n")   # the last two characters repeat
        self.assertEqual(ids(fs), ["ENDING_REPEAT"])
        self.assertEqual(F.check("편리해요. 빠릅니다. 정확해요.\n"), [])
        # a run of four is one finding, not two
        self.assertEqual(ids(F.check("편리해요. 간단해요. 정확해요. 깔끔해요.\n")).count("ENDING_REPEAT"), 1)

    def test_ending_ignores_code_and_headings(self):
        self.assertEqual(F.check("```\n편리해요.\n간단해요.\n정확해요.\n```\n"), [])
        self.assertEqual(F.check("## 편리해요\n## 간단해요\n## 정확해요\n"), [])

    def test_lists_and_front_matter(self):
        steps = "1. 고치지 않는다.\n2. 더하지 않는다.\n3. 사용자에게 묻는다.\n"
        self.assertEqual(F.check(steps), [])
        self.assertEqual(F.check("---\nname: x\n---\n\n본문입니다.\n\n---\n\n끝.\n"), [])
        self.assertIn("ENDING_REPEAT", ids(F.check("머리말. 편리해요. 간단해요. 정확해요.\n- 목록\n")))
        self.assertNotIn("LONG_PARAGRAPH", ids(F.check("".join(f"- 항목 {k}번은 길게 씁니다\n" for k in range(10)), para_max=40)))

    def test_word_repeat(self):
        self.assertIn("WORD_REPEAT", ids(F.check("기능 하나. 기능 둘. 기능 셋. 기능 넷.\n")))

    def test_duplicates(self):
        self.assertIn("DUP_FIRST_LINE", ids(F.check("첫 줄\n본문\n첫 줄\n")))
        self.assertIn("DUP_PAIR", ids(F.check("가나\n다라\n마바\n가나\n다라\n")))
        self.assertIn("DUP_LINE", ids(F.check("x\n이 줄은 열다섯 글자를 넘는 줄입니다\ny\n이 줄은 열다섯 글자를 넘는 줄입니다\n")))

    def test_markdown_form(self):
        self.assertIn("CODE_FENCE_OPEN", ids(F.check("본문\n```\ncode\n")))
        self.assertIn("EMPTY_LINK", ids(F.check("[가격표]() 참고\n")))
        self.assertIn("HEADING_SKIP", ids(F.check("## 둘\n\n#### 넷\n")))
        self.assertIn("BULLET_MIX", ids(F.check("- 하나\n* 둘\n")))
        self.assertIn("BLANK_LINES", ids(F.check("a\n\n\n\nb\n")))
        self.assertIn("BRACKET", ids(F.check("괄호가 (안 닫힘\n")))
        self.assertNotIn("BRACKET", ids(F.check("[글](https://example.com/a_(b)) 링크\n")))
        self.assertIn("DOUBLE_SPACE", ids(F.check("낱말  사이\n")))
        self.assertIn("HASHTAG_MANY", ids(F.check("#a #b #c #d #e #f\n")))
        self.assertIn("LONG_PARAGRAPH", ids(F.check("가" * 50 + "\n", para_max=40)))

    def test_published_match(self):
        self.assertEqual(F.check("가나다\n", published="가나다  \r\n"), [])
        fs = F.check("가나다\n라마\n", published="가나다\n라바\n")
        self.assertEqual(ids(fs), ["PUBLISHED_MISMATCH"])
        self.assertEqual(fs[0]["line"], 2)


if __name__ == "__main__":
    unittest.main()

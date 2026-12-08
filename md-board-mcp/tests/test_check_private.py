import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_private as C  # noqa: E402


def _w(d, name, text):
    (d / name).write_text(text, encoding="utf-8")


def test_clean(tmp_path):
    _w(tmp_path, "a.md", "nothing private here\nhttps://example.org/x\n")
    assert C.scan(tmp_path) == []
    assert C.main([str(tmp_path)]) == 0


def test_hits(tmp_path):
    bad = ["C:" + r"\Users\someone\x", "see D:" + "/work/file", "mail me: a.b" + "@example.com",
           "010-" + "1234-5678", "900101-" + "1234567", "token sk-" + "abcdefghijklmnopqrstuv",
           "AKIA" + "ABCDEFGHIJKLMNOP", "ghp_" + "abcdefghijklmnopqrstuvwxyz"]
    for i, line in enumerate(bad):
        _w(tmp_path, f"f{i}.txt", line + "\n")
    hits = C.scan(tmp_path)
    assert {h.split(":")[0] for h in hits} == {f"f{i}.txt" for i in range(len(bad))}
    assert C.main([str(tmp_path)]) == 1


def test_private_words_and_skips(tmp_path):
    _w(tmp_path, ".private_words", "# comment\nAcmeSecretCo\n")
    _w(tmp_path, "a.py", "x = 'acmesecretco'\n")
    (tmp_path / ".venv").mkdir()
    _w(tmp_path / ".venv", "b.py", "C:" + "/Users/x\n")
    _w(tmp_path, "c.md", "C:" + "/Users/x  # check_private: allow\n")
    assert C.scan(tmp_path) == ["a.py:1: private word"]


def test_repo_itself_is_clean():
    assert C.scan(ROOT) == []

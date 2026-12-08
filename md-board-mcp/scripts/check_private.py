"""Fail (exit 1) if any text file in the repo holds personal data or local paths.

Checks: Windows user paths, drive-letter paths, e-mail addresses, phone numbers (010-xxxx-xxxx),
resident-number-like ids, API-key-like strings, and any word in an optional git-ignored `.private_words` file.
Usage: python scripts/check_private.py [repo_dir]
"""
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
TEXT = {".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml", ".cfg", ".ini", ".gitignore", ""}
RULES = [
    ("user path", re.compile(r"[A-Za-z]:[\\/]+Users[\\/]", re.I)),
    ("drive path", re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?![\\/])")),
    ("e-mail", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("phone", re.compile(r"\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b")),
    ("resident id", re.compile(r"\b\d{6}-[1-4]\d{6}\b")),
    ("api key", re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|xox[bp]-[A-Za-z0-9-]{10,})")),
]
ALLOW = "check_private: allow"   # put on a line that must keep a pattern (e.g. a test fixture)


def scan(root: Path) -> list[str]:
    words = []
    pw = root / ".private_words"   # pre-publish: allow
    if pw.is_file():
        words = [w.strip() for w in pw.read_text(encoding="utf-8").splitlines() if w.strip() and not w.startswith("#")]
    hits = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name == ".private_words" or SKIP_DIRS & set(p.relative_to(root).parts):
            continue
        if p.suffix.lower() not in TEXT and p.name not in {"LICENSE", ".gitignore"}:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if ALLOW in line:
                continue
            for name, rx in RULES:
                if rx.search(line):
                    hits.append(f"{p.relative_to(root)}:{n}: {name}")
            for w in words:
                if w.lower() in line.lower():
                    hits.append(f"{p.relative_to(root)}:{n}: private word")
    return hits


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent
    hits = scan(root)
    for h in hits:
        print(h)
    print(f"{len(hits)} hit(s)" if hits else "clean")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())

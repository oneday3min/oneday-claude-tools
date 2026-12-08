"""Stage 1 - draft shape: title, first line, length, leftover placeholders.

Usage: python -X utf8 -I -B scripts/draft_check.py post.md [--kind article|post] [--max-chars N] [--min-chars N] [--x]
Exit: Critical 2 / Major 1 / Minor only or none 0 / read error 3.
"""
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # -I does not add the script folder

import re
import sys

from _common import ALLOW_LINE, cli, code_mask, finding, strip_quotes

STAGE = "1-draft"
TITLE_MAX = 60
LEAD_MAX = 120

PREAMBLE = re.compile(
    r"^(?:이\s*글에서는|이번\s*글에서는|오늘은[^.!?\n]{0,30}(?:알아보|소개해|이야기해|살펴보)|"
    r"지금부터[^.!?\n]{0,20}(?:알아보|소개|살펴보)|"
    r"in\s+this\s+(?:post|article|guide|blog)|have\s+you\s+ever\s+wondered|in\s+today'?s\s+[\w-]+\s+world|"
    r"let'?s\s+dive\s+in)", re.I)
GREETING = re.compile(r"^(?:안녕하세요|여러분\s*안녕|hello\s+(?:everyone|friends)|hi\s+(?:everyone|all))", re.I)
PLACEHOLDER = re.compile(
    r"(?<![A-Za-z])(?:TODO|TBD|FIXME|XXX)(?![A-Za-z])|lorem\s+ipsum|\[(?:링크|link|이미지|image|url|URL)\]|"
    r"\((?:링크|link|url|URL)\)|\{\{[^}\n]*\}\}|<\s*여기에[^>\n]*>|○○|△△")


def xlen(s):
    """Weighted length as X (Twitter) counts it: CJK 2, ASCII and common punctuation 1, URL 23."""
    n = 0
    for c in s:
        o = ord(c)
        n += 1 if (o <= 4351 or 8192 <= o <= 8205 or 8208 <= o <= 8223 or 8242 <= o <= 8247) else 2
    n -= sum(len(u) - 23 for u in re.findall(r"https?://\S+", s))
    return n


def split_front_matter(lines):
    """Return (front_matter_title or None, index of first body line)."""
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                title = None
                for ln in lines[1:i]:
                    m = re.match(r"\s*title\s*:\s*(.+)", ln)
                    if m:
                        title = m.group(1).strip().strip("'\"")
                return title, i + 1
    return None, 0


def check(text, kind="article", max_chars=None, min_chars=None, x_mode=False):
    lines = text.splitlines()
    out = []
    fm_title, start = split_front_matter(lines)
    body_idx = [i for i in range(start, len(lines)) if lines[i].strip()]
    if not body_idx:
        return [finding(STAGE, "EMPTY", "Major", "본문이 비어 있음 / empty body", 1)]

    # title
    mask = code_mask(lines)
    h1 = [i for i in body_idx if not mask[i] and re.match(r"#\s+\S", lines[i])]
    first = body_idx[0]
    title_line = None
    if fm_title:
        title, title_line = fm_title, 1
    elif h1 and h1[0] == first:
        title, title_line = re.sub(r"^#\s+", "", lines[first]).strip(), first + 1
    else:
        title = None
    if kind == "article":
        if title is None:
            out.append(finding(STAGE, "TITLE_MISSING", "Major", "제목 없음(맨 위 # 제목) / no title", first + 1, lines[first].strip()))
        else:
            if len(title) > TITLE_MAX:
                out.append(finding(STAGE, "TITLE_LONG", "Minor", f"제목이 {len(title)}자(> {TITLE_MAX}) / long title", title_line, title))
            if re.search(r"[.。]$", title):
                out.append(finding(STAGE, "TITLE_PERIOD", "Minor", "제목 끝 마침표 / title ends with a period", title_line, title))
        if len(h1) > 1:
            out.append(finding(STAGE, "TITLE_MULTI", "Minor", f"# 제목이 {len(h1)}개 / several H1", h1[1] + 1, lines[h1[1]].strip()))

    # first body line (after the title, skipping headings, images and HTML comments)
    lead = None
    for i in body_idx:
        s = lines[i].strip()
        if (title_line and i + 1 == title_line) or s.startswith(("#", "![", "<!--", "---")) or mask[i]:
            continue
        lead = i
        break
    if lead is not None and ALLOW_LINE not in lines[lead]:
        s = lines[lead].strip()
        if PREAMBLE.search(s):
            out.append(finding(STAGE, "LEAD_PREAMBLE", "Major", "첫 줄이 예고·뜸 들이기 - 결론부터 / lead line announces instead of saying", lead + 1, s))
        elif GREETING.search(s):
            out.append(finding(STAGE, "LEAD_GREETING", "Minor", "첫 줄이 인사 - 핵심을 먼저 / lead line is a greeting", lead + 1, s))
        if s.startswith("@"):
            out.append(finding(STAGE, "LEAD_HANDLE", "Minor", "첫 글자 @ - SNS에서 답글처럼 보임 / starts with @", lead + 1, s))
        first_sentence = re.split(r"(?<=[.!?。])\s", s)[0]
        if len(first_sentence) > LEAD_MAX:
            out.append(finding(STAGE, "LEAD_LONG", "Minor", f"첫 문장 {len(first_sentence)}자(> {LEAD_MAX}) / long lead sentence", lead + 1, first_sentence))

    # placeholders left in the draft
    for i, ln in enumerate(lines):
        if mask[i] or ALLOW_LINE in ln:
            continue
        m = PLACEHOLDER.search(strip_quotes(ln))
        if m:
            out.append(finding(STAGE, "PLACEHOLDER", "Major", "채우지 않은 자리표시 / leftover placeholder", i + 1, m.group(0)))

    # length
    body_text = "\n".join(lines[start:]).strip()
    n = xlen(body_text) if x_mode else len(body_text)
    unit = "X weighted" if x_mode else "chars"
    limit = max_chars if max_chars is not None else (280 if x_mode else None)
    if limit is not None and n > limit:
        out.append(finding(STAGE, "LENGTH_OVER", "Major", f"길이 {n} {unit} > {limit} / too long", 1, f"{n}/{limit}"))
    if min_chars is not None and n < min_chars:
        out.append(finding(STAGE, "LENGTH_UNDER", "Minor", f"길이 {n} {unit} < {min_chars} / too short", 1, f"{n}/{min_chars}"))
    return out


def add_args(ap):
    ap.add_argument("--kind", choices=["article", "post"], default="article",
                    help="article = blog/README/notes (title required); post = SNS post (no title check)")
    ap.add_argument("--max-chars", type=int)
    ap.add_argument("--min-chars", type=int)
    ap.add_argument("--x", action="store_true", help="count length the way X does (limit 280 unless --max-chars)")


def run(text, a):
    return check(text, kind=a.kind, max_chars=a.max_chars, min_chars=a.min_chars, x_mode=a.x)


if __name__ == "__main__":
    sys.exit(cli("1-draft", run, add_args))

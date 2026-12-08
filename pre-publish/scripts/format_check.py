"""Stage 4 - line breaks, Markdown form, repeated endings and duplicated lines.

Usage: python -X utf8 -I -B scripts/format_check.py post.md [--para-max 600] [--published pasted.txt]
  --published: the text as it sits in the editor or on the live page; it must match the draft exactly
               (after normalizing line endings and trailing spaces).
Exit: Critical 2 / Major 1 / Minor only or none 0 / read error 3.
"""
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # -I does not add the script folder

import re
import sys

from _common import ALLOW_LINE, cli, code_mask, finding, read_text, strip_quotes

STAGE = "4-format"
PARA_MAX = 600
HASHTAG_MAX = 5
PARTICLE = re.compile(r"(은|는|이|가|을|를|에|의|도|로|과|와|만|에서|으로)$")
STOPWORDS = {"the", "and", "for", "with", "that", "this", "you", "are", "있다", "있어요", "합니다", "하는", "그리고"}


def norm(s):
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    s = "\n".join(ln.rstrip() for ln in s.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", s).strip()


LIST_ITEM = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")
RULE_LINE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


def skip_mask(lines):
    """True for lines in ``` blocks or in a leading --- front matter block."""
    mask = code_mask(lines)
    if lines and lines[0].strip() == "---":
        for k in range(1, len(lines)):
            if lines[k].strip() == "---":
                for m in range(k + 1):
                    mask[m] = True
                break
    return mask


def prose_lines(text):
    """(index, line) for lines that hold running prose: no code, headings, tables, hashtags-only, links-only."""
    lines = text.splitlines()
    mask = skip_mask(lines)
    out = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if mask[i] or not s or ALLOW_LINE in ln or s.startswith(("#", "|", "http", "![", "<!--", "---")):
            continue
        out.append((i, s))
    return out


def sentence_runs(text):
    """Runs of [(line index, sentence)] in running prose. Headings, list items and tables end a run:
    list items are steps or bullets, where the same ending is the norm, not a tic."""
    runs, cur = [], []
    prose = dict(prose_lines(text))
    for i, ln in enumerate(text.splitlines()):
        s = ln.strip()
        if s.startswith(("#", "|")) or LIST_ITEM.match(ln):
            if cur:
                runs.append(cur)
            cur = []
            continue
        if i not in prose:
            continue
        s = re.sub(r"^>\s*", "", prose[i])
        for part in re.split(r"(?<=[.?!。])\s+", s):
            part = re.sub(r"[\s.?!~…ㅋㅎ\"」』)\]]+$", "", part)
            part = re.sub(r"[^\w가-힣]+$", "", part)
            if len(part) >= 2:
                cur.append((i, part))
    if cur:
        runs.append(cur)
    return runs


def check(text, para_max=PARA_MAX, published=None):
    lines = text.splitlines()
    mask = skip_mask(lines)
    out = []

    # same ending three times in a row (within one stretch of prose)
    for ends in sentence_runs(text):
        tails = [e[-2:] for _, e in ends]
        i = 0
        while i < len(tails) - 2:
            if tails[i] == tails[i + 1] == tails[i + 2]:
                j = i + 3
                while j < len(tails) and tails[j] == tails[i]:
                    j += 1
                out.append(finding(STAGE, "ENDING_REPEAT", "Major", f"같은 끝맺음 「~{tails[i]}」 {j - i}번 연속 / same ending in a row",
                                   ends[i][0] + 1, " / ".join(e[-10:] for _, e in ends[i:j])))
                i = j
            else:
                i += 1

    # repeated words (threshold grows with length)
    words = {}
    first_line = {}
    prose = prose_lines(text)
    for li, s in prose:
        for w in re.findall(r"[가-힣A-Za-z]{2,}", strip_quotes(s)):
            w = PARTICLE.sub("", w) if len(w) > 2 else w
            w = w.lower()
            if len(w) < 2 or w in STOPWORDS:
                continue
            words[w] = words.get(w, 0) + 1
            first_line.setdefault(w, li)
    total = sum(words.values())
    limit = max(4, total // 40)
    for w, n in sorted(words.items(), key=lambda x: -x[1]):
        if n >= limit:
            out.append(finding(STAGE, "WORD_REPEAT", "Minor", f"낱말 「{w}」 {n}번(기준 {limit}) / repeated word", first_line[w] + 1, w))

    # duplicated lines
    nonblank = [(i, ln.strip()) for i, ln in enumerate(lines) if ln.strip() and not mask[i] and not RULE_LINE.match(ln)]
    plain = [s for _, s in nonblank]
    if plain and plain.count(plain[0]) >= 2:
        out.append(finding(STAGE, "DUP_FIRST_LINE", "Major", f"첫 줄이 {plain.count(plain[0])}번 나옴 / first line repeated",
                           nonblank[0][0] + 1, plain[0]))
    seen_pair = {}
    for k in range(len(plain) - 1):
        pair = (plain[k], plain[k + 1])
        if pair in seen_pair:
            out.append(finding(STAGE, "DUP_PAIR", "Major", "연속 두 줄이 통째로 반복 / two lines pasted twice",
                               nonblank[k][0] + 1, plain[k]))
            break
        seen_pair[pair] = k
    seen = {}
    for i, s in nonblank:
        if len(s) >= 15 and not s.startswith(("|", "---", "```")):
            if s in seen:
                out.append(finding(STAGE, "DUP_LINE", "Minor", f"같은 줄이 {seen[s] + 1}줄에도 있음 / duplicated line", i + 1, s))
            else:
                seen[s] = i

    # Markdown form
    fences = sum(1 for ln in lines if ln.lstrip().startswith("```"))
    if fences % 2:
        last = max(i for i, ln in enumerate(lines) if ln.lstrip().startswith("```"))
        out.append(finding(STAGE, "CODE_FENCE_OPEN", "Major", "닫히지 않은 코드 블록 ``` / unclosed code fence", last + 1, "```"))
    prev_level = 0
    bullets = set()
    blank_run = 0
    para_start, para_len = None, 0
    hashtags = 0
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            blank_run += 1
            if blank_run == 3:
                out.append(finding(STAGE, "BLANK_LINES", "Minor", "빈 줄 3개 이상 / three or more blank lines", i + 1))
            if para_start is not None and para_len > para_max:
                out.append(finding(STAGE, "LONG_PARAGRAPH", "Minor", f"문단 {para_len}자(> {para_max}) - 줄 나누기 / long paragraph", para_start + 1, lines[para_start].strip()))
            para_start, para_len = None, 0
            continue
        blank_run = 0
        if mask[i] or ALLOW_LINE in ln:
            continue
        m = re.match(r"(#{1,6})\s", s)
        if m:
            level = len(m.group(1))
            if prev_level and level > prev_level + 1:
                out.append(finding(STAGE, "HEADING_SKIP", "Minor", f"제목 단계 건너뜀 h{prev_level}->h{level} / heading level skipped", i + 1, s))
            prev_level = level
            continue
        if re.match(r"\s*([-*+])\s", ln):
            bullets.add(re.match(r"\s*([-*+])\s", ln).group(1))
        if LIST_ITEM.match(ln):
            if para_start is not None and para_len > para_max:
                out.append(finding(STAGE, "LONG_PARAGRAPH", "Minor", f"문단 {para_len}자(> {para_max}) - 줄 나누기 / long paragraph", para_start + 1, lines[para_start].strip()))
            para_start, para_len = None, 0
        elif not s.startswith(("|", "![")):
            if para_start is None:
                para_start = i
            para_len += len(s)
        for m in re.finditer(r"\[[^\]]*\]\(\s*\)|\[\s*\]\([^)]*\)", ln):
            out.append(finding(STAGE, "EMPTY_LINK", "Major", "빈 링크 [글](주소) / empty link", i + 1, m.group(0)))
        hashtags += len(re.findall(r"(?:^|\s)#[^\s#]+", s))
        body = strip_quotes(re.sub(r"\]\((?:[^()\s]|\([^()\s]*\))*\)", "]", ln))
        for a, b in (("(", ")"), ("[", "]"), ("「", "」")):
            if body.count(a) != body.count(b):
                out.append(finding(STAGE, "BRACKET", "Minor", f"괄호 짝이 안 맞음 {a}{b} / unbalanced brackets", i + 1, s))
                break
        if re.search(r"\S {2,}\S", ln.rstrip()):
            out.append(finding(STAGE, "DOUBLE_SPACE", "Minor", "낱말 사이 빈칸 2개 이상 / double space", i + 1, s))
    if para_start is not None and para_len > para_max:
        out.append(finding(STAGE, "LONG_PARAGRAPH", "Minor", f"문단 {para_len}자(> {para_max}) - 줄 나누기 / long paragraph", para_start + 1, lines[para_start].strip()))
    if len(bullets) > 1:
        out.append(finding(STAGE, "BULLET_MIX", "Minor", f"목록 기호가 섞임 {' '.join(sorted(bullets))} / mixed bullet markers", 1))
    if hashtags > HASHTAG_MAX:
        out.append(finding(STAGE, "HASHTAG_MANY", "Minor", f"해시태그 {hashtags}개(> {HASHTAG_MAX}) / too many hashtags", 1))

    # draft vs. what was actually pasted / published
    if published is not None:
        want, got = norm(text), norm(published)
        if want != got:
            k = next((n for n, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
            out.append(finding(STAGE, "PUBLISHED_MISMATCH", "Major",
                               f"원고와 게시본이 다름(원고 {len(want)}자 / 게시본 {len(got)}자) / draft and published text differ",
                               want[:k].count("\n") + 1, f"draft …{want[max(0, k - 8):k + 12]!r} / published …{got[max(0, k - 8):k + 12]!r}"))
    return out


def add_args(ap):
    ap.add_argument("--para-max", type=int, default=PARA_MAX)
    ap.add_argument("--published", help="text copied from the editor or the live page")


def run(text, a):
    return check(text, a.para_max, read_text(a.published) if a.published else None)


if __name__ == "__main__":
    sys.exit(cli("4-format", run, add_args))

"""Stage 2 - AI-sounding prose: detect only. Rewriting is done by Claude (see SKILL.md, stage 2).

Usage: python -X utf8 -I -B scripts/ai_tone.py draft.md [--rules rules/ai_tone.json] [--against original.md]
  --against: after a rewrite, also report the change rate (over 30% Minor, over 50% Major) and any
             pattern that appears more often than in the original (re-injected while rewriting).
Exit: Critical 2 / Major 1 / Minor only or none 0 / read or rule error 3.
"""
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # -I does not add the script folder

import difflib
import re
import statistics
import sys

from _common import ALLOW_LINE, RULES_DIR, RuleError, cli, code_mask, finding, load_json, read_text, strip_quotes

STAGE = "2-ai-tone"
DEFAULT_RULES = RULES_DIR / "ai_tone.json"
HASHTAGS_ONLY = re.compile(r"(?:#[^\s#]+\s*)+")


def load_rules(path=DEFAULT_RULES):
    data = load_json(path)
    rules = []
    for r in data.get("rules", []):
        try:
            rx = re.compile(r["pattern"], (re.I if "i" in r.get("flags", "") else 0) | re.M)
        except (KeyError, re.error) as e:
            raise RuleError(f"{r.get('id')}: {e}") from e
        if r.get("sev") not in ("Critical", "Major", "Minor"):
            raise RuleError(f"{r.get('id')}: sev must be Critical/Major/Minor")
        rules.append({**r, "_rx": rx, "min": int(r.get("min", 1))})
    return rules


def scan_lines(text):
    lines = text.splitlines()
    mask = code_mask(lines)
    return [(i, strip_quotes(ln)) for i, ln in enumerate(lines)
            if not mask[i] and ALLOW_LINE not in ln and not HASHTAGS_ONLY.fullmatch(ln.strip())]


def hits_by_rule(text, rules):
    lines = scan_lines(text)
    out = {}
    for r in rules:
        out[r["id"]] = [(i, m.group(0)) for i, ln in lines for m in r["_rx"].finditer(ln)]
    return out


def sentences(text):
    out = []
    for _, ln in scan_lines(text):
        s = ln.strip()
        if not s or s.startswith(("#", "|", "-", "*", ">", "![", "http")) or re.match(r"\d+[.)]\s", s):
            continue
        out += [p for p in re.split(r"(?<=[.!?。])\s+", s) if len(p.strip()) >= 5]
    return out


def check(text, rules, original=None):
    out = []
    hits = hits_by_rule(text, rules)
    for r in rules:
        hs = hits[r["id"]]
        if len(hs) >= r["min"]:
            for i, s in hs:
                what = r["what"] + (f" ({len(hs)}회, 기준 {r['min']})" if r["min"] > 1 else "")
                out.append(finding(STAGE, r["id"], r["sev"], what, i + 1, s))
    sents = sentences(text)
    if len(sents) >= 6:
        lens = [len(s) for s in sents]
        mean = statistics.mean(lens)
        if mean and statistics.pstdev(lens) / mean < 0.2:
            out.append(finding(STAGE, "RHYTHM_FLAT", "Minor",
                               f"문장 길이가 고름(평균 {mean:.0f}자, 편차 작음) / uniform sentence length", 1))
    if original is not None:
        rate = 1 - difflib.SequenceMatcher(None, original, text, autojunk=False).ratio()
        if rate > 0.5:
            out.append(finding(STAGE, "CHANGE_RATE", "Major", f"원문 대비 {rate:.0%} 바뀜(> 50%) - 걸린 곳만 다시", 1, f"{rate:.0%}"))
        elif rate > 0.3:
            out.append(finding(STAGE, "CHANGE_RATE", "Minor", f"원문 대비 {rate:.0%} 바뀜(> 30%) - 다시 읽기", 1, f"{rate:.0%}"))
        before = hits_by_rule(original, rules)
        for r in rules:
            if len(hits[r["id"]]) > len(before[r["id"]]):
                i, s = hits[r["id"]][-1]
                out.append(finding(STAGE, "REINJECTED", "Major",
                                   f"고치다 새로 넣은 패턴 {r['id']} ({len(before[r['id']])}->{len(hits[r['id']])})", i + 1, s))
        digits_a, digits_b = re.findall(r"\d[\d,.]*", original), re.findall(r"\d[\d,.]*", text)
        if sorted(digits_a) != sorted(digits_b):
            out.append(finding(STAGE, "NUMBERS_CHANGED", "Major", "고치는 중 숫자가 바뀜·빠짐 / numbers changed", 1,
                               " ".join(sorted(set(digits_a) ^ set(digits_b)))))
    return out


def add_args(ap):
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    ap.add_argument("--against", help="original text, to check a rewrite")


def run(text, a):
    original = read_text(a.against) if a.against else None
    return check(text, load_rules(a.rules), original)


if __name__ == "__main__":
    sys.exit(cli("2-ai-tone", run, add_args))

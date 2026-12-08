"""Stage 5 - run stages 1-4 at once, print a pre-publish checklist and (with --before) a before/after table.

Usage: python -X utf8 -I -B scripts/run_all.py post.md [--before draft_v1.md] [--stages 1,3] [--kind post] [--x] [--json]
Exit: Critical 2 / Major 1 / Minor only or none 0 / read or rule error 3 (worst over the files checked;
      the --before file is only counted for the table, never for the exit code).
"""
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # -I does not add the script folder

import argparse
import json
import sys

import ai_tone
import draft_check
import format_check
import privacy_check
from _common import ERROR_EXIT, RuleError, count_by_sev, exit_code, read_text, sort_findings

STAGES = {
    "1": ("1 초안 꼴 / draft", "1-draft"),
    "2": ("2 AI 말투 / AI tone", "2-ai-tone"),
    "3": ("3 개인정보·비밀 / privacy", "3-privacy"),
    "4": ("4 형식·반복 / format", "4-format"),
}
MANUAL = [
    "링크를 실제로 눌러 열리는지 / every link opens",
    "숫자·날짜·이름은 출처와 한 번 더 대조 / numbers, dates and names match the source",
    "그림·캡처 속 이름·잔액·주소창은 스크립트가 못 봄 - 눈으로 / images and screenshots checked by eye",
    "협찬·광고 글이면 표기가 맨 앞에 / sponsored posts disclose it up front",
    "예약 글이면 게시 시각·계정 확인 / scheduled posts: time and account",
    "휴대폰 미리보기로 줄바꿈 확인 / line breaks checked in a mobile preview",
]


def run_stages(text, stages, a, rules):
    out = []
    if "1" in stages:
        out += draft_check.check(text, kind=a.kind, max_chars=a.max_chars, min_chars=a.min_chars, x_mode=a.x)
    if "2" in stages:
        out += ai_tone.check(text, rules["2"])
    if "3" in stages:
        out += privacy_check.check(text, rules["3"])
    if "4" in stages:
        out += format_check.check(text, para_max=a.para_max)
    return sort_findings(out)


def by_stage(findings, stages):
    return {k: count_by_sev([f for f in findings if f["stage"] == STAGES[k][1]]) for k in stages}


def checklist(counts, stages):
    rows = []
    for k in stages:
        c = counts[k]
        ok = c["Critical"] == 0 and c["Major"] == 0
        mark = "[x]" if ok else "[!]"
        note = "" if ok else f" - Critical {c['Critical']} / Major {c['Major']}"
        rows.append(f"{mark} (auto) {STAGES[k][0]}: Critical·Major 0{note}")
    rows += [f"[ ] (manual) {m}" for m in MANUAL]
    return rows


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="pre-publish: run every stage")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--before", help="earlier version of the (single) file, for the before/after table")
    ap.add_argument("--stages", default="1,2,3,4")
    ap.add_argument("--kind", choices=["article", "post"], default="article")
    ap.add_argument("--x", action="store_true")
    ap.add_argument("--max-chars", type=int)
    ap.add_argument("--min-chars", type=int)
    ap.add_argument("--para-max", type=int, default=format_check.PARA_MAX)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    stages = [s.strip() for s in a.stages.split(",") if s.strip()]
    if not stages or any(s not in STAGES for s in stages):
        print("error: --stages takes numbers from 1,2,3,4")
        return ERROR_EXIT
    try:
        rules = {"2": ai_tone.load_rules(), "3": privacy_check.load_rules()}
        texts = {f: read_text(f) for f in a.files}
        before_text = read_text(a.before) if a.before else None
    except (OSError, UnicodeDecodeError, RuleError) as e:
        print(f"error: {e}")
        return ERROR_EXIT

    report, worst = {}, 0
    for f, text in texts.items():
        fs = run_stages(text, stages, a, rules)
        report[f] = fs
        worst = max(worst, exit_code(fs))
    before = run_stages(before_text, stages, a, rules) if before_text is not None else None

    if a.json:
        out = {"files": report, "exit": worst}
        if before is not None:
            out["before"] = {"file": a.before, "findings": before}
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return worst

    for f, fs in report.items():
        print(f"== {f}")
        for x in fs:
            print(f"[{x['sev']}] {x['stage']} {f}:{x['line']} {x['id']} {x['what']} - <{x['match']}>")
        counts = by_stage(fs, stages)
        print()
        print("| 단계 stage | Critical | Major | Minor | 합 total |")
        print("|---|---|---|---|---|")
        for k in stages:
            c = counts[k]
            print(f"| {STAGES[k][0]} | {c['Critical']} | {c['Major']} | {c['Minor']} | {sum(c.values())} |")
        print(f"| 합 total | {sum(counts[k]['Critical'] for k in stages)} | {sum(counts[k]['Major'] for k in stages)} | "
              f"{sum(counts[k]['Minor'] for k in stages)} | {len(fs)} |")
        print()
        print("체크리스트 / checklist")
        for row in checklist(counts, stages):
            print(row)
        print()
    if before is not None:
        last = list(report)[-1]
        b, n = by_stage(before, stages), by_stage(report[last], stages)
        print(f"전->후 before->after ({a.before} -> {last})")
        print("| 단계 stage | 전 before (C/M/m) | 후 after (C/M/m) | 걸린 수 전->후 |")
        print("|---|---|---|---|")
        for k in stages:
            print(f"| {STAGES[k][0]} | {b[k]['Critical']}/{b[k]['Major']}/{b[k]['Minor']} | "
                  f"{n[k]['Critical']}/{n[k]['Major']}/{n[k]['Minor']} | {sum(b[k].values())} -> {sum(n[k].values())} |")
        print(f"| 합 total | | | {len(before)} -> {len(report[last])} |")
        print()
    print(f"pre-publish: {len(texts)} file(s), exit {worst} (exit code: 2 = Critical, 1 = Major, 0 = Minor only or none)")
    return worst


if __name__ == "__main__":
    sys.exit(main())

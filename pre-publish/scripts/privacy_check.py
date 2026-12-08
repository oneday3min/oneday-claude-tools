"""Stage 3 - personal data, secrets and money clues.

Usage: python -X utf8 -I -B scripts/privacy_check.py post.md [more.md ...] [--rules rules/privacy.json] [--json]
       python -X utf8 -I -B scripts/privacy_check.py --repo DIR     (scan every text file in a folder before publishing it;
                                                                     honors DIR/.prepublishignore and per-line 'pre-publish: allow')
Exit: Critical 2 / Major 1 / Minor only or none 0 / read or rule error 3.
Your own client names, internal words and public e-mails go in rules/privacy.local.json (git-ignored).
"""
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # -I does not add the script folder

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

from _common import (ALLOW_LINE, ERROR_EXIT, RULES_DIR, RuleError, SEV_RANK, cli, exit_code, finding,
                     load_json, merge_local, read_text, sort_findings)

STAGE = "3-privacy"
DEFAULT_RULES = RULES_DIR / "privacy.json"
HEAD_LINE = re.compile(r"^(?:-\s|[^:：\d]{1,15}[:：]\s)")   # 'status: draft' style memo lines at the top
TEXT_SUFFIX = {".md", ".txt", ".py", ".json", ".toml", ".yml", ".yaml", ".cfg", ".ini", ".html", ".csv", ""}
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}


def _c(pats, fl):
    try:
        return [re.compile(p, fl) for p in (pats or [])]
    except re.error as e:
        raise RuleError(f"bad pattern: {e}") from e


def load_rules(path=DEFAULT_RULES):
    data = merge_local(load_json(path), path)
    lists = data.get("lists") or {}
    rules = []
    for r in data.get("rules", []):
        if r.get("sev") not in SEV_RANK:
            raise RuleError(f"{r.get('id')}: sev must be Critical/Major/Minor")
        fl = re.I if "i" in (r.get("flags") or "") else 0
        rr = dict(r)
        rr["_any"] = _c(r.get("any"), fl)
        rr["_body_any"] = _c(r.get("body_any"), fl)
        rr["_unless"] = _c(r.get("unless"), fl)
        line_has = r.get("line_has")
        if r.get("line_has_list"):
            words = [re.escape(w) for w in lists.get(r["line_has_list"], []) if w]
            if words:
                line_has = "(?:" + line_has + ")|" + "|".join(words) if line_has else "|".join(words)
        rr["_line_has"] = _c([line_has], fl)[0] if line_has else None
        rr["_off"] = _c([r["off_marker"]], 0)[0] if r.get("off_marker") else None
        rr["_near"] = _c([r["near_skip"]], 0)[0] if r.get("near_skip") else None
        rr["_head"] = _c([r["doc_head_has"]], 0)[0] if r.get("doc_head_has") else None
        if r.get("list"):
            rr["_any"] += [re.compile(re.escape(w), re.I) for w in lists.get(r["list"], []) if w]
        rr["_doc_has"] = [re.compile(p, re.I) for p in lists.get(r["doc_has_list"], [])] if r.get("doc_has_list") else None
        rr["_allow"] = {w.lower() for w in lists.get(r.get("allow_list"), [])} if r.get("allow_list") else set()
        rules.append(rr)
    return rules


def split_head(text):
    """Memo lines at the very top ('key: value' or '- ', up to the first blank line) vs. the body."""
    lines = text.splitlines()
    head = []
    for i, ln in enumerate(lines):
        if not ln.strip():
            return (head, lines[i + 1:], i + 1) if head else ([], lines, 0)
        if HEAD_LINE.match(ln):
            head.append(ln)
        else:
            return [], lines, 0
    return [], lines, 0


def check(text, rules):
    head, body, off = split_head(text)
    lines = text.splitlines()
    out = []

    seen = set()

    def add(r, i, m):
        if (r["id"], i) in seen:   # two rule entries with the same id on one line count once
            return
        seen.add((r["id"], i))
        out.append(finding(STAGE, r["id"], r["sev"], r["what"], i + 1, m))

    for r in rules:
        if r["_off"] and r["_off"].search(text):
            continue
        if r["_doc_has"] is not None and not any(p.search(text) for p in r["_doc_has"]):
            continue
        if r["_head"] is not None and not any(r["_head"].search(h) for h in head):
            continue
        for j, ln in enumerate(body):
            if ALLOW_LINE in ln:
                continue
            for p in r["_body_any"]:
                m = p.search(ln)
                if m:
                    add(r, off + j, m.group(0))
                    break
        for i, ln in enumerate(lines):
            if ALLOW_LINE in ln:
                continue
            if r["_line_has"] is not None and not r["_line_has"].search(ln):
                continue
            if r["_near"] is not None and any(r["_near"].search(x) for x in lines[max(0, i - 3):i + 1]):
                continue
            for p in r["_any"]:
                hit = None
                for m in p.finditer(ln):
                    s = m.group(0)
                    if r["_allow"] and s.lower() in r["_allow"]:
                        continue
                    if any(u.search(s) for u in r["_unless"]):
                        continue
                    hit = s
                    break
                if hit:
                    add(r, i, hit)
                    break
    return out


def read_ignore(root):
    f = root / ".prepublishignore"
    if not f.is_file():
        return []
    return [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


def scan_repo(root, rules):
    """{relative path: findings} for every text file under root, minus .prepublishignore entries."""
    root = Path(root)
    ignore = read_ignore(root)
    report = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if SKIP_DIRS & set(p.relative_to(root).parts):
            continue
        if any(fnmatch.fnmatch(rel, g) or rel.startswith(g.rstrip("/") + "/") for g in ignore):
            continue
        if p.suffix.lower() not in TEXT_SUFFIX and p.name not in {"LICENSE", ".gitignore", ".prepublishignore"}:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        fs = check(text, rules)
        if fs:
            report[rel] = sort_findings(fs)
    return report


def add_args(ap):
    ap.add_argument("--rules", default=str(DEFAULT_RULES))


def run(text, a):
    return check(text, load_rules(a.rules))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--repo":
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        ap = argparse.ArgumentParser()
        ap.add_argument("--repo", required=True)
        ap.add_argument("--rules", default=str(DEFAULT_RULES))
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(argv)
        try:
            report = scan_repo(a.repo, load_rules(a.rules))
        except RuleError as e:
            print(f"error: {e}")
            return ERROR_EXIT
        if a.json:
            print(json.dumps(report, ensure_ascii=False, indent=1))
        for rel, fs in report.items():
            for f in fs if not a.json else []:
                print(f"[{f['sev']}] {rel}:{f['line']} {f['id']} {f['what']} - <{f['match']}>")
        worst = max((exit_code(fs) for fs in report.values()), default=0)
        n = sum(len(fs) for fs in report.values())
        print(f"3-privacy --repo: {n} finding(s) in {len(report)} file(s), exit {worst}")
        return worst
    return cli("3-privacy", run, add_args, argv)


if __name__ == "__main__":
    sys.exit(main())

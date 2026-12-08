"""Shared helpers for the pre-publish stage scripts (standard library only).

A finding is a dict: {"stage", "id", "sev", "what", "line", "match"}.
Severity: Critical > Major > Minor. Exit code: Critical 2, Major 1, Minor only or nothing 0,
read or rule-file error 3.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"
SEV_RANK = {"Critical": 2, "Major": 1, "Minor": 0}
ERROR_EXIT = 3
ALLOW_LINE = "pre-publish: allow"   # a line holding this marker is never flagged


class RuleError(ValueError):
    pass


def finding(stage, rid, sev, what, line, match=""):
    if sev not in SEV_RANK:
        raise RuleError(f"{rid}: sev must be Critical/Major/Minor")
    return {"stage": stage, "id": rid, "sev": sev, "what": what, "line": line, "match": str(match)[:60]}


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RuleError(f"rule file {Path(path).name}: {e}") from e


def merge_local(data, path):
    """Merge `<name>.local.json` lists next to the rule file (git-ignored, for your own words)."""
    local = Path(path).with_name(Path(path).stem + ".local.json")
    if local.is_file():
        extra = load_json(local)
        lists = data.setdefault("lists", {})
        for k, v in (extra.get("lists") or {}).items():
            lists[k] = list(lists.get(k, [])) + list(v)
    return data


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def code_mask(lines):
    """True for lines inside ``` fences (and the fence lines themselves)."""
    out, inside = [], False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            out.append(True)
            inside = not inside
        else:
            out.append(inside)
    return out


QUOTE_RE = re.compile(r"`[^`\n]*`|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"|“[^”\n]*”")


def strip_quotes(line):
    """Blank out inline code and quoted spans so quoted examples are not flagged."""
    return QUOTE_RE.sub(lambda m: " " * len(m.group(0)), line)


def exit_code(findings):
    return max((SEV_RANK[f["sev"]] for f in findings), default=0)


def sort_findings(findings):
    return sorted(findings, key=lambda f: (-SEV_RANK[f["sev"]], f["line"], f["id"]))


def count_by_sev(findings):
    c = {"Critical": 0, "Major": 0, "Minor": 0}
    for f in findings:
        c[f["sev"]] += 1
    return c


def print_findings(name, findings, stage_label):
    if not findings:
        print(f"OK {name} - {stage_label}: 0")
    for f in findings:
        print(f"[{f['sev']}] {name}:{f['line']} {f['id']} {f['what']} - <{f['match']}>")


def cli(stage_label, check_fn, add_args=None, argv=None):
    """Common CLI: files..., --json. check_fn(text, args) -> findings."""
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=stage_label)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    if add_args:
        add_args(ap)
    a = ap.parse_args(argv)
    report, worst = {}, 0
    for f in a.files:
        try:
            text = read_text(f)
            fs = sort_findings(check_fn(text, a))
        except (OSError, UnicodeDecodeError, RuleError) as e:
            print(f"error: {f}: {e}")
            return ERROR_EXIT
        report[f] = fs
        worst = max(worst, exit_code(fs))
        if not a.json:
            print_findings(f, fs, stage_label)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(f"{stage_label}: {len(a.files)} file(s), exit {worst} (exit code: 2 = Critical, 1 = Major, 0 = Minor only or none)")
    return worst

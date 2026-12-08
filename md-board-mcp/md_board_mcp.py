"""md-board-mcp: a tiny MCP server that lets an AI agent read and edit a single Markdown-table to-do board.

Board file: env MD_BOARD_FILE (default ./board.md). The first Markdown table in the file is the board.
Writes are two-step: preview_change returns a diff and a one-time token, apply_change(token) writes.
"""
from __future__ import annotations

import datetime as _dt
import difflib
import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path

_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def board_path() -> Path:
    return Path(os.environ.get("MD_BOARD_FILE", "board.md"))


def _read(path: Path) -> str:
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _cell_out(v: str) -> str:
    return str(v).replace("\n", " ").replace("|", "\\|").strip()


def parse(text: str) -> dict:
    """Find the first table. Returns {header, rows, start, end, lines, nl} (start/end = line indexes of the table)."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    for i in range(len(lines) - 1):
        if "|" in lines[i] and _SEP.match(lines[i + 1]):
            header = [h.lower() for h in _cells(lines[i])]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].strip() and "|" in lines[j]:
                c = _cells(lines[j])
                c += [""] * (len(header) - len(c))
                rows.append(dict(zip(header, c[: len(header)])))
                j += 1
            return {"header": header, "rows": rows, "start": i, "end": j, "lines": lines, "nl": nl}
    raise ValueError("no Markdown table found in board file")


def render(b: dict, rows: list[dict]) -> str:
    h = b["header"]
    body = ["| " + " | ".join(_cell_out(r.get(k, "")) for k in h) + " |" for r in rows]
    table = b["lines"][b["start"]: b["start"] + 2] + body
    return b["nl"].join(b["lines"][: b["start"]] + table + b["lines"][b["end"]:])


def _done(r: dict) -> bool:
    return r.get("status", "").strip().lower() in {"done", "closed", "x", "✅"}


def list_tasks(status: str = "", owner: str = "", path: Path | None = None) -> list[dict]:
    rows = parse(_read(path or board_path()))["rows"]
    return [r for r in rows
            if (not status or r.get("status", "").lower() == status.lower())
            and (not owner or r.get("owner", "").lower() == owner.lower())]


def due_soon(days: int = 7, today: _dt.date | None = None, path: Path | None = None) -> list[dict]:
    today = today or _dt.date.today()
    last = today + _dt.timedelta(days=max(0, int(days)))
    out = []
    for r in parse(_read(path or board_path()))["rows"]:
        try:
            d = _dt.date.fromisoformat(r.get("due", "").strip()[:10])
        except ValueError:
            continue
        if today <= d <= last and not _done(r):
            out.append(r)
    return out


_pending: dict[str, dict] = {}


def preview_change(action: str, row: dict, id: str = "", path: Path | None = None) -> dict:
    p = path or board_path()
    text = _read(p)
    b = parse(text)
    rows = [dict(r) for r in b["rows"]]
    key = b["header"][0]
    unknown = [k for k in row if k.lower() not in b["header"]]
    if unknown:
        raise ValueError(f"unknown columns: {unknown}; board columns are {b['header']}")
    row = {k.lower(): v for k, v in row.items()}
    if action == "add":
        if row.get(key) and any(r.get(key) == row[key] for r in rows):
            raise ValueError(f"{key} {row[key]!r} already exists")
        rows.append(row)
    elif action == "update":
        hit = [r for r in rows if r.get(key) == id]
        if len(hit) != 1:
            raise ValueError(f"need exactly one row with {key} = {id!r}, found {len(hit)}")
        hit[0].update(row)
    else:
        raise ValueError("action must be 'add' or 'update'")
    new = render(b, rows)
    diff = "".join(difflib.unified_diff(text.splitlines(True), new.splitlines(True), "board (before)", "board (after)"))
    token = secrets.token_hex(8)
    _pending.clear()  # only the latest preview can be applied
    _pending[token] = {"path": str(p), "old": hashlib.sha256(text.encode()).hexdigest(), "new": new}
    return {"diff": diff, "token": token}


def apply_change(token: str) -> str:
    c = _pending.pop(token, None)
    if not c:
        raise ValueError("unknown or already used token; call preview_change first")
    p = Path(c["path"])
    if hashlib.sha256(_read(p).encode()).hexdigest() != c["old"]:
        raise ValueError("file changed, preview again")
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".board-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(c["new"])
    os.replace(tmp, p)
    return "written"


def build_server():
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("md-board", host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8080")))
    @mcp.tool(name="list_tasks")
    def _list(status: str = "", owner: str = "") -> list[dict]:
        """List board rows. Optional filters: status, owner (case-insensitive)."""
        return list_tasks(status, owner)

    @mcp.tool(name="due_soon")
    def _due(days: int = 7) -> list[dict]:
        """Rows due between today and today+days that are not done (due = YYYY-MM-DD)."""
        return due_soon(days)

    @mcp.tool(name="preview_change")
    def _preview(action: str, row: dict, id: str = "") -> dict:
        """Show the diff for action 'add' or 'update' (update needs id = first-column value). Does not write. Returns a one-time token."""
        return preview_change(action, row, id)

    @mcp.tool(name="apply_change")
    def _apply(token: str) -> str:
        """Write the change from the latest preview_change. Fails if the file changed since the preview."""
        return apply_change(token)

    return mcp


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--once" in argv:
        print(json.dumps(list_tasks(), ensure_ascii=False, indent=1))
        return 0
    srv = build_server()
    srv.run(transport="stdio" if "--stdio" in argv else "streamable-http")
    return 0


if __name__ == "__main__":
    sys.exit(main())

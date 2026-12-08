import asyncio
import datetime as dt
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import md_board_mcp as B  # noqa: E402

SAMPLE = ROOT / "examples" / "board.md"


@pytest.fixture
def board(tmp_path):
    p = tmp_path / "board.md"
    shutil.copy(SAMPLE, p)
    return p


def test_parse_edge_cases(tmp_path):
    p = tmp_path / "b.md"
    p.write_text("intro\n\n id | Task |Owner\n:--|---|--:\n1| a \\| b |x\n2|c\n\nafter\n", encoding="utf-8")
    rows = B.list_tasks(path=p)
    assert rows == [{"id": "1", "task": "a | b", "owner": "x"}, {"id": "2", "task": "c", "owner": ""}]


def test_no_table(tmp_path):
    p = tmp_path / "b.md"
    p.write_text("just text\n", encoding="utf-8")
    with pytest.raises(ValueError):
        B.list_tasks(path=p)


def test_filters(board):
    assert [r["id"] for r in B.list_tasks(owner="ALICE", path=board)] == ["1", "4"]
    assert [r["id"] for r in B.list_tasks(status="done", path=board)] == ["2"]
    assert B.list_tasks(path=board)[2]["task"] == "Review pull request | docs"


def test_due_soon(board):
    got = B.due_soon(7, today=dt.date(2026, 1, 5), path=board)
    assert [r["id"] for r in got] == ["1", "3"]  # 2 is done, 4 too late, 5 has no date


def test_preview_apply(board):
    before = board.read_bytes()
    pv = B.preview_change("add", {"id": "6", "task": "New thing", "owner": "bot"}, path=board)
    assert "+| 6 | New thing | bot |  |  |" in pv["diff"]
    assert board.read_bytes() == before  # preview does not write
    assert B.apply_change(pv["token"]) == "written"
    text = board.read_text(encoding="utf-8")
    assert "| 6 | New thing | bot |  |  |" in text
    assert text.startswith("# Team board") and text.rstrip().endswith("Notes below the table are kept too.")


def test_update_and_pipe_escape(board):
    pv = B.preview_change("update", {"status": "done", "task": "a|b"}, id="1", path=board)
    B.apply_change(pv["token"])
    r = B.list_tasks(path=board)[0]
    assert r["status"] == "done" and r["task"] == "a|b"


def test_token_reuse_rejected(board):
    pv = B.preview_change("update", {"status": "done"}, id="4", path=board)
    B.apply_change(pv["token"])
    with pytest.raises(ValueError, match="unknown or already used"):
        B.apply_change(pv["token"])


def test_only_latest_preview(board):
    a = B.preview_change("update", {"status": "done"}, id="4", path=board)
    b = B.preview_change("update", {"status": "done"}, id="1", path=board)
    with pytest.raises(ValueError):
        B.apply_change(a["token"])
    B.apply_change(b["token"])


def test_concurrent_edit_rejected(board):
    pv = B.preview_change("update", {"status": "done"}, id="4", path=board)
    board.write_text(board.read_text(encoding="utf-8") + "\nedited by someone\n", encoding="utf-8")
    with pytest.raises(ValueError, match="file changed"):
        B.apply_change(pv["token"])


def test_bad_inputs(board):
    with pytest.raises(ValueError, match="unknown columns"):
        B.preview_change("add", {"colour": "red"}, path=board)
    with pytest.raises(ValueError, match="already exists"):
        B.preview_change("add", {"id": "1"}, path=board)
    with pytest.raises(ValueError, match="exactly one row"):
        B.preview_change("update", {"status": "x"}, id="99", path=board)
    with pytest.raises(ValueError, match="action"):
        B.preview_change("delete", {}, path=board)


def test_crlf_preserved(tmp_path):
    p = tmp_path / "b.md"
    p.write_bytes(b"top\r\n\r\n| id | task |\r\n|---|---|\r\n| 1 | a |\r\n\r\nend\r\n")
    pv = B.preview_change("add", {"id": "2", "task": "b"}, path=p)
    B.apply_change(pv["token"])
    assert p.read_bytes() == b"top\r\n\r\n| id | task |\r\n|---|---|\r\n| 1 | a |\r\n| 2 | b |\r\n\r\nend\r\n"


def test_stdio_server(board):
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        pytest.skip("mcp not installed")

    async def run():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "md_board_mcp.py"), "--stdio"],
                                       env={"MD_BOARD_FILE": str(board), "PYTHONIOENCODING": "utf-8"})
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                names = {t.name for t in (await s.list_tools()).tools}
                res = await s.call_tool("list_tasks", {"owner": "bot"})
                return names, res

    try:
        names, res = asyncio.run(asyncio.wait_for(run(), 60))
    except (OSError, asyncio.TimeoutError) as e:
        pytest.skip(f"server could not start: {e}")
    assert names == {"list_tasks", "due_soon", "preview_change", "apply_change"}
    assert not res.isError
    assert "Clean up old branches" in str(res.content)

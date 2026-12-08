# md-board-mcp

A tiny MCP server that lets an AI agent read and edit a single Markdown-table to-do board.

Your board stays a plain `.md` file you can open in any editor or keep in git. The agent can list rows,
see what is due soon, and add or update rows — but every write is shown as a diff first and only
happens when the agent sends back the one-time token from that preview.

## Install

```bash
git clone https://github.com/oneday3min/oneday-claude-tools.git
cd oneday-claude-tools/md-board-mcp
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Python 3.10 or newer. The only dependency is the official `mcp` package (`mcp>=1.20,<2`).

## The board file

The first Markdown table in the file is the board. The first column is the row key.
Columns named `owner`, `due` (`YYYY-MM-DD`) and `status` are used by the filters; any other columns are kept as they are.
Text above and below the table, and the file's line endings (LF or CRLF), are left untouched.

```markdown
| id | task                    | owner | due        | status |
|----|-------------------------|-------|------------|--------|
| 1  | Write the release notes | alice | 2026-01-10 | open   |
| 2  | Fix the login page typo | bob   | 2026-01-05 | done   |
```

See [examples/board.md](examples/board.md).

## Run

```bash
# check that the file parses (prints all rows as JSON)
MD_BOARD_FILE=examples/board.md python md_board_mcp.py --once

# stdio (for desktop / CLI clients)
MD_BOARD_FILE=/path/to/board.md python md_board_mcp.py --stdio

# streamable HTTP on 127.0.0.1:8080 (change with HOST / PORT)
MD_BOARD_FILE=/path/to/board.md python md_board_mcp.py
```

### Claude Code

```bash
claude mcp add md-board --env MD_BOARD_FILE=/path/to/board.md -- python /path/to/md_board_mcp.py --stdio
```

### Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "md-board": {
      "command": "python",
      "args": ["/path/to/md_board_mcp.py", "--stdio"],
      "env": { "MD_BOARD_FILE": "/path/to/board.md" }
    }
  }
}
```

## Tools

| Tool | Input | Output |
|---|---|---|
| `list_tasks` | `{"owner": "alice"}` (both `status` and `owner` optional, case-insensitive) | `[{"id": "1", "task": "Write the release notes", "owner": "alice", "due": "2026-01-10", "status": "open"}, …]` |
| `due_soon` | `{"days": 7}` | rows due from today to today + 7 days whose status is not `done` / `closed` / `x` / `✅` |
| `preview_change` | `{"action": "add", "row": {"id": "6", "task": "Book the room", "owner": "bot"}}` or `{"action": "update", "id": "1", "row": {"status": "done"}}` | `{"diff": "--- board (before)\n+++ board (after)\n…", "token": "3f9c…"}` — nothing is written |
| `apply_change` | `{"token": "3f9c…"}` | `"written"` |

### Why two steps

- `preview_change` never touches the file. The agent (or you) can read the diff before anything changes.
- `apply_change` writes only the latest preview, only once, and only if the file is byte-for-byte the same as when
  the preview was made. If you edited the file in between, it fails with `file changed, preview again`.
- The write goes to a temp file in the same folder and is then swapped in, so a crash never leaves half a table.

## Limitations

- One board file per server, and only the first table in it.
- No delete tool on purpose — mark rows `done` instead, or delete them by hand.
- Pending previews live in memory; restarting the server drops them.
- Cell text is kept on one line; `|` inside a cell is stored as `\|`.

## Before you publish a fork

`scripts/check_private.py` scans the repo for local user paths, drive paths, e-mail addresses, phone numbers,
ID-number-like strings and API-key-like strings, plus any word you list in a git-ignored `.private_words` file.

```bash
python scripts/check_private.py      # exit 0 = clean, 1 = prints file:line for each hit
python -m pytest tests               # unit tests, no network
```

## License

MIT — see [LICENSE](../LICENSE).

---

## 한국어 안내

마크다운 표 한 장(`board.md`)을 AI 에이전트가 읽고 고칠 수 있게 해 주는 작은 MCP 서버입니다.

- 표는 그냥 `.md` 파일이라 메모장·깃으로 그대로 봅니다. 표 위아래 글과 줄바꿈 방식은 건드리지 않습니다.
- 도구 4개: `list_tasks`(담당·상태로 거르기), `due_soon`(며칠 안에 마감, 끝난 줄 제외), `preview_change`(바뀔 내용만 보여 주고 쓰지 않음), `apply_change`(미리보기 표를 받은 뒤에만 씀).
- 쓰기는 두 단계입니다. 미리보기와 쓰기 사이에 사람이 파일을 고쳤으면 쓰지 않고 「다시 미리보기」를 요구합니다. 지우기 도구는 일부러 없습니다.
- 설치·실행은 위 영어 절의 명령 그대로입니다. 공개 전에 `python scripts/check_private.py`로 개인 경로·이메일·전화번호·키가 없는지 확인하세요.

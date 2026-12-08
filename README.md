# oneday-claude-tools

Claude Code에서 쓰는 작은 도구 두 개입니다. 둘 다 따로 설치해서 씁니다.

| 폴더 | 무엇 | 필요한 것 |
|---|---|---|
| [pre-publish](pre-publish/) | 글을 공개하기 직전 다섯 단계 점검 스킬: 초안 꼴 → AI 말투 → 개인정보·비밀·금액 → 줄나눔·형식 → 체크리스트와 전후 표 | 파이썬 3.10+, 표준 라이브러리만 |
| [md-board-mcp](md-board-mcp/) | 마크다운 표 하나를 할 일 판으로 쓰는 MCP 서버 | 파이썬 3.10+, `mcp` 패키지 |

예시 글 하나로 pre-publish를 돌리면 걸린 것이 28건에서 고친 뒤 0건이 됩니다(`pre-publish/examples`).

## English

Two small tools for Claude Code, each installed on its own:

- **pre-publish**: a skill that runs a 5-step check on a post before you publish it (draft shape, AI-sounding phrasing, secrets and personal data, formatting, checklist with a before/after table). Standard library only.
- **md-board-mcp**: an MCP server that turns one Markdown table into a task board.

License: MIT ([LICENSE](LICENSE)).

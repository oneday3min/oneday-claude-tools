# pre-publish - 공개 전 마무리 Claude 스킬

블로그 글·SNS 글·README·릴리스 노트를 공개하기 직전에 Claude가 다섯 단계로 마무리하게 하는 스킬입니다.
스크립트는 파이썬 표준 라이브러리만 쓰고(설치할 패키지 없음), 문제를 **잡아내기만** 하고, 고쳐 쓰기는 `SKILL.md`의 절차대로 Claude가 맡습니다.

| 단계 | 하는 일 | 규칙 수 |
|---|---|---|
| 1 초안 꼴 | 제목·첫 줄(예고·인사·@)·자리표시·길이(X 가중 280자 포함) | 12 |
| 2 AI 말투 | 과장·번역투·결산 접속어·뭉툭한 말·같은 길이 문장 탐지 + 고친 본의 변경률·재주입·숫자 변화 대조 | 29 (패턴 25 + 리듬 1 + 대조 3) |
| 3 개인정보·비밀 | API 키·비밀번호·전화·주민번호·카드·계좌·지갑·내 돈 숫자·고객명·로컬 경로·메일·사설 IP·추천/추적 링크 | 17 |
| 4 형식·반복 | 같은 끝맺음 3연속·낱말 반복·줄 중복·코드 블록·빈 링크·괄호·제목 단계·원고와 게시본 대조 | 15 |
| 5 체크리스트 | 1~4 한 번에 + 사람 확인 6항목 + 걸린 수 전->후 표 | - |

## 설치

Claude Code 스킬 폴더에 이 폴더를 그대로 복사합니다.

```bash
git clone https://github.com/oneday3min/oneday-claude-tools.git
cp -r oneday-claude-tools/pre-publish ~/.claude/skills/
```

(Windows는 `%USERPROFILE%\.claude\skills\pre-publish`. 프로젝트에만 쓰려면 `<프로젝트>/.claude/skills/pre-publish`.) 파이썬 3.10 이상.

## 쓰는 예

Claude Code에서:

```
> 이 글 공개 전에 점검해 줘: drafts/post.md
> 개인정보만 봐 줘
> AI 티만 빼서 post.after.md로 저장해 줘
```

직접 돌릴 때(스킬 폴더에서):

```bash
python -X utf8 -I -B scripts/run_all.py drafts/post.md                       # 1~4 전부 + 체크리스트
python -X utf8 -I -B scripts/run_all.py post.after.md --before drafts/post.md   # 전->후 표
python -X utf8 -I -B scripts/run_all.py post.md --kind post --x               # SNS 글(제목 검사 끔, X 280자)
python -X utf8 -I -B scripts/privacy_check.py --repo .                        # 폴더를 공개하기 전 전체 검사
```

종료 코드: Critical 2 · Major 1 · Minor만 또는 없음 0 · 파일·규칙 오류 3.

## 전후 결과 (examples)

`examples/before.md`(가짜 제품 사용기 초안)를 이 스킬 절차대로 고친 것이 `examples/after.md`입니다. 아래 표는 `run_all.py examples/after.md --before examples/before.md`를 실제로 돌린 출력이고, `tests/test_run_all.py`가 이 숫자가 지금 규칙으로 돌린 값과 같은지 확인합니다.

| 단계 stage | 전 before (C/M/m) | 후 after (C/M/m) | 걸린 수 전->후 |
|---|---|---|---|
| 1 초안 꼴 / draft | 0/3/1 | 0/0/0 | 4 -> 0 |
| 2 AI 말투 / AI tone | 0/4/10 | 0/0/0 | 14 -> 0 |
| 3 개인정보·비밀 / privacy | 3/0/1 | 0/0/0 | 4 -> 0 |
| 4 형식·반복 / format | 0/2/4 | 0/0/0 | 6 -> 0 |
| 합 total | | | 28 -> 0 |

C/M/m = Critical/Major/Minor. 종료 코드는 before 2, after 0입니다.
고친 본을 원문과 대조하면(`ai_tone.py examples/after.md --against examples/before.md`) 바뀐 글자 43%(Minor, 50% 미만)·재주입 0이고, 숫자 변화는 단계 3에서 일부러 지운 가짜 전화번호·잔액·수익률뿐입니다.
`examples/before.md`에는 일부러 넣은 가짜 전화번호·가짜 키가 있어서 `.prepublishignore`에 적어 두었습니다.

## 규칙 고치기

- AI 말투: `rules/ai_tone.json` (`pattern`, `sev`, `min` = 한 글에 몇 번부터 걸릴지)
- 개인정보: `rules/privacy.json` (예시 값은 전부 가짜). 내 고객명·사내 낱말·공개 문의 메일은 `rules/privacy.local.json`에 같은 꼴로 적으면 더해집니다. 이 파일은 `.gitignore`에 있습니다.
- 금액이 주제인 글은 맨 위에 `pre-publish: allow-money`, 한 줄만 예외면 그 줄에 `pre-publish: allow`.

## 테스트

```bash
python -X utf8 -I -B -m unittest
```

pytest 없이 돕니다(설치돼 있으면 `python -B -m pytest -p no:cacheprovider`로도 돕니다). 저장소 자체에 개인정보가 없는지도 테스트 하나가 확인합니다.

## 참고

AI 말투 단계는 공개된 글쓰기 점검 스킬들(avoid-ai-writing, im-not-ai)의 분류 생각을 참고해 패턴과 문구를 새로 썼습니다.

## 라이선스

MIT - [LICENSE](../LICENSE)

---

## English

**pre-publish** is a Claude skill that walks a draft through five checks before you publish it:
(1) draft shape - title, lead line, leftover placeholders, length; (2) AI-sounding prose - detection script plus a rewrite procedure Claude follows in `SKILL.md`;
(3) personal data, secrets and money figures; (4) line breaks, Markdown form, repeated sentence endings, duplicated lines; (5) a checklist and a before/after table.
Patterns cover Korean and English. Standard library only, Python 3.10+.

Install: copy this folder to `~/.claude/skills/pre-publish`.

```bash
python -X utf8 -I -B scripts/run_all.py post.md [--before old.md] [--stages 1,3] [--kind post] [--x] [--json]
```

Exit codes: 2 Critical, 1 Major, 0 Minor only or clean, 3 read or rule error.
On the bundled example the total goes from 28 findings to 0 (table above). Put your own client names and internal words in `rules/privacy.local.json`.

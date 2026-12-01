# llm-wiki 연구 데이터베이스

Language: [English README (EN)](README.md) · **한국어 (KO)**

Release: **v0.3.1**

논문 PDF를 넣으면 **원문, 근거가 달린 요약카드, 연결된 위키, 참고문헌, 정적 웹**이 만들어지는 `llm-wiki` 템플릿입니다. 그리고 **어느 연구 프로젝트 폴더에서든** 그 DB를 찾아 쓸 수 있습니다. 이 저장소에는 논문이나 요약 기록이 들어 있지 않습니다.

```text
 PDF → inbox/ ─ ingest ─▶ sources/ ─▶ cards/ ─▶ wiki/ ─▶ indexes/ · refs.bib · qc/ · wiki-site/
                                         ▲
 연구 프로젝트 ── db-research ─────────────┘   (읽기 전용: DB · 내 연구 폴더 · 요청하면 웹)
```

## 빠른 시작: AI에게 말로 시키기

1. 이 저장소를 내려받아 **DB를 둘 폴더**에 풉니다 (`git clone` 또는 Code → Download ZIP).
2. 그 폴더를 Claude Code나 Codex에서 엽니다.
3. 이렇게 말합니다.

```text
이 폴더를 설치해 줘. 내가 정해야 하는 것은 하나씩 물어봐.
```

AI는 [AGENTS.md](AGENTS.md)의 설치 절차를 따라 다음을 묻습니다: DB 위치 확인, 설치할 도구(Claude Code, Codex, GJC), 설치할 스킬, 논문·위키 언어, 검색에 포함할 내 연구 폴더(선택). 미리보기를 보여 준 뒤 승인하면 설치합니다. 설치한 컴퓨터의 DB 경로는 `AGENTS.md` 끝의 **Local installation** 칸과 `~/.rch/search.json`에 기록됩니다.

직접 실행하려면 터미널에서 다음을 실행하고 질문에 답합니다.

```bash
python scripts/install_research_tools.py
```

| 스킬 | 하는 일 | 필수 여부 |
|---|---|---|
| `db-research` | DB, 내 연구 폴더, 웹(요청 시) 검색. 서버 불필요 | 권장 |
| `project-init` | 연구 프로젝트에 파일 3개를 만들고 DB 경로를 기록 | 선택 |
| `project-literature` | 문헌 후보·채택·원문 인용 확인·선택 BibTeX | 선택 |
| `llm-wiki-ops` | DB 폴더에서 ingest와 재생성 | 선택 (DB 폴더에는 이미 `.agents/skills/`에 있음) |

필요한 것: Python 3.10 이상. PDF ingest에는 PyYAML과 Docling이 더 필요합니다. 가상환경과 모델 캐시는 **클라우드 동기화 폴더 밖**에 두세요.

설치기는 자신이 만들지 않은 기존 스킬을 `--force` 없이는 바꾸지 않습니다. Windows와 WSL이 같은 폴더를 쓰면 각각 한 번씩 설치합니다. 경로는 시스템별로 따로 기록됩니다.

## 말로 쓰는 법

| 어디에서 | 이렇게 말하기 | 일어나는 일 |
|---|---|---|
| DB 폴더 | `inbox에 있는 PDF를 ingest해 줘. 실패와 검토 필요 항목을 따로 알려 줘.` | 중복 검사 → 변환 → 서지 대조 → 인용 검증 요약 → 위키·색인 |
| DB 폴더 | `QC를 돌리고 문제만 알려 줘. 아직 고치지 마.` | 품질 점검 |
| 아무 폴더 | `내 DB에서 teacher agency와 생성형 AI 문헌을 찾아 줘.` | `db-research` |
| 아무 폴더 | `내 연구 폴더에서 이 개념을 전에 어디에 썼는지 찾아 줘.` | 연구 폴더의 Markdown 검색 |
| 아무 폴더 | `DB를 먼저 찾고, 웹에서 2024년 이후 문헌도 찾아 줘.` | DB + 학술 API, 설치돼 있으면 paper-search·Aside |
| 프로젝트 폴더 | `이 프로젝트 표준 초기화해 줘.` | `AGENTS.md`, `CLAUDE.md`, `STATUS.md` |
| 프로젝트 폴더 | `찾은 것 중 3편을 후보로 기록해 줘.` → `후보 2를 채택해.` | 문헌 장부 |
| 프로젝트 폴더 | `후보 2의 원문 근거를 확인하고 citation packet을 만들어 줘.` | 원문 인용 대조 |
| 프로젝트 폴더 | `선택 문헌으로 references.bib를 갱신하고 초안의 인용을 검사해 줘.` | Bib와 인용 검사 |

## 요약카드

모든 카드는 같은 구조입니다: **YAML → Quick Card → Structured Summary → Deep Summary**.

- **Deep Summary는 직접 인용이 기본입니다.** 문헌고찰·결과·논의는 주장마다 원문 인용(각 3개 이상, 어려우면 이유 기록)을 답니다. 연구 공백·이론틀·방법·한계·결론도 원문 인용이 필요하며, 원문에 없을 때만 그 이유를 적습니다.
- 인용문은 변환 원문에 실제로 있는지 스크립트가 검사합니다. 쪽 표시를 확인할 수 없으면 쪽 번호를 지어내지 않습니다.
- **읽은 범위**를 기록하고, **Critical Notes**(이 논문으로 말할 수 없는 것과 주의점)는 저자의 주장과 분리합니다.
- 인용문이 원문에 있다는 것이 그 주장을 뒷받침한다는 뜻은 아닙니다. 마지막 판단은 사람이 합니다.

서지는 Crossref와 실제 출판사 페이지를 대조합니다([서지 검증](docs/metadata-verification.md)). `needs_review`/`verified`(확인 상태)와 `open`/`locked`(사람의 승인)는 별개이며, 잠긴 카드는 조용히 덮어쓰지 않습니다.

## 검색: db-research

```bash
python scripts/db_research.py doctor
python scripts/db_research.py all "teacher agency generative AI" "teacher autonomy chatbot"
```

| 구역 | 읽는 것 |
|---|---|
| DB | `wiki/`, `cards/` (근거 확인 때만 `sources/`) |
| 연구 폴더(workspace) | `.md` 본문. 요청하면 `.docx`·`.pdf` 등의 **파일 이름** |
| 등록 프로젝트 | `AGENTS.md`, `STATUS.md`, `PROJECT.md`, `literature-evidence.json` |
| 웹 (요청할 때만) | Crossref, ERIC, OpenAlex, 선택 Semantic Scholar |

- 서버와 색인 파일이 없고 Python 표준 라이브러리만 씁니다. Windows, WSL/Linux, macOS에서 같은 코드가 돕니다.
- **순위는 단어 기준이며 의미 순위가 아닙니다.** 스킬은 AI에게 검색어를 여러 개로 늘리고, 후보의 한 문장 요약을 읽어 뜻으로 다시 정렬하게 합니다.
- 한글 질문은 [search-synonyms.json](search-synonyms.json)으로 영어 검색어가 더해집니다. 자기 분야 용어를 추가하세요.
- 연구 폴더 검색은 이름에 data·interview·participant·student·면담·참여자·학생 등이 있는 폴더와 파일, 전사 형식 본문, 내려받지 않은 클라우드 파일, `.rch-ignore`가 있는 폴더를 건너뜁니다. **이 필터는 추정이며 개인정보 보호를 보장하지 않습니다.** 민감한 자료는 검색 폴더 밖에 두세요. 검색 결과는 사용하는 AI 서비스로 전달됩니다.
- 웹 검색어는 외부 API로 전송됩니다. API 키가 없으면 일부 서비스는 호출 제한에 걸릴 수 있고, 결과에 실패로 표시됩니다.

## 연구 프로젝트

연구 프로젝트는 DB **밖**에 둡니다. `project-init`의 기본 결과는 세 파일입니다.

| 옵션 | 만드는 것 |
|---|---|
| (없음) | `AGENTS.md`(연구 정보·규칙·DB 경로), `CLAUDE.md`, `STATUS.md` |
| `--literature` | `project-config.json` (문헌 도구를 쓰기 전에) |
| `--full` | 전체 파일과 `citation-packets/`, `drafts/`, `outlines/` |

`CLAUDE.md`는 `@AGENTS.md`, `@STATUS.md`를 불러오고 Codex는 `AGENTS.md`를 직접 읽으므로 같은 폴더를 두 도구로 쓸 수 있습니다. 자세한 절차: [프로젝트 작업 흐름](docs/project-workflow.md).

## 직접 명령 (참고)

```bash
python scripts/ingest_batch.py            # inbox/의 PDF 입수
python scripts/rebuild_all.py             # 위키·연결·웹 다시 만들기
python scripts/qc_report.py               # 품질 점검
python scripts/build_html_site.py --output wiki-site
```

## 공개와 저작권

- `papers/`, `inbox/`의 PDF와 **변환 원문 `sources/`, `wiki-site/sources/`는 Git에서 제외**합니다. 다른 사람의 저작물이므로 게시하지 마세요.
- 카드의 인용문과 위키의 그림도 공개 전에 확인하세요.
- GitHub Pages 배포는 **자동이 아니라 직접 실행할 때만** 됩니다(Actions → *Deploy research wiki* → Run workflow). 저장소를 비공개로 바꿔도 Pages 사이트가 비공개가 되는 것은 아닙니다.
- `AGENTS.md`의 Local installation 칸에는 내 컴퓨터 경로가 들어갑니다. 공개 저장소에 올리기 전에 지우세요.

## 문서

[설치와 도구](docs/research-tools-setup.md) · [프로젝트 작업 흐름](docs/project-workflow.md) · [서지 검증](docs/metadata-verification.md) · [기술 변경 이력](docs/changelog.md)

## 릴리스 기록

### v0.3.1

- 검색 스킬 이름을 `db-research`로 바꿨습니다(v0.3.0의 `rch-search`). 설정 파일 `~/.rch/search.json`은 그대로입니다.
- 설치기를 다시 실행하면 설치기가 만들었던 옛 스킬 폴더를 `~/.rch/retired/`로 옮깁니다.

### v0.3.0

- 새 검색 도구 `db-research`: 서버 없이 DB·연구 폴더·웹을 검색합니다. Knowledge Manager 연결 코드는 제거했습니다.
- 설치기를 다시 만들었습니다: 네 스킬 선택 설치(Claude Code·Codex·GJC), DB 경로 자동 인식과 `AGENTS.md` 기록, 말로 설치하는 절차.
- 빠져 있던 `project-init`, `project-literature` 스킬 원본을 포함했습니다.
- `project-init` 기본값을 파일 3개로 줄였습니다.
- Deep Summary를 직접 인용 중심으로 강화하고, 읽은 범위와 Critical Notes를 추가했습니다.
- 변환 원문을 Git에서 제외하고 Pages 배포를 수동 실행으로 바꿨습니다.

### v0.2.3

- 파일명은 서지정보가 확정된 뒤 전체 제목에서 고른 구별력 있는 키워드로 정합니다. QC는 임시 파일명, 레이어 간 불일치, 검증 기록 누락을 표시합니다.

이전 기록은 [기술 변경 이력](docs/changelog.md)을 참고하세요.

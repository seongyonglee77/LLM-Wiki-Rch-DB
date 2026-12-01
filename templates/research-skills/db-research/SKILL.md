---
name: db-research
description: Search my llm-wiki research DB, my other research project folders (research workspace) and, when asked, the web with paper-search and Aside, from any working directory. Use for “내 DB에서 찾아줘”, “DB 검색”, “문헌 찾아줘”, “다른 프로젝트에서 찾아줘”, “내 연구 폴더에서 찾아줘”, “웹까지 찾아줘”, “최신 논문 찾아줘”, literature search, or db-research. The default search skill for the DB; needs no search server. Read-only.
---

# db-research

DB root: `{{DB_ROOT}}`. Search code: `{{DB_ROOT}}/scripts/db_research.py` (Python 3.10+, standard library only). Use `python` on Windows and `python3` on WSL, Linux and macOS. Per-computer settings (DB, workspaces, projects): `~/.rch/search.json`. If the DB path above does not exist on this computer, run `doctor` and use the configured path; never guess another DB.

## Choose the zones

| The user asks about | Command |
|---|---|
| literature (default) | `db` |
| their other projects, drafts, notes, “where did I write about …” | `projects` |
| both, or it is unclear | `all` |
| web, latest or external papers (only when asked) | `all` first, then external search (below) |
| which DB, folders and engine are used | `doctor` |

```text
python "{{DB_ROOT}}/scripts/db_research.py" db "<query 1>" "<query 2>" "<query 3>" [--deep] [--sources]
python "{{DB_ROOT}}/scripts/db_research.py" projects "<query>" [--id PHD] [--files]
python "{{DB_ROOT}}/scripts/db_research.py" all "<query 1>" "<query 2>" [--files] [--web] [--since 2024]
```

## Search by meaning

The script ranks words, not meaning. You add the meaning step.

1. **Expand the question** into 3–6 separate queries: key terms, synonyms, neighbouring constructs, abbreviations. The DB may be in English while the question is Korean, so always include English queries, and Korean ones for project notes. Pass them in one command; rankings are merged. `<DB>/search-synonyms.json` adds some translations automatically.
2. For broad or conceptual questions add `--deep` (15 candidates plus linked wiki pages).
3. **Re-rank by meaning.** Read each candidate's `one_sentence` or snippet; open the Quick Card or Structured Summary of the promising ones. Order them by how well they answer the question, drop false matches, and say that you re-ranked.
4. If results are weak, try different wording once more (and `--sources` for a specific claim) before saying nothing was found.
5. When a search keeps missing a term the user uses, offer to add it to `search-synonyms.json`.

## Evidence

- A title or snippet is not evidence. Open the card or wiki page before saying what a paper found.
- Use `--sources` only to check a specific claim or quotation.
- A wiki synthesis page is a summary; cite the underlying paper.
- A project note or draft is the user's work in progress, not literature evidence.

## Project folders and workspaces

- A **workspace** (for example the whole research folder) is searched in its Markdown files. `--files` also matches names of `.docx`, `.pdf`, `.pptx` and `.xlsx` files without opening them; use it when the user looks for a manuscript or file.
- A **registered project** is limited to `AGENTS.md`, `STATUS.md`, `PROJECT.md` and `literature-evidence.json`.
- The script skips folders and files whose names suggest data, interviews, participants or students, transcript-like text, files not downloaded from the cloud, and folders containing `.rch-ignore`. **These filters are heuristics.** If a result looks like participant or student information, do not quote or open it; tell the user the path and suggest a `.rch-ignore` file in that folder.
- Open a matched file only when it is needed to answer, and only inside the project the question is about.
- Add or change folders only when the user asks:

```text
python "{{DB_ROOT}}/scripts/db_research.py" register-project --id P-ALPHA --path "<project folder>"
```

Workspaces and extra `exclude` words are edited in `~/.rch/search.json`.

## External search

Only when the user asks. Read `references/external-search.md` and follow it: quick candidates with `web`, thorough discovery with the `paper-search` skill, verification with the `aside-browser` skill. Report `source_status`; a failed or rate-limited source is not an empty result. `OPENALEX_API_KEY` and `SEMANTIC_SCHOLAR_API_KEY` are used when set.

## Report

Keep the zones apart, labelled `[DB]`, `[PROJECT]`, `[WEB]`. Give the answer; for each item the title, year, why it is relevant and the file path or URL; the DB root; the queries used; the engine (“lexical search; meaning re-ranking by the assistant”); what was actually read (title, summary, full text, metadata, abstract); and what was not searched or was skipped.

## Boundaries

Searching never writes. Do not edit the DB or projects, ingest, download PDFs or record candidates. If the user asks to save candidates, verify quotations or build a bibliography, finish the search and then use `project-literature`.

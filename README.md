# llm-wiki research database

Language: **English (EN)** · [한국어 README (KO)](README.ko.md)

Release: **v0.3.1**

A `llm-wiki` template: drop in paper PDFs and get **parsed text, quotation-grounded summary cards, a linked wiki, a bibliography and a static site**. You can then search that database **from any research project folder**. This repository contains no papers or summary records.

```text
 PDF → inbox/ ─ ingest ─▶ sources/ ─▶ cards/ ─▶ wiki/ ─▶ indexes/ · refs.bib · qc/ · wiki-site/
                                         ▲
 research project ── db-research ─────────┘   (read-only: DB · your research folder · web on request)
```

## Quick start: ask your agent

1. Download this repository into **the folder where your database will live** (`git clone`, or Code → Download ZIP).
2. Open that folder in Claude Code or Codex.
3. Say:

```text
Set up this folder for me. Ask me one question at a time for anything I need to decide.
```

The agent follows the setup procedure in [AGENTS.md](AGENTS.md): it confirms the database location, asks which agents (Claude Code, Codex, GJC) and skills to install, the paper and wiki languages, and optionally a research folder to include in search. It shows a preview and installs after you agree. The database path of each computer is recorded in the **Local installation** block of `AGENTS.md` and in `~/.rch/search.json`.

To do it yourself, run this in a terminal and answer the questions:

```bash
python scripts/install_research_tools.py
```

| Skill | What it does | |
|---|---|---|
| `db-research` | Search the DB, your research folder and, on request, the web. No server | recommended |
| `project-init` | Create three files in a research project and record the DB path | optional |
| `project-literature` | Candidates, selection, quotation checks, selected BibTeX | optional |
| `llm-wiki-ops` | Ingest and rebuild in the DB folder | optional (the DB folder already has it in `.agents/skills/`) |

Requirements: Python 3.10+. PDF ingest also needs PyYAML and Docling. Keep virtual environments and model caches **outside cloud-synced folders**. The installer does not replace skills it did not create unless you pass `--force`. If Windows and WSL share the folder, install once in each; paths are recorded per system.

## Using it by talking

| Where | Say | What happens |
|---|---|---|
| DB folder | `Ingest the PDFs in inbox. List failures and items needing review separately.` | duplicate check → parse → metadata comparison → quotation-checked summary → wiki and indexes |
| DB folder | `Run QC and report problems only. Do not fix yet.` | quality check |
| any folder | `Search my DB for teacher agency and generative AI.` | `db-research` |
| any folder | `Find where I wrote about this concept in my research folder.` | Markdown search of your research folder |
| any folder | `Search the DB first, then the web for work since 2024.` | DB + scholarly APIs, plus paper-search and Aside if installed |
| project | `Initialize this project with the standard template.` | `AGENTS.md`, `CLAUDE.md`, `STATUS.md` |
| project | `Record three of these as candidates.` → `Select candidate 2.` | evidence ledger |
| project | `Check candidate 2 against the source and make a citation packet.` | quotation match |
| project | `Update references.bib from the selected works and check the draft citations.` | bibliography and citation check |

## Summary cards

Every card has the same structure: **YAML → Quick Card → Structured Summary → Deep Summary**.

- **The Deep Summary is built on direct quotations.** Literature review, findings and discussion attach a quotation to every claim (at least three each, or a recorded reason). Research gaps, theoretical framework, method, limitations and conclusion also need quotations; only when the source offers none may the card say why.
- A script checks that each quotation exists in the parsed source. Page numbers are never invented.
- The card records **what was read**, and **Critical Notes** (what the paper cannot support) stay separate from the authors' claims.
- A quotation existing in the source does not prove that it supports a claim. That judgement stays with you.

Bibliographic data are compared with Crossref and the actual publisher page ([verification](docs/metadata-verification.md)). Verification status (`needs_review`, `verified`) and human approval (`open`, `locked`) are separate; locked cards are never silently overwritten.

## Search: db-research

```bash
python scripts/db_research.py doctor
python scripts/db_research.py all "teacher agency generative AI" "teacher autonomy chatbot"
```

| Zone | What is read |
|---|---|
| DB | `wiki/`, `cards/` (`sources/` only to check evidence) |
| Research folder (workspace) | Markdown text; **file names** of `.docx`, `.pdf` and similar on request |
| Registered project | `AGENTS.md`, `STATUS.md`, `PROJECT.md`, `literature-evidence.json` |
| Web (on request only) | Crossref, ERIC, OpenAlex, optionally Semantic Scholar |

- No server or index file; Python standard library only. The same code runs on Windows, WSL/Linux and macOS.
- **Ranking is by words, not meaning.** The skill tells the agent to search several wordings and re-rank candidates by reading their one-sentence summaries.
- Korean questions gain English terms through [search-synonyms.json](search-synonyms.json). Add the terms of your field.
- Workspace search skips folders and files whose names suggest data, interviews, participants or students, transcript-like text, undownloaded cloud files and folders with `.rch-ignore`. **These filters are heuristics, not a privacy guarantee.** Keep sensitive material outside searched folders. Search results are sent to your AI service.
- Web queries are sent to external APIs. Without API keys some services may rate-limit; the result shows the failure.

## Research projects

Keep research projects **outside** the database. By default `project-init` creates three files.

| Option | Creates |
|---|---|
| (none) | `AGENTS.md` (study details, rules, DB path), `CLAUDE.md`, `STATUS.md` |
| `--literature` | `project-config.json` (before using the literature tools) |
| `--full` | the complete set plus `citation-packets/`, `drafts/`, `outlines/` |

`CLAUDE.md` imports `@AGENTS.md` and `@STATUS.md`, and Codex reads `AGENTS.md` directly, so both tools can work in the same folder. See [project workflow](docs/project-workflow.md).

## Direct commands

```bash
python scripts/ingest_batch.py            # admit PDFs from inbox/
python scripts/rebuild_all.py             # rebuild wiki, links and site
python scripts/qc_report.py               # quality report
python scripts/build_html_site.py --output wiki-site
```

## Publishing and copyright

- PDFs in `papers/` and `inbox/`, and **parsed full text in `sources/` and `wiki-site/sources/`, are git-ignored.** They are other people's copyrighted work; do not publish them.
- Check quotations in cards and figures in wiki pages before publishing.
- GitHub Pages deploys **only when you run it** (Actions → *Deploy research wiki* → Run workflow). Making a repository private does not make its Pages site private.
- The Local installation block in `AGENTS.md` contains your paths. Remove it before publishing.

## Documents

[Setup and tools](docs/research-tools-setup.md) · [Project workflow](docs/project-workflow.md) · [Metadata verification](docs/metadata-verification.md) · [Changelog](docs/changelog.md)

## Releases

### v0.3.1

- The search skill is now `db-research` (`rch-search` in v0.3.0). Settings stay in `~/.rch/search.json`.
- Re-running the installer moves the old skill folder it created to `~/.rch/retired/`.

### v0.3.0

- New `db-research`: server-free search over the DB, a research folder and the web. The Knowledge Manager bridge was removed.
- Rewritten installer: choose among four skills for Claude Code, Codex and GJC; detects the DB path and records it in `AGENTS.md`; can be run by asking your agent.
- Added the missing `project-init` and `project-literature` skill sources.
- `project-init` now creates three files by default.
- Quotation-based Deep Summary, with source coverage and Critical Notes.
- Parsed full text is git-ignored and Pages deployment is manual.

### v0.2.3

- Final filenames use descriptive title terms chosen after metadata is finalized; QC flags provisional names, cross-layer mismatches and missing verification records.

See the [changelog](docs/changelog.md) for earlier releases.

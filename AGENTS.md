# llm-wiki Local Operating Contract

This folder is the active llm-wiki root.

## Public repository profile

This repository uses `km-config.json` with `publication_profile: public-summary-only`. PDFs may exist in a local untracked `papers/` or `inbox/` folder for future ingest, but they must never be committed. Parsed full text (`sources/`, `wiki-site/sources/`) is other authors' copyrighted work: it is git-ignored and must never be pushed or published. Before publishing cards, wiki pages or `wiki-site/`, check the quotations and figures, and confirm with the user that the repository and any Pages site should be public. The Pages workflow runs only when started by hand. QC ignores the deliberately absent PDF layer only under this explicit profile; all other required layers and links must still exist.

## Language contract

- `sources/`, `cards/`, paper summaries, bibliographic metadata, and `refs.bib` use English by default (`paper_language: en`). Preserve original titles, author names, quotations, and citation metadata.
- `wiki/`, overview/concept/question/project explanations, navigation indexes, and their labels use the configured `wiki_language`. The public template defaults to English (`wiki_language: en`).
- At setup, ask separately for the paper/card/source language and the wiki/synthesis language when either is unset. Offer English, Korean, or another specified language; never infer the choice from the model, operating-system locale, or chat language.
- A paper record remains in its configured paper language; the navigation and explanatory synthesis layer follows its separately configured wiki language.

## Setup requests (“install this”, “설치해 줘”, “setup”)

When the user asks you to set up this downloaded folder, do it for them. Do not hand them commands to type.

1. Confirm this folder (it contains this file, `km-config.json` and `scripts/`) as the database. If it is inside a temporary or download folder, ask where it should live first.
2. Check Python 3.10+. PDF ingest also needs Docling; db-research and project-init need only Python.
3. Ask, one short question at a time: which agents (Claude Code, Codex, GJC); which skills (`db-research`, `project-init`, `project-literature`, `llm-wiki-ops`; the user may leave any out); the paper language and wiki language if unset; and an optional research folder to include in search. Warn that a research folder must not expose participant or student data.
4. Preview: `python scripts/install_research_tools.py --clients <list> --skills <list> [--workspace "PHD=<folder>"]`. Summarize the planned writes.
5. After the user agrees, repeat with `--apply`. The installer records this computer's database path in the “Local installation” block at the end of this file and in `~/.rch/search.json`.
6. Verify with `python scripts/db_research.py doctor` and report the database path, installed skills and anything skipped. Existing skills the installer did not create are never replaced without `--force`; ask before using it.

If the user moves the folder, run steps 4–6 again from the new location with `--force`.

## Startup

- Read this file and `km-config.json` at the start of each session.
- Do not rely on memory from earlier sessions.
- Inspect `indexes/`, `wiki/`, and `cards/` before scanning the whole tree.
- State the active root and write scope before broad or destructive changes.
- Treat this repository as potentially cloud-synced. Never create `.venv`, `venv`, virtualenv, conda env, package cache, model cache, or heavyweight dependency folders inside it.
- Docling and PDF dependencies must use the global/user Python runtime or an explicitly approved environment outside all cloud-synced folders.
- Install dependencies only in a user-selected environment outside this repository and any cloud-synced folder. Do not assume a particular drive, username, or environment path.
- Windows, WSL/Linux, and macOS may share source files and research data, but must not share the same Python environment folder. Use a separate native environment for each operating system.
- Before adding runtime dependencies, confirm the intended operating surface: Windows native, WSL/Linux, macOS, or mixed Windows+WSL. Use a platform-specific environment for each selected surface.

### Windows + WSL operating surfaces

- Windows native, WSL2/Linux, and macOS are supported operating surfaces. Use the path format and Python executable native to the current surface; never invoke a Windows executable from WSL/Linux or vice versa.
- The project-local `.agents/skills/llm-wiki-ops` is shared with any client that reads this repository's skill format.

## Storage Contract

- `inbox/` is the manual intake folder for new PDFs.
- Successful ingests move PDFs to `papers/`.
- `sources/{stem}.md` is the canonical parsed source Markdown.
- `cards/{stem}.md` is the detailed human-readable research card.
- `wiki/{stem}.md` is the synthesis/navigation node.
- `refs.bib` is generated output. Do not manually edit it.
- `registry/legacy/refs.bib` may store old Zotero/Better BibTeX exports, but it is not canonical.

## Paper Scope and Locked Records

Every ingest, audit, correction, and refresh must resolve an exact `record_id` before writing. The default write scope is only that paper's PDF, source, card, wiki node, registry entry, index rows, bibliography entry, and QC evidence.

- Do not modify another paper's card, YAML, source, wiki node, registry entry, index entry, `refs.bib` entry, or QC evidence unless the user explicitly requests a multi-paper operation.
- A `locked` card and its matching `refs.bib` entry may change only after explicit paper-specific user direction or approval.
- Audit-only work may write audit reports and QC evidence, but must not change cards or bibliography entries.
- If a generated aggregate file cannot preserve non-target records during a single-paper task, stop before writing.

## Retrieval Policy

1. Search `indexes/`, `wiki/`, and `cards/` first.
2. Read `sources/` when the card is incomplete or a claim needs verification.
3. Read the PDF in `papers/` when parsed text or page/figure context is insufficient.
4. Use external web or scholarly search only when explicitly requested or when running metadata audit.
   Mandatory ingest metadata verification is an authorized part of ingest: query
   Crossref and inspect the actual publisher page in an available browser. Aside
   and its skill are optional; never silently skip verification when unavailable.
5. If local evidence is missing, say so. Do not invent citations, DOI values, results, or claims.

From any folder, use the `db-research` skill (`scripts/db_research.py`). It is read-only, needs no server and ranks words rather than meaning: expand the question into several queries and re-rank candidates by reading their summaries. Search the web only when the user explicitly asks for external or current literature.

## Ingest Trigger

This repository-local `llm-wiki-ops` skill handles DB ingest and maintenance when the agent is operating in this DB root. It is not a general search workflow; use `db-research` for searching. A bare `ingest` request means every top-level PDF in this root's `inbox/`; if none exist, report that there is nothing to ingest and do not run an empty pipeline.

When the user says "ingest this file", "ingest all new PDFs in inbox", or equivalent natural language, run the complete workflow:

```text
discover inbox PDFs
  -> detect duplicates
  -> parse with Docling
  -> validate extracted text
  -> create a provisional parsed source and move valid PDFs to papers/
  -> query Crossref and save the paper-scoped comparison report
  -> summarize the parsed source and finalize title/author/year metadata
  -> inspect the actual publisher citation/status page in a browser; optionally
     load aside-browser and use Aside when the user has installed it
  -> include publisher_verification (method: browser or aside) in the evidence
  -> compare finalized metadata with Crossref again; record verification separately
     from human open/locked approval, retaining failures/conflicts as needs_review
  -> rekey the PDF, source, card, wiki, and parse manifest to the final stem
  -> rebuild registry, indexes, refs.bib, QC, and wiki-site
  -> report success, failure, duplicate, excluded, and needs-review items
```

The rebuild step also maintains `wiki/{overviews,concepts,projects,questions}/index.md` navigation pages without replacing their curated introductions. It appends newly created pages, and QC must resolve every wikilink to an actual Markdown file; a visible link with a missing target is a failure.

The optional static web layer lives in `wiki-site/`. It is generated from `wiki/`, `cards/`, and `sources/` by `scripts/build_html_site.py`, must remain separate from canonical Markdown, and must be safe to publish through GitHub Pages. Rebuild it after wiki, card, or source changes and verify that generated local HTML links and assets resolve.

Deep-summary contract: keep the card structure (YAML, `# Quick Card`, `# Structured Summary`, `# Deep Summary`) of `templates/template-paper-summary.md`. The Deep Summary is quotation-based: at least three substantive claims each for Theory & Literature Review, Findings and Discussion (or a coverage note when the source cannot support them), each with an exact quotation checked against the parsed source. Evidence JSON must also give `detail_quotes` for gaps_and_research_questions, theoretical_framework, methodology, limitations and conclusion (a verified quotation each, or `no_quote_reason`), one-line `source_coverage`, and 1-5 `critical_notes` that are the reader's assessment, never the authors' claims. Do not invent quotations or page numbers.

Use `scripts/ingest_batch.py` for deterministic file operations. LLM judgment is used for improving summaries after source extraction; scripts do not call another LLM.

Follow `docs/metadata-verification.md` for the required publisher evidence schema,
optional Aside installation, local API configuration, and online/print/article-number
handling. A successful parse is an admission, not a completed ingest. Do not infer
final publication from an article number or a DOI alone. Routine metadata audits
skip locked records; explicit locked drift checks do not authorize modifications.
No OpenAlex query or automatic recheck scheduler is implemented in this path.

Filename normalization has two stages. Parsing creates a provisional stem so the source can be admitted and passed to the summary workflow. Before summary finalization, require a real title, a four-digit citation year, every named author, and 2-3 descriptive title terms chosen from across the full title. Reject `et al.` and placeholders; avoid generic field or academic wording and never select the first three words by position. After these checks, `fill_summary_cards.py` rekeys the PDF, source, card, wiki, and parse manifest to the final `YYYY_AuthorSurnames_DescriptiveTitleTerms` stem. Persist `filename_status.state: canonical`, policy `descriptive-v2`, and the chosen terms in YAML. Resolve collisions by choosing alternate title terms; stop if no distinct descriptive name is possible. QC flags every provisional record, including unsummarized records, and checks canonical stems, layer paths, source/card bibliographic fields, and record IDs. It also flags missing metadata-verification records. Reuse finalized metadata without a second full-document LLM read.

PDF extraction order is Docling first, then `opendataloader-pdf`, then `pypdf`, then `pdftotext`. Record the extractor used and any earlier fallback failures in the parse manifest.

## Runtime Policy

- Use the Python executable from the selected OS-native environment. From PowerShell, invoke that environment's `python.exe`; from WSL/Linux/macOS, use its `python` executable.
- Do not install dependencies into this folder.
- If Docling is missing, install it only in a global/user runtime or explicitly approved environment outside cloud-synced folders, then verify `import docling` before ingest.
- If a platform-native runtime is needed, place it outside this repository and any cloud-sync root.
- Do not reuse a WSL `venv` as a Windows `venv`, or a Windows `venv` as a WSL `venv`. Native wheels, scripts, executable names, and path handling differ.
- `opendataloader-pdf` and `pdftotext` are optional fallback extractors. Before installing them, report which platforms are missing them and let the user choose Windows only, WSL/Linux only, macOS only, or multiple platform-specific installs.
- Do not use `ingest_batch.py` as a harmless empty smoke test unless `inbox/` has first been inspected and confirmed empty. For no-ingest validation, run `build_registry.py`, `build_indexes.py`, `export_refs_bib.py`, and `qc_report.py` directly.
- Record runtime checks in `logs/setup-validation.md`.

## Bibliography Policy

- Card YAML and `registry/works.jsonl` are inputs.
- Root `refs.bib` is generated output.
- After a card metadata change, rebuild only the targeted paper's registry/index/bibliography/QC records unless a multi-paper operation was explicitly requested.
- Project `references.bib` files are generated subsets and must not be manually edited.
- Drafts may cite only keys present in the relevant generated bibliography.

## Taxonomy Policy

Do not automatically create, split, merge, or move category folders. Write taxonomy proposals to `qc/taxonomy-review-YYYY-MM-DD.md`; only user approval may authorize category path changes.

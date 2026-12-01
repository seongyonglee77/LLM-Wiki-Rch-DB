# Technical change log

## 2026-12-01: v0.3.1 search skill renamed to db-research

- The search skill and script are now `db-research` and `scripts/db_research.py`
  (v0.3.0 shipped them as `rch-search`). Search settings stay in
  `~/.rch/search.json`.
- Running the installer again moves a `rch-search` folder it created to
  `~/.rch/retired/`, so the skill is not listed twice.

## 2026-12-01: v0.3.0 search, setup and quotation-based summaries

This update ports reusable implementation and documentation only; no papers,
extractions, cards, project records, secrets or machine-specific paths.

- Add `scripts/rch_search.py` and the `rch-search` skill: server-free lexical
  search over the DB, a research workspace, registered projects and scholarly
  APIs, with synonym expansion and privacy skip rules. Remove the Knowledge
  Manager bridge.
- Rewrite the installer: choose among four skills for Claude Code, Codex and
  GJC, detect the DB path, record it per operating system in `AGENTS.md`, and
  support setup by asking the agent. Add the missing `project-init` and
  `project-literature` skill sources.
- Make `project-init` create three files by default (`--literature`, `--full`).
- Require direct quotations for the core Deep Summary items, record source
  coverage, and keep the reader's Critical Notes separate from author claims.
- Git-ignore parsed full text and make the Pages workflow manual.

## 2026-10-24: Ingest and verification

This update ports reusable implementation and documentation only. It includes no
personal papers, source extractions, summary cards, project records, API secrets,
QC snapshots, local browser profiles, or machine-specific runtime paths.

- Stage extraction before admission and check file-hash/DOI/title duplicates.
- Finalize names from source-grounded summary metadata and regenerate the final
  wiki, synthesis relationships, registry, index, bibliography, QC and static site.
- Require complete named authors, a four-digit citation year, and 2-3 descriptive
  title terms before filename finalization. Persist a canonical filename marker
  and chosen terms; resolve collisions using alternate title terms.
- Make QC flag provisional names before summary work, cross-layer filename and
  source/card metadata mismatches, and missing metadata-verification records.
- Preserve finalized title, authors, year, and DOI in source frontmatter when
  rekeying, including when the provisional stem already equals the final stem.
- Enforce developed deep-summary evidence and exact source quotations inline.
- Query Crossref on admission and against finalized bibliographic fields.
- Require a real publisher-page evidence handoff before final summary writes.
  Ordinary browsers are supported; Aside Browser and its skill are optional.
- Record verification separately from human approval. Failures and differences
  remain needs-review; routine audits skip locked records.
- Preserve online/print dates and article numbers separately; export `eid`.
- Load public endpoint overrides from process environment or ignored local `.env`;
  publish only `.env.example`. OpenAlex queries and periodic scheduling remain planned.
- Preserve the public-summary-only QC profile and empty default data layers.

See [metadata verification](metadata-verification.md) for installation choices,
configuration, evidence schema, state handling and implementation limits.

Validation: 94 unit/integration tests passed on WSL/Linux, including default locked
audit exclusion and public PDF-layer handling. The focused Windows suite passed
44 tests. No real ingest or research-record rebuild was run for this release.

Filename/QC gate follow-up: 50 focused Windows tests pass, covering filename
selection, complete-author and year gates, rekeying, source/card metadata sync,
verification handoff, and public-profile QC. The full Windows suite ran 99 tests;
92 passed, one was skipped, and six unrelated cross-platform tests failed because
this host lacks Windows symlink privileges or those tests expect POSIX path
semantics. No research records or PDFs were added.

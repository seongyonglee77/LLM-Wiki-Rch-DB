---
name: project-literature
description: Record DB literature candidates in an initialized research project, verify source quotations, make citation packets, generate selected bibliography, or validate the evidence ledger. Use for “후보 표에 기록”, “원문 확인해서 citation packet”, “선택 문헌 Bib”, not simple read-only searches (use db-research for those).
---

# Project evidence operations

Bound DB: `{{DB_ROOT}}`. Read project AGENTS.md and STATUS.md first, plus PROJECT.md and project-config.json when present. If project-config.json is missing and the request writes literature records, packets or a bibliography, add it with `scripts/project_init.py --project "<target>" --literature` (preview, then `--apply`). Never add it for a search-only request. Reject a different DB binding rather than silently switching. Read `{{DB_ROOT}}/docs/project-workflow.md` for record schema and CLI examples.

Route only the requested operation; never force outline/draft/ingest:

- Search only: use db-research, no project writes.
- Find and record candidates: use db-research, inspect actual cards/registry, propose rationale and argument roles; write candidate records via project_literature.py upsert. Selection remains candidate unless the user explicitly selected the records. User's “후보 3,5 채택” authorizes that selection; resolve those numbers to exact record_ids before writing.
- Verify/packet: inspect the record's canonical sources Markdown; quote exact text, preserve reliable source page markers only. Distinguish quotation match from page verification and from support for the proposed interpretation. No page marker means blank locator/manual review, not a fabricated page. Use upsert then packet. On missing evidence, write the uncertainty, not a verified claim.
- Bibliography: run export_project_bib.py; only selected keys from the DB refs.bib. Never invent or manually edit generated Bib entries.
- Validate: project_literature.py validate; verify_draft_citations.py for a requested Markdown draft. Deterministic checks do not replace human evaluation of argument support.

The canonical structured ledger is literature-evidence.json; literature-evidence.md and citation packets are generated readable views. Preserve other records, project decisions and existing manuscripts. After successful requested writes update STATUS.md with changed files, limits and next action. New external papers not yet in registry go to citation-gaps.md (create it if absent), not fake DB record_ids. External search requires explicit user intent. No DB canonical writes here; DB ingestion is a separately requested DB-root operation.

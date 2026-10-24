# Technical change log

## 2026-10-24: Ingest and verification

This update ports reusable implementation and documentation only. It includes no
personal papers, source extractions, summary cards, project records, API secrets,
QC snapshots, local browser profiles, or machine-specific runtime paths.

- Stage extraction before admission and check file-hash/DOI/title duplicates.
- Finalize names from source-grounded summary metadata and regenerate the final
  wiki, synthesis relationships, registry, index, bibliography, QC and static site.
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

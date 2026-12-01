# Ingest and bibliographic verification

Every new ingest queries Crossref and requires an independent check of the actual
publisher citation/status page. Use an available browser. Aside Browser and the
`aside-browser` skill are optional user installations, not package dependencies.
No personal browser profile, credentials, papers, summaries, or local paths are
included in the public template.

## Workflow

1. Put local PDFs directly in `inbox/`. The active agent runs `ingest_batch.py`;
   extracted sources are staged before admission and duplicate checks. A parsed
   source is not a completed ingest.
2. Admission queries Crossref by DOI, or searches title/authors when DOI is absent.
   Ambiguous candidates are not silently accepted. Reports are saved under
   `qc/metadata/`; the admission returns `needs_review` and a publisher-check handoff.
3. Read the sanitized parsed Markdown and prepare detailed source-grounded summary
   evidence. Finalize all authors, title, citation year, DOI and source fields.
4. Inspect the actual publisher page in your browser. Use `method: browser` for
   your agent's browser or a human page check. If you choose Aside, install it and
   its skill, load that skill, run `aside guide`, and use `method: aside` with the
   actual Aside session ID. Search snippets are not an independent publisher check.
5. Include the actual observations in `publisher_verification` below. Missing
   evidence blocks `fill_summary_cards.py` before any rename/write. An unavailable
   browser/API is explicitly recorded as needs-review, never a successful check.
6. Finalization queries Crossref again against the final metadata, validates
   source quotations and deep-summary coverage, rekeys the artifacts, then rebuilds
   synthesis links, registry/index/bibliography/QC and the static site.

The deterministic Python scripts do not call an LLM or install a browser. The
active agent performs the browser and source-summary work. A recorded browser
handoff is evidence supplied by the agent/human, not cryptographic browser proof.
Crossref fields are compared, not silently applied to existing approved metadata.

## Optional Aside installation

Aside is optional. Users who prefer it should install Aside Browser and the
`aside-browser` skill from the current official instructions at
[Aside](https://aside.com/), choosing the version appropriate for their operating
system. Follow the installed skill and `aside guide`; no personal install path is
assumed. If it is unavailable, use an existing browser instead. If no actual
publisher inspection is possible, record `unavailable` and retain needs-review.

## API configuration

Copy `.env.example` to a local ignored `.env` only if overrides are needed:

```dotenv
CROSSREF_BASE_URL=https://api.crossref.org
OPENALEX_BASE_URL=https://api.openalex.org
# CROSSREF_MAILTO=your-real-contact-address
```

Priority is process environment, then root-local `.env`, then public code defaults.
The reader accepts literal key/value lines and optional quotes, not shell expansion.
No API key is needed for the public Crossref API. An optional real `CROSSREF_MAILTO`
identifies polite-pool requests. Keep credentials and personal contact data out of
commits. OpenAlex is configured for future use but is not queried by this workflow.
The Crossref client uses standard-library HTTP, bounded timeouts and limited retries
for transient failures/rate limits; no extra dependency is installed.

## Publisher evidence

This is a schema example, not a real paper. Include observed fields explicitly,
using empty strings for absent pagination, issue or article number. Use the actual
HTTPS publisher URL, a timezone-aware timestamp within seven days, an exact short
page excerpt, and notes about any disagreement or uncertainty.

```json
{
  "publisher_verification": {
    "method": "browser",
    "status": "verified",
    "checked_at": "<actual ISO timestamp with timezone>",
    "url": "https://<publisher>/<article>",
    "metadata": {
      "title": "<observed title>",
      "authors": ["<Family, Given>"],
      "year": "<citation year>",
      "doi": "<observed DOI or empty if none>",
      "source_type": "journal",
      "source_title": "<journal>",
      "volume": "",
      "issue": "",
      "pages": "",
      "article_number": "",
      "publisher": "<publisher>"
    },
    "publication_stage": "version_of_record",
    "publication_note": "<publisher evidence for stage and citation completeness>",
    "evidence": "<exact short page excerpt>",
    "notes": "<browser used and reconciliation with source/Crossref>"
  }
}
```

For Aside, set `method: aside` and add the actual `session_id`. Ordinary browser
checks do not require an Aside session ID. For a blocked attempt, use
`status: unavailable`, the attempted URL, actual timestamp, and failure details in
`notes`; do not fabricate observations or a successful session. This allows saving
an honest source-grounded summary while metadata remains needs-review.

## Verification, approval, and publication

- `metadata_verification.status`: `pending_publisher`, `needs_review`, or `verified`.
  Verified requires agreement with both Crossref and the publisher observations.
- `metadata_status`: `open` or `locked`, representing human approval/write protection.
  Verification never silently grants a locked state. Audits skip locked cards by
  default; explicit locked drift checks only report and do not authorize changes.
- `publication_stage`: publisher-observed `online_first`, `version_of_record`,
  `in_press`, `book`, `chapter`, `conference`, or `unknown`.

An article number does not alone prove final citation status. A publisher-confirmed
online-only final citation does not need invented print pages or a future issue.
Conversely, a Version of Record may still await issue citation metadata. Preserve
online and print dates separately; never substitute deposit/index dates. Preserve
`citation_info.article_number` separately and export it as BibTeX `eid`.

Proposed extensions, not implemented: `bibliographic_completeness` with provisional,
online-complete and issue-complete states, and `metadata_followup` with required,
next-check date and reason. Future routine follow-up eligibility should require
`metadata_status: open` and a recorded follow-up requirement. Locked records are
skipped even if an old follow-up date remains. No scheduler or bulk record migration
is part of this release.

## Audit and QC

```sh
python scripts/metadata_audit.py --record-id 'paper:<exact-stem>'
```

The audit performs real Crossref comparison, saves dated paper-scoped reports, and
leaves cards/bibliography unchanged. The active agent also performs the publisher
inspection. Add `--include-locked` only for an explicitly requested locked drift
audit. QC detects missing verification records, pending checks, missing reports,
bibliographic changes after verification, provisional filenames, and mismatched
record layers. The public-summary-only profile continues to permit deliberately
absent local PDF files while validating the other layers.

## Official references

- [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)
- [Crossref versioning](https://www.crossref.org/documentation/principles-practices/best-practices/versioning/)
- [Crossref bibliographic metadata](https://www.crossref.org/documentation/principles-practices/best-practices/bibliographic/)

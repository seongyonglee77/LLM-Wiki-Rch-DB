# External search and verification

Read this when the user asks for web, external or latest literature. DB-only and project-only requests do not authorize external search, and a missing local result does not either.

## 1. Pick the discovery tool

| Need | Tool |
|---|---|
| A quick look, a few candidates | `db_research.py web "<query>"` (Crossref, ERIC, OpenAlex; no key required, rate limits apply) |
| A thorough or ranked candidate list, Scopus, many queries, APA export | the `paper-search` skill, if installed. Read its `SKILL.md` and follow it; it keeps its own keys. Never open or print its `.env` |
| Pages that have no API: publisher sites, calls for papers, special issues, reports | the `aside-browser` skill |

Query text is sent to outside services. Never include names, unpublished text, participant or student information.

Before recommending a candidate, compare it with the DB: `already_in_db` in `web` results, otherwise a `db` search by DOI or title.

## 2. Verify with Aside (default)

1. Load the installed `aside-browser` skill. If its browser tools are available, use them; otherwise follow its CLI guide. Aside is the default for this step even when other web tools exist.
2. Pass the research question, the scope and the candidate titles or DOIs. Ask for read-only evidence: canonical URL, observed title, authors, publication dates, venue, DOI, volume, issue, pages or article number, and the abstract or full-text passages that show relevance. A search-result snippet verifies nothing.
3. If full text needs institutional access, use the publisher's normal “access through your institution” flow in the signed-in browser. If sign-in, MFA, CAPTCHA or another direct user action is required, stop on that page and ask the user. Never ask for credentials in chat and never try to get around a challenge. If access stays unavailable, mark `authentication_required` or `unverified`.
4. Respect access rules and rate limits. Do not add behaviour meant to hide automation. Download a PDF only when the user asks and the publisher offers it through normal authorized access; no bulk downloads.
5. For each paper keep bibliographic verification and content relevance apart. Record URL, access time, the Aside session ID if there is one, the evidence read (`metadata_only`, `abstract`, `full_text`), discrepancies and the reason for relevance. Abstract-based judgements are provisional.
6. If Aside is not available, say so. Results found another way are provisional; never claim Aside verification happened.

Web results stay separate from DB evidence. Adding a paper to the DB is a separate request: the user places the PDF in `inbox/` and the `llm-wiki-ops` workflow runs in the DB folder.

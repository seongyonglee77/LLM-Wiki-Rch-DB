"""Write one source- and citation-grounded deep summary card.

This command deliberately does not call an LLM or invent a summary. An agent
prepares one evidence JSON file after reading the sanitized parsed source.
Page locators are optional: when the parsed source has no reliable page map,
the claim is marked source-text-verified and the page cell is left blank.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from llm_wiki_common import add_root_arg, read_yaml_md, slugify, write_yaml_md
from filename_normalizer import valid_filename_keywords
from rekey_record import rekey_record
from synthesis_map import related_metadata, render_links
from verify_metadata import normalize_doi, save_report, validate_publisher_check, verification_result

REQUIRED_EVIDENCE_SECTIONS = ("Theory & Literature Review", "Findings", "Discussion")
MIN_MAJOR_CLAIMS = 3
REQUIRED_DETAIL_FIELDS = (
    "gaps_and_research_questions",
    "theoretical_framework",
    "method_context",
    "method_participants",
    "method_data_sources",
    "method_procedure",
    "method_analysis_methods",
    "key_claims",
    "conclusion",
    "unique_contributions",
    "future_work",
    "literature_use",
    "citation_notes",
)
# Deep Summary is quotation-based: each of these needs a verified direct quotation,
# or a stated reason why the source offers none.
QUOTED_DETAIL_FIELDS = (
    "gaps_and_research_questions",
    "theoretical_framework",
    "methodology",
    "limitations",
    "conclusion",
)
MAX_CRITICAL_NOTES = 5
PAGE_MARKER = re.compile(r"<!--\s*page:\s*(\d+)\s*-->", re.I)


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def source_pages(source_body: str) -> dict[int, str]:
    matches = list(PAGE_MARKER.finditer(source_body))
    return {
        int(match.group(1)): source_body[match.end() : matches[index + 1].start() if index + 1 < len(matches) else len(source_body)]
        for index, match in enumerate(matches)
    }


def require_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def require_detail(value: Any, label: str) -> str:
    """Accept prose or a concise list while keeping the rendered card readable."""
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, list) and value and all(isinstance(item, str) and item.strip() for item in value):
        return "\n".join(f"- {item.strip()}" for item in value)
    raise ValueError(f"{label} must be a non-empty string or list of strings")


def canonical_heading(heading: str) -> str:
    normalized = re.sub(r"\s+", " ", heading).strip().casefold()
    if normalized in {"results", "findings/results", "findings & results", "findings and results"}:
        return "Findings"
    if normalized in {"discussion & implications", "discussion/conclusion", "discussion and conclusion"}:
        return "Discussion"
    return heading.strip()


def validate_quote(item: Any, label: str, source_body: str, pages: dict[int, str]) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError(f"{label} must be an object with quote, page and verification")
    quote = require_string(item.get("quote"), f"quote in {label}")
    page, verification = item.get("page"), item.get("verification")
    if page in (None, ""):
        page = None
    elif not isinstance(page, int) or page < 1:
        raise ValueError(f"{label} must have a positive integer page or a blank page")
    if verification not in {"source_page", "source_text"}:
        raise ValueError(f"{label} verification must be source_page or source_text")
    if verification == "source_text" and page is not None:
        raise ValueError(f"{label} with source_text verification must leave page blank")
    if normalise(quote) not in normalise(source_body):
        raise ValueError(f"Quote in {label} was not found in the parsed source")
    if verification == "source_page":
        if page is None:
            raise ValueError(f"{label} with source_page verification must declare a page")
        if page not in pages:
            raise ValueError(f"{label} declares source page {page}, but that page is unavailable")
        if normalise(quote) not in normalise(pages[page]):
            raise ValueError(f"Quote in {label} was not found on source page {page}")
    return {"quote": quote, "page": page, "verification": verification}


def validate_detail_quotes(evidence: dict[str, Any], source_body: str) -> dict[str, dict[str, Any]]:
    provided = evidence.get("detail_quotes")
    if not isinstance(provided, dict):
        raise ValueError(f"detail_quotes is required for: {', '.join(QUOTED_DETAIL_FIELDS)}")
    pages = source_pages(source_body)
    result: dict[str, dict[str, Any]] = {}
    for field in QUOTED_DETAIL_FIELDS:
        value = provided.get(field)
        if isinstance(value, list) and value:
            quotes = [validate_quote(item, f"detail_quotes.{field}", source_body, pages) for item in value]
            result[field] = {"quotes": quotes, "reason": ""}
        elif isinstance(value, dict) and str(value.get("no_quote_reason", "")).strip():
            result[field] = {"quotes": [], "reason": str(value["no_quote_reason"]).strip()}
        else:
            raise ValueError(
                f"detail_quotes.{field} needs a direct quotation list, or {{\"no_quote_reason\": \"...\"}} "
                "when the source offers no quotable passage"
            )
    return result


def validate_critical_notes(value: Any) -> list[str]:
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= MAX_CRITICAL_NOTES
        or not all(isinstance(item, str) and item.strip() for item in value)
    ):
        raise ValueError(
            f"critical_notes must be a list of 1-{MAX_CRITICAL_NOTES} short strings "
            "(what the paper cannot be cited for, and the main caveats)"
        )
    return [item.strip() for item in value]


def render_quotes(entry: dict[str, Any]) -> str:
    if not entry["quotes"]:
        return f"- No direct quotation: {entry['reason']}"
    lines = []
    for item in entry["quotes"]:
        locator = f"p. {item['page']}; source_page-verified" if item["page"] is not None else "page unavailable; source-text-verified"
        lines.append(f"- Evidence: \"{item['quote']}\" ({locator})")
    return "\n".join(lines)


def validate_claim(claim: dict[str, Any], source_body: str, pages: dict[int, str]) -> dict[str, Any]:
    if not isinstance(claim, dict):
        raise ValueError("Each claim must be an object")
    text = require_string(claim.get("claim"), "claim")
    quote = require_string(claim.get("quote"), "quote")
    interpretation = require_string(claim.get("interpretation"), f"interpretation for claim '{text}'")
    why_it_matters = require_string(claim.get("why_it_matters"), f"why_it_matters for claim '{text}'")
    page, verification = claim.get("page"), claim.get("verification")
    if page in (None, ""):
        page = None
    elif not isinstance(page, int) or page < 1:
        raise ValueError(f"Claim '{text}' must have a positive integer page or a blank page")
    if verification not in {"source_page", "source_text"}:
        raise ValueError(f"Claim '{text}' verification must be source_page or source_text")
    if verification == "source_text" and page is not None:
        raise ValueError(f"Claim '{text}' with source_text verification must leave page blank")
    if normalise(quote) not in normalise(source_body):
        raise ValueError(f"Quote for claim '{text}' was not found in the parsed source")
    if verification == "source_page":
        if page is None:
            raise ValueError(f"Claim '{text}' with source_page verification must declare a page")
        if page not in pages:
            raise ValueError(f"Claim '{text}' declares source page {page}, but that page is unavailable")
        if normalise(quote) not in normalise(pages[page]):
            raise ValueError(f"Quote for claim '{text}' was not found on source page {page}")
    return {
        "claim": text,
        "interpretation": interpretation,
        "why_it_matters": why_it_matters,
        "quote": quote,
        "page": page,
        "verification": verification,
    }


def validate_evidence(evidence: dict[str, Any], source_body: str) -> list[dict[str, Any]]:
    depth = evidence.get("summary_depth")
    if not isinstance(depth, dict) or depth.get("level") != "deep":
        raise ValueError("Evidence must declare summary_depth.level: deep")
    sections = evidence.get("sections")
    if not isinstance(sections, list):
        raise ValueError("Evidence must contain a sections list")
    pages, validated, headings = source_pages(source_body), [], set()
    for section in sections:
        if not isinstance(section, dict):
            raise ValueError("Each section must be an object")
        heading = canonical_heading(require_string(section.get("heading") or section.get("name"), "section heading"))
        overview = require_string(section.get("overview"), f"overview for section '{heading}'")
        claims = section.get("claims")
        coverage_note = section.get("coverage_note", "")
        if not isinstance(coverage_note, str):
            raise ValueError(f"Section '{heading}' coverage_note must be a string")
        if not isinstance(claims, list):
            raise ValueError(f"Section '{heading}' claims must be a list")
        if len(claims) < 1 and not coverage_note.strip():
            raise ValueError(f"Section '{heading}' needs an evidence-backed claim or a coverage_note explaining why none is available")
        if heading in REQUIRED_EVIDENCE_SECTIONS and len(claims) < MIN_MAJOR_CLAIMS and not coverage_note.strip():
            raise ValueError(f"Section '{heading}' must contain at least {MIN_MAJOR_CLAIMS} substantive claims")
        headings.add(heading)
        validated.append({"heading": heading, "overview": overview, "coverage_note": coverage_note.strip(), "claims": [validate_claim(item, source_body, pages) for item in claims]})
    missing = [heading for heading in REQUIRED_EVIDENCE_SECTIONS if heading not in headings]
    if missing:
        raise ValueError(f"Evidence is missing required deep-summary sections: {', '.join(missing)}")
    return validated


def render_section(section: dict[str, Any]) -> str:
    lines = [f"## {section['heading']}", "", section["overview"], ""]
    if section.get("coverage_note"):
        lines += [f"Coverage note: {section['coverage_note']}", ""]
    for item in section["claims"]:
        locator = f"p. {item['page']}; source_page-verified" if item["page"] is not None else "page unavailable; source-text-verified"
        lines += [
            f"- Claim: {item['claim']}",
            f"  - Interpretation: {item['interpretation']}",
            f"  - Evidence: \"{item['quote']}\" ({locator})",
            f"  - Why it matters: {item['why_it_matters']}",
            "",
        ]
    return "\n".join(lines).rstrip()


def build_body(
    root: Path,
    data: dict[str, Any],
    evidence: dict[str, Any],
    sections: list[dict[str, Any]],
    quoted: dict[str, dict[str, Any]],
    notes: list[str],
    coverage: str,
) -> str:
    keywords = evidence.get("keywords", [])
    if not isinstance(keywords, list):
        raise ValueError("keywords must be a list")
    purpose = require_string(evidence.get("purpose"), "purpose")
    one_sentence = require_string(evidence.get("one_sentence"), "one_sentence")
    limitations = require_string(evidence.get("limitations"), "limitations")
    relevance = require_string(evidence.get("relevance"), "relevance")
    detail_fields = {
        field: require_detail(evidence.get(field), field)
        for field in REQUIRED_DETAIL_FIELDS
    }
    evidence_for = {field: render_quotes(entry) for field, entry in quoted.items()}
    critical = "\n".join(f"- {note}" for note in notes)
    claims = lambda heading: " ".join(item["claim"] for section in sections if section["heading"] == heading for item in section["claims"])
    return f'''# Quick Card

## Bibliographic Metadata

- Authors: {"; ".join(data.get("authors", []))}
- Year: {data.get("year", "")}
- Design: {data.get("research_design", "")}
- Source coverage: {coverage}

## One-sentence Summary

{one_sentence}

## Keywords

{"; ".join(str(item) for item in keywords)}

# Structured Summary

## Purpose

{purpose}

## Background (Theory & Literature Review)

{next((section['overview'] for section in sections if section['heading'] == 'Theory & Literature Review'), 'Not applicable: the source does not provide a literature-review or background section.')}

## Method

{detail_fields['method_context']}

## Findings

{claims("Findings")}

## Discussion & Conclusion

{claims("Discussion")}

{detail_fields['conclusion']}

# Deep Summary

## Research Problem and Purpose

{purpose}

## Gaps & Research Questions

{detail_fields['gaps_and_research_questions']}

{evidence_for['gaps_and_research_questions']}

## Theoretical Framework

{detail_fields['theoretical_framework']}

{evidence_for['theoretical_framework']}

## Methodology

### Context

{detail_fields['method_context']}

### Participants

{detail_fields['method_participants']}

### Data Sources

{detail_fields['method_data_sources']}

### Procedure

{detail_fields['method_procedure']}

### Analysis Methods

{detail_fields['method_analysis_methods']}

### Method Evidence

{evidence_for['methodology']}

{"\n\n".join(render_section(section) for section in sections)}

## Unique Contributions

{detail_fields['unique_contributions']}

## Key Claims

{detail_fields['key_claims']}

## Limitations

{limitations}

{evidence_for['limitations']}

## Conclusion

{detail_fields['conclusion']}

{evidence_for['conclusion']}

## Critical Notes

> The reader's assessment, not the authors' claims. Do not cite this section as the paper.

{critical}

## Relevance to My Study

{relevance}

## Future Work

{detail_fields['future_work']}

## Possible Use in Literature Review

{detail_fields['literature_use']}

## Citation Notes

{detail_fields['citation_notes']}

Every substantive claim above is linked to an exact quotation checked against the parsed source. `source_page` denotes a parsed-source page marker; `source_text` denotes an exact source-text match where no reliable page locator was available. PDF re-reading is not part of summary verification; page-level checking is left for manual review.

## Related Synthesis Pages

{render_links(root, data['stem'], '../wiki/') or '- No synthesis mapping is defined for this record.'}

## Related Links

- Source: [[../sources/{data['stem']}|parsed source]]
- Wiki: [[../wiki/{data['stem']}|synthesis node]]
'''


def migrate_card_schema(data: dict[str, Any]) -> dict[str, Any]:
    summary = data.pop("summary", None) or {}
    summary.setdefault("level", data.pop("summary_level", "deep"))
    summary.setdefault("status", data.pop("status", "unsummarized"))
    summary.setdefault("structure_policy", data.pop("structure_policy", "source_structure"))
    data["summary"] = summary
    for obsolete in ("paper_id", "file_name", "topics", "projects", "review_log"):
        data.pop(obsolete, None)
    return data


def build_summary_card(root: Path, source: Path, evidence: dict[str, Any]) -> Path:
    source_meta, source_body = read_yaml_md(source)
    stem, record_id = source_meta.get("stem") or source.stem, source_meta.get("record_id") or f"paper:{source.stem}"
    if evidence.get("record_id") and evidence["record_id"] != record_id:
        raise ValueError("evidence record_id does not match the source record_id")
    sections = validate_evidence(evidence, source_body)
    quoted = validate_detail_quotes(evidence, source_body)
    critical_notes = validate_critical_notes(evidence.get("critical_notes"))
    coverage = require_string(evidence.get("source_coverage"), "source_coverage")
    # Surface a missing publisher handoff directly before filename checks can
    # mask it; no summary write or rekey may happen without publisher evidence.
    publisher_check = validate_publisher_check(evidence.get("publisher_verification"), evidence)
    final_title = require_string(evidence.get("title"), "title")
    final_design = require_string(evidence.get("research_design"), "research_design")
    final_authors = evidence.get("authors", [])
    if not isinstance(final_authors, list) or not final_authors:
        raise ValueError("authors must be a non-empty list")
    if any(not str(author).strip() or str(author).strip().casefold().replace(".", "") in {"et al", "unknown", "last name first name"} for author in final_authors):
        raise ValueError("authors must list every author by name; et al. and placeholders cannot finalize an ingest")
    if not re.fullmatch(r"(?:19|20)\d{2}", str(evidence.get("year", "")).strip()):
        raise ValueError("year must be a four-digit publication year before filename finalization")
    if not valid_filename_keywords(final_title, evidence.get("filename_keywords")):
        raise ValueError("filename_keywords must contain 2-3 distinctive terms from across the full title")
    if not isinstance(evidence.get("keywords", []), list):
        raise ValueError("keywords must be a list")
    for field in ("purpose", "one_sentence", "limitations", "relevance"):
        require_string(evidence.get(field), field)
    for field in REQUIRED_DETAIL_FIELDS:
        require_detail(evidence.get(field), field)
    old_card = root / "cards" / f"{stem}.md"
    if old_card.exists() and read_yaml_md(old_card)[0].get("metadata_status") == "locked":
        raise PermissionError(f"Cannot rewrite locked record: {record_id}")
    # Validate the browser handoff before any rekey or card write. Scripts do
    # not launch an LLM: the active agent uses a browser or optional Aside.
    metadata_check = verification_result(evidence, publisher_check, root=root)
    metadata_check["source_hash"] = source_meta.get("source_hash", "")
    # The finalized summary metadata becomes the final identity of the record.
    # Rekey before writing the canonical card so all downstream rebuilds use
    # the same stem for PDF, source, card, wiki, and generated indexes.
    source, stem, record_id = rekey_record(root, source, evidence)
    source_meta, source_body = read_yaml_md(source)
    card_path = root / "cards" / f"{stem}.md"
    data, _ = read_yaml_md(card_path if card_path.exists() else root / "templates" / "template-paper-summary.md")
    data = migrate_card_schema(data)
    data.update({"record_id": record_id, "stem": stem, "title": final_title, "authors": final_authors, "year": str(evidence.get("year", "")), "research_design": final_design, "citation_key": evidence.get("citation_key") or slugify(f"{final_authors[0]} {evidence.get('year', '')}"), "tags": evidence.get("keywords", [])})
    data["filename_status"] = source_meta.get("filename_status", {
        "state": "canonical", "policy": "descriptive-v2", "keywords": evidence["filename_keywords"]
    })
    data["filename_status"] = {"state": "canonical", "policy": "descriptive-v2", "keywords": evidence["filename_keywords"]}
    if "doi" in evidence:
        data["doi"] = normalize_doi(evidence["doi"])
        data["url"] = "https://doi.org/" + data["doi"] if data["doi"] else publisher_check["url"]
    citation_info = data.setdefault("citation_info", {})
    for field in ("source_type", "source_title", "volume", "issue", "pages", "article_number", "publisher", "editors"):
        if field in evidence and evidence[field] is not None:
            citation_info[field] = evidence[field]
    data.setdefault("provenance", {}).update({"source_path": str(source.relative_to(root))})
    if publisher_check["status"] == "verified":
        data["publication_stage"] = publisher_check["publication_stage"]
    if metadata_check["crossref"]["status"] == "match":
        data["publication_dates"] = metadata_check["crossref"].get("metadata", {}).get("publication_dates", {})
    report = save_report(root, record_id, metadata_check)
    data["metadata_verification"] = {"status": metadata_check["status"], "checked_at": metadata_check["checked_at"], "report": report, "metadata_digest": metadata_check["metadata_digest"]}
    data["metadata_authority"] = "publisher_page" if publisher_check["status"] == "verified" else "publisher_pdf"
    data["provenance"].update({"metadata_checked_at": metadata_check["checked_at"], "metadata_sources": [url for url in (metadata_check["crossref"].get("url"), publisher_check.get("url")) if url]})
    data["summary"].update({"level": "deep", "status": "summarized", "structure_policy": "source_structure", "source_coverage": coverage})
    data["related"] = related_metadata(root, stem)
    every_quote = [item for section in sections for item in section["claims"]]
    every_quote += [item for entry in quoted.values() for item in entry["quotes"]]
    quote_status = "partial" if any(item["verification"] == "source_text" for item in every_quote) else "verified"
    data["verification"] = {"summary_verified": False, "quote_verification_status": quote_status, "quote_verification_pass_rate": 1.0, "claim_verification_pass_rate": 1.0, "requires_human_review": True, "verified_at": ""}
    write_yaml_md(card_path, data, build_body(root, data, evidence, sections, quoted, critical_notes, coverage))
    return card_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Write one source- and citation-grounded deep summary card.")
    add_root_arg(parser)
    parser.add_argument("source", help="Path to sources/{stem}.md")
    parser.add_argument("--evidence", required=True, help="Per-paper evidence JSON")
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    if not isinstance(evidence, dict):
        raise SystemExit("Evidence JSON must be an object")
    card = build_summary_card(root, Path(args.source).resolve(), evidence)
    # Finalize deterministic outputs after the LLM-authored evidence has been
    # validated and the canonical stem/record_id is known. This also refreshes
    # wiki-site after summary finalization (the initial parse only had a
    # provisional record). Synthesis links may be refined separately; run
    # rebuild_all again after those judgments are written.
    from build_indexes import build_indexes
    from build_registry import build_registry
    from export_refs_bib import export_refs
    from qc_report import qc_report
    from rebuild_all import rebuild_all

    data, _body = read_yaml_md(card)
    record_id = str(data["record_id"])
    build_registry(root)
    build_indexes(root)
    export_refs(root, {record_id})
    rebuild_all(root, str(data["stem"]))
    qc_report(root)
    print(card.relative_to(root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

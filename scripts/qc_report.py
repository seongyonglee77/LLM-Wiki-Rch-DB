from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from llm_wiki_common import add_root_arg, iter_cards, load_registry, read_yaml_md, utc_now
from filename_normalizer import canonical_stem_from_metadata, valid_filename_keywords
from synthesis_map import synthesis_links_for
from verify_metadata import metadata_digest


def qc_report(root: Path) -> dict:
    rows = load_registry(root)
    config_path = root / "km-config.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    except json.JSONDecodeError:
        config = {}
    public_summary_only = config.get("publication_profile") == "public-summary-only"
    issues = []
    stems = {}
    dois = {}
    for row in rows:
        rid = row.get("record_id")
        stem = row.get("stem")
        doi = row.get("doi")
        stems.setdefault(stem, []).append(rid)
        if doi:
            dois.setdefault(str(doi).lower(), []).append(rid)
        for label, rel in row.get("paths", {}).items():
            if public_summary_only and label == "pdf":
                continue
            if rel and not (root / rel).exists():
                issues.append({"record_id": rid, "type": "missing_layer", "path_type": label, "path": rel})
    for stem, ids in stems.items():
        if stem and len(ids) > 1:
            issues.append({"type": "duplicate_stem", "stem": stem, "record_ids": ids})
    for doi, ids in dois.items():
        if len(ids) > 1:
            issues.append({"type": "duplicate_doi", "doi": doi, "record_ids": ids})
    for card in iter_cards(root):
        data, body = read_yaml_md(card)
        rid = data.get("record_id", f"paper:{card.stem}")
        filename_status = data.get("filename_status") or {}
        if filename_status.get("state") != "canonical" or filename_status.get("policy") != "descriptive-v2":
            issues.append({"record_id": rid, "type": "filename_not_finalized", "state": filename_status.get("state")})
        authors = data.get("authors")
        if not data.get("title") or not data.get("year") or not isinstance(authors, list) or not authors:
            issues.append({"record_id": rid, "type": "canonical_metadata_incomplete"})
        elif any(not str(name).strip() or str(name).strip().casefold().replace(".", "") in {"et al", "unknown", "last name first name"} for name in authors):
            issues.append({"record_id": rid, "type": "canonical_authors_incomplete", "authors": authors})
        elif filename_status.get("state") == "canonical":
            if not valid_filename_keywords(data["title"], filename_status.get("keywords")):
                issues.append({"record_id": rid, "type": "filename_keywords_invalid", "keywords": filename_status.get("keywords")})
            expected = canonical_stem_from_metadata(data["title"], authors, data["year"], card.stem, filename_status.get("keywords"))
            if card.stem != expected:
                issues.append({"record_id": rid, "type": "filename_metadata_mismatch", "actual": card.stem, "expected": expected})
        if rid != f"paper:{card.stem}" or data.get("stem", card.stem) != card.stem:
            issues.append({"record_id": rid, "type": "filename_record_id_mismatch", "stem": card.stem})
        provenance = data.get("provenance") or {}
        source_rel = provenance.get("source_path")
        pdf_rel = provenance.get("pdf_path")
        required_layers = [("source", source_rel), ("wiki", f"wiki/{card.stem}.md")]
        if pdf_rel:
            required_layers.append(("pdf", pdf_rel))
        elif not public_summary_only:
            issues.append({"record_id": rid, "type": "filename_layer_mismatch", "layer": "pdf", "path": pdf_rel})
        for layer, rel in required_layers:
            path = root / str(rel) if rel else None
            optional_absent_pdf = public_summary_only and layer == "pdf" and (path is None or not path.exists())
            if not optional_absent_pdf and (path is None or not path.is_file() or path.stem != card.stem):
                issues.append({"record_id": rid, "type": "filename_layer_mismatch", "layer": layer, "path": rel})
        if source_rel and (root / str(source_rel)).is_file():
            source_data, _ = read_yaml_md(root / str(source_rel))
            mismatches = [field for field in ("title", "authors", "year", "doi") if str(source_data.get(field) or "") != str(data.get(field) or "")]
            if source_data.get("record_id") != rid or source_data.get("stem") != card.stem or mismatches:
                issues.append({"record_id": rid, "type": "source_card_metadata_mismatch", "fields": mismatches})
        metadata_check = data.get("metadata_verification") or {}
        if not metadata_check:
            issues.append({"record_id": rid, "type": "metadata_verification_missing"})
        else:
            if metadata_check.get("status") != "verified":
                issues.append({"record_id": rid, "type": "metadata_verification_pending", "status": metadata_check.get("status")})
            elif metadata_check.get("metadata_digest") != metadata_digest(data):
                issues.append({"record_id": rid, "type": "metadata_verification_stale", "message": "Bibliographic fields changed after verification."})
            report_path = root / str(metadata_check.get("report") or "__missing_metadata_report__")
            if not report_path.is_file():
                issues.append({"record_id": rid, "type": "metadata_report_missing"})
        summary = data.get("summary", {}) or {}
        status = summary.get("status", data.get("status", "unsummarized"))
        if status != "summarized":
            continue
        mapped_links = synthesis_links_for(root, card.stem)
        if not any(item["category"] in {"overviews", "concepts"} for item in mapped_links):
            issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "synthesis_orphan", "message": "A summarized paper must link to at least one overview or concept page."})
        for item in mapped_links:
            synthesis_page = root / "wiki" / f"{item['path']}.md"
            if synthesis_page.exists():
                synthesis_text = synthesis_page.read_text(encoding="utf-8")
                if not re.search(rf"\[\[\.\./{re.escape(card.stem)}(?:\||\]\])", synthesis_text):
                    issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "missing_reverse_synthesis_link", "target": item["path"]})
        required = ("# Deep Summary", "## Theory & Literature Review", "## Findings", "## Discussion")
        missing = [section for section in required if section not in body]
        citation_pattern = r"\((?:p\.\s*\d+;\s*(?:source_page|pdf)-verified|page unavailable;\s*source-text-verified)\)"
        sparse_sections = []
        for heading in ("Theory & Literature Review", "Findings", "Discussion"):
            section_marker = f"## {heading}"
            if section_marker not in body:
                continue
            section_body = body.rsplit(section_marker, 1)[1].split("\n## ", 1)[0]
            if len(re.findall(citation_pattern, section_body)) < 3 and "Coverage note:" not in section_body:
                sparse_sections.append(heading)
        if missing or sparse_sections:
            issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "summary_evidence_gate", "missing_sections": missing, "sections_without_sufficient_evidence_or_coverage_note": sparse_sections})
        if "## Directly Citable Evidence" in body:
            issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "redundant_direct_evidence_section", "message": "Inline claim evidence is canonical; the legacy duplicate evidence table must be removed."})
        related = data.get("related", {}) or {}
        missing_related = []
        if not isinstance(related.get("wiki"), list) or not related.get("wiki"):
            missing_related.append("wiki")
        if not any(isinstance(related.get(key), list) and related.get(key) for key in ("overviews", "concepts")):
            missing_related.append("overviews_or_concepts")
        if missing_related:
            issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "incomplete_related_metadata", "missing_fields": missing_related})
        if "## Related Synthesis Pages" not in body:
            issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "missing_synthesis_links", "message": "Every summarized card must expose its related synthesis pages."})
        else:
            related_section = body.split("## Related Synthesis Pages", 1)[1].split("## Related Links", 1)[0]
            if not any(f"../wiki/{category}/" in related_section for category in ("overviews", "concepts")):
                issues.append({"record_id": data.get("record_id", f"paper:{card.stem}"), "type": "incomplete_synthesis_links", "missing_categories": ["overviews_or_concepts"]})
    markdown_files = list(root.rglob("*.md"))
    targets = {p.resolve().with_suffix("") for p in markdown_files}
    for page in markdown_files:
        text = page.read_text(encoding="utf-8")
        if page.parent.name in {"concepts", "overviews", "projects", "questions"} and page.name != "index.md" and len(text.strip()) < 150:
            issues.append({"type": "empty_synthesis_page", "path": str(page.relative_to(root))})
        for target in re.findall(r"\[\[([^\]|#]+)", text):
            resolved = (page.parent / target).resolve()
            if resolved not in targets:
                issues.append({"type": "broken_wikilink", "path": str(page.relative_to(root)), "target": target})
    report = {"generated_at": utc_now(), "record_count": len(rows), "issue_count": len(issues), "issues": issues}
    (root / "qc").mkdir(exist_ok=True)
    (root / "qc" / "qc_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# QC Report", "", f"- Generated at: `{report['generated_at']}`", f"- Records: `{len(rows)}`", f"- Issues: `{len(issues)}`", ""]
    for issue in issues:
        md.append(f"- `{issue.get('type')}`: {json.dumps(issue, ensure_ascii=False)}")
    (root / "qc" / "qc_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    add_root_arg(parser)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    report = qc_report(root)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

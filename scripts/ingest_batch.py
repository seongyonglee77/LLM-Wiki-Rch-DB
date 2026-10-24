from __future__ import annotations

import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path

from build_card import create_or_update_card
from build_html_site import build as build_html_site
from build_indexes import build_indexes
from build_registry import build_registry
from build_wiki import build_wiki
from export_refs_bib import export_refs
from filename_normalizer import canonicalize_paths, extract_header_metadata
from llm_wiki_common import add_root_arg, file_sha256, load_registry, read_yaml_md, utc_now, write_yaml_md
from parse_pdf import parse_pdf
from qc_report import qc_report
from verify_metadata import save_report, verification_result


def known_hashes(root: Path) -> set[str]:
    hashes = set()
    for row in load_registry(root):
        h = row.get("provenance", {}).get("source_hash")
        if h:
            hashes.add(h)
    return hashes


def normalized_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def normalized_doi(value: str) -> str:
    match = re.search(r"10\.\d{4,9}/[^\s<>\]\[\"']+", value.casefold())
    return match.group(0).rstrip(".,;:)'") if match else ""


def summarized_records(root: Path) -> list[dict]:
    records = []
    for card_path in sorted((root / "cards").glob("*.md")):
        data, _ = read_yaml_md(card_path)
        status = (data.get("summary") or {}).get("status", data.get("status", "unsummarized"))
        if status != "summarized":
            continue
        title = str(data.get("title", "")).strip()
        records.append({
            "record_id": data.get("record_id", f"paper:{card_path.stem}"),
            "stem": card_path.stem,
            "title": title,
            "normalized_title": normalized_text(title),
            "doi": normalized_doi(str(data.get("doi", ""))),
        })
    return records


def summarized_duplicate(pdf: Path, source_body: str, records: list[dict]) -> dict | None:
    """Only suppress high-confidence identity matches to an already summarized record."""
    header = source_body[:12000]
    candidate_text = normalized_text(header)
    candidate_dois = {normalized_doi(match.group(0)) for match in re.finditer(r"10\.\d{4,9}/[^\s<>\]\[\"']+", header.casefold())}
    for record in records:
        if record["doi"] and record["doi"] in candidate_dois:
            return {**record, "match": "doi_in_parsed_header"}
        title = record["normalized_title"]
        if len(title) >= 18 and title in candidate_text:
            return {**record, "match": "exact_title_in_parsed_text"}
    return None


def ingest_one(root: Path, pdf: Path, hashes: set[str], summarized: list[dict]) -> dict:
    staging = None
    try:
        h = file_sha256(pdf)
        if h in hashes:
            return {"file": str(pdf), "status": "duplicate", "reason": "source_hash already exists"}
        staging = tempfile.TemporaryDirectory(prefix=".ingest-stage-", dir=root)
        manifest = parse_pdf(pdf, root, out_dir=Path(staging.name), write_manifest=False)
        provisional_stem = manifest["stem"]
        source_path = root / manifest["source_path"]
        source_meta, source_body = read_yaml_md(source_path)
        duplicate = summarized_duplicate(pdf, source_body, summarized)
        if duplicate:
            staging.cleanup()
            staging = None
            return {
                "file": str(pdf),
                "status": "duplicate_summarized",
                "reason": duplicate["match"],
                "existing_record_id": duplicate["record_id"],
                "existing_title": duplicate["title"],
            }
        # Parse first, then normalize from the extracted first-page metadata. This
        # avoids a second full-document LLM read and gives all downstream layers
        # one canonical YYYY_Author_ShortTitle stem.
        stem, staged_source = canonicalize_paths(root, provisional_stem, source_path, source_body)
        target_pdf = root / "papers" / f"{stem}.pdf"
        if target_pdf.exists() and file_sha256(target_pdf) != h:
            return {"file": str(pdf), "status": "failure", "reason": f"target PDF already exists: {target_pdf.name}"}
        source_path = root / "sources" / f"{stem}.md"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        staged_source.replace(source_path)
        staging.cleanup()
        staging = None
        source_meta.update({"stem": stem, "record_id": f"paper:{stem}", "pdf_path": str(target_pdf.relative_to(root)), "source_path": str(source_path.relative_to(root))})
        write_yaml_md(source_path, source_meta, source_body)
        shutil.move(str(pdf), str(target_pdf))
        manifest.update({"provisional_stem": provisional_stem, "stem": stem, "record_id": f"paper:{stem}", "pdf_path": str(target_pdf.relative_to(root)), "source_path": str(source_path.relative_to(root))})
        (root / "logs" / f"parse-{stem}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        card = create_or_update_card(root, source_path)
        # Admission is not a complete ingest. Every new PDF gets a real Crossref
        # request; the active agent then checks the publisher in a browser.
        metadata_check = verification_result(extract_header_metadata(source_body), root=root)
        metadata_check["source_hash"] = h
        audit_path = save_report(root, f"paper:{stem}", metadata_check)
        card_data, card_body = read_yaml_md(card)
        card_data["metadata_verification"] = {"status": metadata_check["status"], "report": audit_path}
        write_yaml_md(card, card_data, card_body)
        wiki = build_wiki(root, card)
        rows = build_registry(root)
        record_id = next((row["record_id"] for row in rows if row.get("stem") == stem), f"paper:{stem}")
        build_indexes(root)
        export_refs(root, {record_id})
        qc_report(root)
        build_html_site(root, root / "wiki-site")
        hashes.add(h)
        return {"file": str(target_pdf), "status": "needs_review", "parse_status": "success", "record_id": record_id, "stem": stem, "card": str(card.relative_to(root)), "wiki": str(wiki.relative_to(root)), "metadata_report": audit_path, "crossref_status": metadata_check["crossref"]["status"], "next_step": "Inspect the actual publisher page in a browser (optional aside-browser); include publisher_verification in summary evidence before fill_summary_cards.py."}
    except Exception as exc:
        if staging is not None:
            staging.cleanup()
        return {"file": str(pdf), "status": "failure", "reason": str(exc)}


def ingest_batch(root: Path) -> list[dict]:
    inbox = root / "inbox"
    pdfs = sorted(inbox.glob("*.pdf"))
    hashes = known_hashes(root)
    summarized = summarized_records(root)
    results = [ingest_one(root, pdf, hashes, summarized) for pdf in pdfs]
    if not pdfs:
        build_registry(root)
        build_indexes(root)
        export_refs(root)
        qc_report(root)
        build_html_site(root, root / "wiki-site")
    log = {"generated_at": utc_now(), "results": results}
    (root / "logs" / f"ingest-{utc_now().replace(':', '').replace('+', 'Z')}.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    add_root_arg(parser)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    results = ingest_batch(root)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 1 if any(r["status"] == "failure" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())

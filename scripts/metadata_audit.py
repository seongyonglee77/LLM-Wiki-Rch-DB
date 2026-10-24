from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from llm_wiki_common import add_root_arg, iter_cards, read_yaml_md, utc_now
from verify_metadata import save_report, verification_result


def audit(root: Path, include_locked: bool = False, record_ids: set[str] | None = None) -> dict:
    records = []
    cards = [(card, read_yaml_md(card)[0]) for card in iter_cards(root)]
    known_ids = {data.get("record_id", f"paper:{card.stem}") for card, data in cards}
    if record_ids is not None and record_ids - known_ids:
        raise ValueError(f"Unknown record IDs: {sorted(record_ids - known_ids)}")
    for card, data in cards:
        record_id = data.get("record_id", f"paper:{card.stem}")
        if record_ids is not None and record_id not in record_ids:
            continue
        status = data.get("metadata_status", "open")
        if status == "locked" and not include_locked:
            continue
        result = verification_result(data, root=root)
        report = save_report(root, record_id, result)
        records.append(
            {
                "record_id": record_id,
                "stem": data.get("stem", card.stem),
                "metadata_status": status,
                "classification": result["crossref"]["status"],
                "report": report,
                "recommendation": "Inspect the actual publisher page in a browser (optional aside-browser) and resolve recorded differences; audit does not change card metadata.",
                "card_changed": False,
                "refs_changed": False,
            }
        )
    result = {"generated_at": utc_now(), "include_locked": include_locked, "records": records}
    # Keep each run separate so paper-scoped audits preserve other QC evidence.
    audit_dir = root / "qc" / "metadata-audits"
    audit_dir.mkdir(parents=True, exist_ok=True)
    prefix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    (audit_dir / f"{prefix}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Metadata Audit", "", f"- Generated at: `{result['generated_at']}`", f"- Include locked: `{include_locked}`", ""]
    for item in records:
        lines.append(f"- `{item['record_id']}` - `{item['metadata_status']}` - `{item['classification']}`")
    (audit_dir / f"{prefix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    add_root_arg(parser)
    parser.add_argument("--include-locked", action="store_true")
    parser.add_argument("--record-id", action="append", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    print(json.dumps(audit(root, args.include_locked, set(args.record_id) if args.record_id else None), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


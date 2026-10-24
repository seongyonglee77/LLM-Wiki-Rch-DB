import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import metadata_audit
import qc_report
from llm_wiki_common import write_yaml_md


class PublicMetadataProfileTests(unittest.TestCase):
    def test_locked_records_skip_network_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = root / "cards" / "synthetic.md"
            write_yaml_md(card, {"record_id": "paper:synthetic", "metadata_status": "locked"}, "Synthetic fixture")
            original = card.read_bytes()
            with patch("verify_metadata.check_crossref") as request:
                result = metadata_audit.audit(root)
            request.assert_not_called()
            self.assertEqual(result["records"], [])
            self.assertEqual(card.read_bytes(), original)

    def test_explicit_locked_drift_audit_reports_without_editing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = root / "cards" / "synthetic.md"
            write_yaml_md(card, {"record_id": "paper:synthetic", "metadata_status": "locked"}, "Synthetic fixture")
            original = card.read_bytes()
            with patch("verify_metadata.check_crossref", return_value={"status": "conflict"}) as request:
                result = metadata_audit.audit(root, include_locked=True, record_ids={"paper:synthetic"})
            request.assert_called_once()
            self.assertEqual(result["records"][0]["classification"], "conflict")
            self.assertFalse(result["records"][0]["card_changed"])
            self.assertEqual(card.read_bytes(), original)

    def test_public_profile_only_exempts_pdf_layer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "registry").mkdir()
            card = root / "cards" / "synthetic.md"
            write_yaml_md(card, {"summary": {"status": "unsummarized"}}, "Synthetic fixture")
            (root / "km-config.json").write_text(json.dumps({"publication_profile": "public-summary-only"}), encoding="utf-8")
            row = {"record_id": "paper:synthetic", "stem": "synthetic", "paths": {"card": "cards/synthetic.md", "source": "sources/synthetic.md", "pdf": "papers/synthetic.pdf"}}
            (root / "registry" / "works.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
            report = qc_report.qc_report(root)
            missing = [item["path_type"] for item in report["issues"] if item["type"] == "missing_layer"]
            self.assertEqual(missing, ["source"])


if __name__ == "__main__":
    unittest.main()

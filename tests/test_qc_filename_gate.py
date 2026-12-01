import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from llm_wiki_common import write_yaml_md  # noqa: E402
from qc_report import qc_report  # noqa: E402


class QCFilenameGateTests(unittest.TestCase):
    def test_unsummarized_provisional_record_is_not_qc_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cards").mkdir()
            (root / "registry").mkdir()
            (root / "km-config.json").write_text(json.dumps({"publication_profile": "public-summary-only"}), encoding="utf-8")
            provisional = "2024_Lee_Chatbot-Study"
            write_yaml_md(
                root / "cards" / f"{provisional}.md",
                {
                    "record_id": f"paper:{provisional}",
                    "stem": provisional,
                    "title": "A chatbot study",
                    "authors": ["Lee, Ada"],
                    "year": "2024",
                    "summary": {"status": "unsummarized"},
                    "filename_status": {"state": "provisional", "policy": "descriptive-v2"},
                },
                "# Card\n",
            )
            report = qc_report(root)
            issue_types = {issue["type"] for issue in report["issues"]}
            self.assertIn("filename_not_finalized", issue_types)
            self.assertIn("metadata_verification_missing", issue_types)
            self.assertNotIn("missing_layer", issue_types)


if __name__ == "__main__":
    unittest.main()

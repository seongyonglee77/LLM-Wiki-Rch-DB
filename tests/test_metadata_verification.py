import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_metadata as vm
from llm_wiki_common import write_yaml_md


def work():
    return {"DOI": "10.1234/test", "title": ["An online article"], "author": [{"family": "Lee", "given": "Ada"}],
            "type": "journal-article", "container-title": ["Example Journal"], "volume": "7", "article-number": "e0123",
            "publisher": "Example Press", "published-online": {"date-parts": [[2025, 12, 1]]},
            "published-print": {"date-parts": [[2026, 2]]}, "published": {"date-parts": [[2026, 2]]}}


def record():
    values = vm.crossref_values(work())
    return {k: v for k, v in values.items() if k not in {"url", "resource", "publication_dates"}}


def browser():
    return {"method": "aside", "status": "verified", "checked_at": vm.utc_now(), "session_id": "synthetic-test-session",
            "url": "https://publisher.example.test/article", "metadata": record(), "publication_stage": "version_of_record",
            "publication_note": "Synthetic publisher states final online citation; no print pagination required.",
            "evidence": "Synthetic test excerpt: volume 7, article e0123.", "notes": "Fixture, not real publisher evidence."}


class MetadataVerificationTests(unittest.TestCase):
    def test_exact_doi_and_full_metadata_match(self):
        with patch.object(vm, "fetch_crossref", return_value=(work(), "https://api.crossref.org/works/10.1234%2Ftest")) as fetch:
            result = vm.check_crossref(record())
        self.assertEqual(result["status"], "match")
        self.assertEqual(fetch.call_args.args[0], "works/10.1234%2Ftest")

    def test_wrong_doi_identity_conflicts_even_when_doi_exists(self):
        wrong = work()
        wrong["title"] = ["An entirely different study"]
        with patch.object(vm, "fetch_crossref", return_value=(wrong, "url")):
            result = vm.check_crossref(record())
        self.assertEqual(result["status"], "conflict")
        self.assertIn("title", [d["field"] for d in result["differences"]])

    def test_missing_local_bibliographic_field_is_not_a_match(self):
        data = record()
        data["volume"] = ""
        with patch.object(vm, "fetch_crossref", return_value=(work(), "url")):
            self.assertEqual(vm.check_crossref(data)["status"], "incomplete")

    def test_timeout_is_explicit_unavailable(self):
        with patch.object(vm, "fetch_crossref", side_effect=TimeoutError("timed out")):
            result = vm.check_crossref(record())
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("timed out", result["reason"])

    def test_ambiguous_title_author_search_never_selects_first_candidate(self):
        data = record()
        data["doi"] = ""
        with patch.object(vm, "fetch_crossref", return_value=({"items": [work(), work()]}, "url")):
            result = vm.check_crossref(data)
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("unique", result["reason"])

    def test_search_candidate_with_different_authors_is_not_accepted(self):
        data = record()
        data["doi"] = ""
        wrong = work()
        wrong["author"] = [{"family": "Kim", "given": "Ada"}]
        with patch.object(vm, "fetch_crossref", return_value=({"items": [wrong]}, "url")):
            self.assertEqual(vm.check_crossref(data)["status"], "unavailable")

    def test_online_final_article_needs_no_issue_or_page_range(self):
        check = vm.validate_publisher_check(browser(), record())
        with patch.object(vm, "check_crossref", return_value={"status": "match"}):
            result = vm.verification_result(record(), check)
        self.assertEqual(result["status"], "verified")
        self.assertNotIn("metadata_status", result)
        self.assertEqual(check["publication_stage"], "version_of_record")

    def test_standard_browser_does_not_require_aside_session_or_install(self):
        check = browser()
        check["method"] = "browser"
        del check["session_id"]
        checked = vm.validate_publisher_check(check, record())
        with patch.object(vm, "check_crossref", return_value={"status": "match"}):
            self.assertEqual(vm.verification_result(record(), checked)["status"], "verified")

    def test_aside_check_still_requires_a_real_session_reference(self):
        check = browser()
        del check["session_id"]
        with self.assertRaisesRegex(ValueError, "session_id"):
            vm.validate_publisher_check(check, record())

    def test_online_first_can_be_verified_without_becoming_locked(self):
        check = browser()
        check["publication_stage"] = "online_first"
        check["publication_note"] = "Awaiting issue assignment per publisher."
        checked = vm.validate_publisher_check(check, record())
        with patch.object(vm, "check_crossref", return_value={"status": "match"}):
            result = vm.verification_result(record(), checked)
        self.assertEqual(result["status"], "verified")
        self.assertNotIn("metadata_status", result)

    def test_wrong_browser_title_cannot_claim_verified(self):
        check = browser()
        check["metadata"]["title"] = "Wrong article"
        checked = vm.validate_publisher_check(check, record())
        with patch.object(vm, "check_crossref", return_value={"status": "match"}):
            result = vm.verification_result(record(), checked)
        self.assertEqual(result["status"], "needs_review")

    def test_browser_missing_or_stale_handoff_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "aside-browser"):
            vm.validate_publisher_check(None, record())
        check = browser()
        check["checked_at"] = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
        with self.assertRaisesRegex(ValueError, "last 7 days"):
            vm.validate_publisher_check(check, record())

    def test_no_article_number_based_stage_inference(self):
        check = browser()
        del check["publication_note"]
        with self.assertRaisesRegex(ValueError, "publication_note"):
            vm.validate_publisher_check(check, record())

    def test_crossref_page_is_not_an_independent_publisher_check(self):
        check = browser()
        check["url"] = "https://api.crossref.org/works/10.1234/test"
        with self.assertRaisesRegex(ValueError, "actual publisher page"):
            vm.validate_publisher_check(check, record())

    def test_online_and_print_dates_are_kept_separately(self):
        data = vm.crossref_values(work())
        self.assertEqual(data["publication_dates"]["published-online"], [[2025, 12, 1]])
        self.assertEqual(data["publication_dates"]["published-print"], [[2026, 2]])
        self.assertEqual(data["year"], "2026")
        self.assertEqual(data["article_number"], "e0123")
        self.assertEqual(data["pages"], "")

    def test_author_order_and_given_initials_matter(self):
        self.assertTrue(vm.same_authors(["Lee, Ada"], ["Lee, A."]))
        self.assertFalse(vm.same_authors(["Lee, Ada"], ["Lee, Bob"]))
        self.assertFalse(vm.same_authors(["Lee, Ada"], ["Lee, Alan"]))
        self.assertFalse(vm.same_authors(["Lee, Ada", "Kim, Bob"], ["Kim, Bob", "Lee, Ada"]))

    def test_distinct_doi_punctuation_is_not_normalized_away(self):
        left, right = record(), record()
        left["doi"], right["doi"] = "10.1234/a-b", "10.1234/ab"
        self.assertIn("doi", [d["field"] for d in vm.compare_metadata(left, right)])

    def test_local_env_overrides_defaults_but_process_env_wins(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text('CROSSREF_BASE_URL="https://crossref.example.test/"\nOPENALEX_BASE_URL=https://openalex.example.test\n', encoding="utf-8")
            with patch.dict(vm.os.environ, {}, clear=True):
                self.assertEqual(vm.endpoint_config(root)["CROSSREF_BASE_URL"], "https://crossref.example.test")
                self.assertEqual(vm.endpoint_config(root)["OPENALEX_BASE_URL"], "https://openalex.example.test")
            with patch.dict(vm.os.environ, {"CROSSREF_BASE_URL": "https://process.example.test"}):
                self.assertEqual(vm.endpoint_config(root)["CROSSREF_BASE_URL"], "https://process.example.test")

    def test_defaults_work_without_env_file(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(vm.os.environ, {}, clear=True):
            self.assertEqual(vm.endpoint_config(Path(directory))["CROSSREF_BASE_URL"], "https://api.crossref.org")
            self.assertEqual(vm.endpoint_config(Path(directory))["OPENALEX_BASE_URL"], "https://api.openalex.org")

    def test_env_does_not_execute_shell_expressions(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(vm.os.environ, {}, clear=True):
            root = Path(directory)
            (root / ".env").write_text('CROSSREF_MAILTO=$(do-not-execute)\n', encoding="utf-8")
            self.assertEqual(vm.endpoint_config(root)["CROSSREF_MAILTO"], "$(do-not-execute)")

    def test_digest_changes_with_article_number(self):
        data = record()
        changed = copy.deepcopy(data)
        changed["article_number"] = "e9999"
        self.assertNotEqual(vm.metadata_digest(data), vm.metadata_digest(changed))

    def test_rate_limit_retries_but_not_404(self):
        with patch.object(vm, "urlopen", side_effect=HTTPError("url", 429, "limit", {}, None)) as request, patch.object(vm.time, "sleep") as sleep:
            with self.assertRaises(HTTPError):
                vm.fetch_crossref("works/test")
        self.assertEqual(request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        with patch.object(vm, "urlopen", side_effect=HTTPError("url", 404, "missing", {}, None)) as request:
            with self.assertRaises(HTTPError):
                vm.fetch_crossref("works/test")
        self.assertEqual(request.call_count, 1)

    def test_audit_is_record_scoped_and_does_not_change_cards(self):
        import metadata_audit
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "cards").mkdir()
            for stem in ("one", "two"):
                write_yaml_md(root / "cards" / f"{stem}.md", {"record_id": f"paper:{stem}", **record()}, "Original")
            before = {p.name: p.read_bytes() for p in (root / "cards").iterdir()}
            with patch.object(vm, "check_crossref", return_value={"status": "match"}):
                result = metadata_audit.audit(root, record_ids={"paper:one"})
            self.assertEqual([r["record_id"] for r in result["records"]], ["paper:one"])
            self.assertEqual(before, {p.name: p.read_bytes() for p in (root / "cards").iterdir()})
            self.assertEqual(len(list((root / "qc" / "metadata").rglob("*.json"))), 1)

    def test_article_number_exports_as_eid_not_pages(self):
        from export_refs_bib import card_to_entry
        data = record()
        data["citation_info"] = {k: data.pop(k) for k in vm.CITATION_FIELDS}
        with tempfile.TemporaryDirectory() as directory:
            card = Path(directory) / "test.md"
            write_yaml_md(card, data, "")
            _rid, _key, entry = card_to_entry(card)
        self.assertIn("eid = {e0123}", entry)
        self.assertNotIn("pages =", entry)

    def test_ingest_always_queries_crossref_and_returns_browser_handoff(self):
        import ingest_batch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ("sources", "papers", "inbox", "logs", "templates", "cards", "wiki"):
                (root / folder).mkdir()
            (root / "templates" / "template-paper-summary.md").write_text((ROOT / "templates" / "template-paper-summary.md").read_text(encoding="utf-8"), encoding="utf-8")
            pdf = root / "inbox" / "test.pdf"
            pdf.write_bytes(b"Synthetic PDF: parser mocked")

            def parsed(pdf, root, out_dir, write_manifest):
                path = out_dir / "test.md"
                write_yaml_md(path, {"stem": "test", "source_hash": "fixture"}, "## An online article\n\nAda Lee\n\nPublished 2026\nDOI: 10.1234/test\n")
                return {"stem": "test", "source_path": str(path.relative_to(root))}

            with patch.object(ingest_batch, "parse_pdf", side_effect=parsed), patch("verify_metadata.check_crossref", return_value={"status": "unavailable", "reason": "network fixture"}) as crossref, patch.object(ingest_batch, "build_wiki", return_value=root / "wiki" / "test.md"), patch.object(ingest_batch, "build_registry", return_value=[]), patch.object(ingest_batch, "build_indexes"), patch.object(ingest_batch, "export_refs"), patch.object(ingest_batch, "qc_report"), patch.object(ingest_batch, "build_html_site"):
                result = ingest_batch.ingest_one(root, pdf, set(), [])
            self.assertEqual(crossref.call_count, 1)
            self.assertEqual(result["status"], "needs_review")
            self.assertEqual(result["parse_status"], "success")
            self.assertEqual(result["crossref_status"], "unavailable")
            self.assertIn("aside-browser", result["next_step"])
            self.assertTrue((root / result["metadata_report"]).is_file())
            self.assertFalse(pdf.exists())


if __name__ == "__main__":
    unittest.main()

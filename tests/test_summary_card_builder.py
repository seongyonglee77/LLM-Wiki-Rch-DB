import importlib.util
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "fill_summary_cards.py"
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("fill_summary_cards", SCRIPT)
summary_builder = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(summary_builder)
from llm_wiki_common import utc_now


class SummaryCardBuilderTests(unittest.TestCase):
    def setUp(self):
        crossref_patch = patch("verify_metadata.check_crossref", return_value={"status": "unavailable", "reason": "Synthetic fixture; no network."})
        crossref_patch.start()
        self.addCleanup(crossref_patch.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ("cards", "sources", "templates"):
            (self.root / name).mkdir()
        (self.root / "templates" / "template-paper-summary.md").write_text(
            (ROOT / "templates" / "template-paper-summary.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (self.root / "sources" / "sample.md").write_text(
            "---\nstem: sample\nrecord_id: paper:sample\n---\n"
            "<!-- page: 1 -->\n## Introduction\nThe review identifies a persistent evidence gap. Prior work focused on access. The authors call for situated evidence.\n"
            "<!-- page: 2 -->\n## Findings\nParticipants reported greater confidence after the intervention. Attendance also increased. Interviews showed stronger transfer.\n"
            "<!-- page: 3 -->\n## Discussion\nTeacher mediation remained essential for responsible use. The authors recommend contextual support. The discussion returns to the evidence gap.\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def evidence(self):
        return {
            "record_id": "paper:sample",
            "title": "A sample intervention study",
            "authors": ["Author, Ada"],
            "year": "2026",
            "filename_keywords": ["Sample", "Intervention"],
            "publisher_verification": {"method": "aside", "status": "unavailable", "url": "https://publisher.example.test/sample", "checked_at": utc_now(), "notes": "Synthetic Aside connection failure fixture; not a real browser claim."},
            "research_design": "empirical",
            "citation_key": "author2026sample",
            "summary_depth": {"level": "deep"},
            "one_sentence": "The study links a targeted intervention to confidence while retaining teacher mediation.",
            "purpose": "To test a citation-grounded summary workflow.",
            "unique_contributions": "It connects confidence, attendance, and transfer in one evidence-backed account.",
            "gaps_and_research_questions": "The authors identify a gap in situated evidence and test whether the intervention addresses it.",
            "theoretical_framework": "Not reported: the source does not identify a named theoretical framework.",
            "method_context": "The study evaluates a citation-grounded summary workflow.",
            "method_participants": "Not reported in this source excerpt.",
            "method_data_sources": "The source reports participant accounts, attendance, and interviews.",
            "method_procedure": "Not reported in this source excerpt.",
            "method_analysis_methods": "Not reported in this source excerpt.",
            "key_claims": "Confidence, attendance, and transfer improved; teacher mediation remained essential.",
            "conclusion": "The authors conclude that the intervention requires contextual support and teacher mediation.",
            "future_work": "Future work should test the intervention in additional contexts.",
            "literature_use": "Use the study to support a discussion of evidence-grounded intervention design.",
            "citation_notes": "All claims use exact parsed-source quotations; page-level review remains required when markers are unavailable.",
            "keywords": ["intervention", "confidence"],
            "sections": [
                {"heading": "Theory & Literature Review", "overview": "The paper situates the intervention in a gap around contextual evidence.", "claims": [
                    {"claim": "The study identifies an evidence gap.", "interpretation": "The gap motivates the study.", "why_it_matters": "It explains why the intervention was tested.", "quote": "The review identifies a persistent evidence gap.", "page": 1, "verification": "source_page"},
                    {"claim": "Prior work focused on access.", "interpretation": "The authors distinguish access from sustained use.", "why_it_matters": "It frames the study's contribution.", "quote": "Prior work focused on access.", "page": 1, "verification": "source_page"},
                    {"claim": "The authors call for situated evidence.", "interpretation": "The study answers that call.", "why_it_matters": "It connects the literature review to the design.", "quote": "The authors call for situated evidence.", "page": 1, "verification": "source_page"},
                ]},
                {"heading": "Findings", "overview": "The intervention affected confidence, attendance, and transfer.", "claims": [
                    {"claim": "Participants reported greater confidence.", "interpretation": "The intervention was associated with confidence gains.", "why_it_matters": "Confidence is a central outcome.", "quote": "Participants reported greater confidence after the intervention.", "page": 2, "verification": "source_page"},
                    {"claim": "Attendance also increased.", "interpretation": "Engagement changed alongside confidence.", "why_it_matters": "It broadens the result beyond self-report.", "quote": "Attendance also increased.", "page": 2, "verification": "source_page"},
                    {"claim": "Interviews showed stronger transfer.", "interpretation": "Participants applied learning beyond the intervention.", "why_it_matters": "Transfer clarifies the practical significance.", "quote": "Interviews showed stronger transfer.", "page": 2, "verification": "source_page"},
                ]},
                {"heading": "Discussion", "overview": "The authors interpret the results as dependent on sustained mediation and context.", "claims": [
                    {"claim": "Teacher mediation remains necessary.", "interpretation": "The intervention is not self-sufficient.", "why_it_matters": "It qualifies the implementation claim.", "quote": "Teacher mediation remained essential for responsible use.", "page": 3, "verification": "source_page"},
                    {"claim": "The authors recommend contextual support.", "interpretation": "Implementation should fit local conditions.", "why_it_matters": "It guides future adoption.", "quote": "The authors recommend contextual support.", "page": 3, "verification": "source_page"},
                    {"claim": "The discussion returns to the evidence gap.", "interpretation": "The results are positioned as a response to the opening problem.", "why_it_matters": "It closes the argumentative sequence.", "quote": "The discussion returns to the evidence gap.", "page": 3, "verification": "source_page"},
                ]},
            ],
            "limitations": "This fixture has no external-validity evidence.",
            "source_coverage": "full fixture, pp. 1-3",
            "critical_notes": ["Cannot support causal claims."],
            "detail_quotes": {
                "gaps_and_research_questions": [{"quote": "The authors call for situated evidence.", "page": 1, "verification": "source_page"}],
                "theoretical_framework": {"no_quote_reason": "The source names no framework."},
                "methodology": [{"quote": "Interviews showed stronger transfer.", "page": 2, "verification": "source_page"}],
                "limitations": {"no_quote_reason": "The source states no limitation."},
                "conclusion": [{"quote": "The authors recommend contextual support.", "page": 3, "verification": "source_page"}],
            },
            "relevance": "Useful for testing citation-grounded cards.",
        }

    def test_builds_deep_summary_only_from_verified_quotes(self):
        result = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", self.evidence())
        data, body = summary_builder.read_yaml_md(result)
        self.assertEqual(data["summary"]["status"], "summarized")
        self.assertNotIn("review_log", data)
        self.assertNotIn("paper_id", data)
        self.assertIn('"Participants reported greater confidence after the intervention." (p. 2; source_page-verified)', body)
        self.assertIn("## Theory & Literature Review", body)
        self.assertIn("## Unique Contributions", body)
        self.assertIn("### Analysis Methods", body)
        self.assertIn("## Gaps & Research Questions", body)
        self.assertIn("## Key Claims", body)
        self.assertNotIn("## Directly Citable Evidence", body)

    def test_deep_summary_requires_quotations_for_core_items(self):
        source = self.root / "sources" / "sample.md"
        before = source.read_bytes()
        cases = []
        for field in summary_builder.QUOTED_DETAIL_FIELDS:
            evidence = self.evidence()
            del evidence["detail_quotes"][field]
            cases.append((evidence, f"detail_quotes.{field}"))
        invented = self.evidence()
        invented["detail_quotes"]["conclusion"] = [{"quote": "Invented sentence.", "page": 3, "verification": "source_page"}]
        cases.append((invented, "was not found in the parsed source"))
        for key, message in (("critical_notes", "critical_notes"), ("source_coverage", "source_coverage")):
            evidence = self.evidence()
            del evidence[key]
            cases.append((evidence, message))
        for evidence, message in cases:
            with self.assertRaisesRegex(ValueError, message):
                summary_builder.build_summary_card(self.root, source, evidence)
            self.assertEqual(source.read_bytes(), before)

    def test_card_shows_quotes_coverage_and_critical_notes(self):
        result = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", self.evidence())
        data, body = summary_builder.read_yaml_md(result)
        self.assertEqual(data["summary"]["source_coverage"], "full fixture, pp. 1-3")
        self.assertIn("- Source coverage: full fixture, pp. 1-3", body)
        self.assertIn("### Method Evidence", body)
        self.assertIn('- Evidence: "The authors recommend contextual support." (p. 3; source_page-verified)', body)
        self.assertIn("- No direct quotation: The source names no framework.", body)
        self.assertIn("## Critical Notes", body)
        for heading in ("# Quick Card", "# Structured Summary", "# Deep Summary"):
            self.assertIn(heading, body)

    def test_template_uses_the_consolidated_yaml_schema(self):
        data, _ = summary_builder.read_yaml_md(ROOT / "templates" / "template-paper-summary.md")
        self.assertTrue({"record_id", "stem", "citation_info", "summary", "provenance", "verification"} <= set(data))
        self.assertTrue({"wiki", "overviews", "concepts", "projects", "questions", "supersedes", "superseded_by"} <= set(data["related"]))
        self.assertTrue({"level", "status", "structure_policy"} <= set(data["summary"]))
        self.assertNotIn("review_log", data)
        for obsolete in ("paper_id", "file_name", "topics", "projects", "summary_level", "status", "structure_policy", "review_log"):
            self.assertNotIn(obsolete, data)

    def test_missing_browser_handoff_fails_before_rekey(self):
        evidence = self.evidence()
        del evidence["publisher_verification"]
        source = self.root / "sources" / "sample.md"
        before = source.read_bytes()
        with self.assertRaisesRegex(ValueError, "aside-browser"):
            summary_builder.build_summary_card(self.root, source, evidence)
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(list((self.root / "cards").glob("*.md")), [])

    def test_et_al_cannot_finalize_a_record(self):
        evidence = self.evidence()
        evidence["authors"] = ["Author, Ada", "et al."]
        with self.assertRaisesRegex(ValueError, "every author by name"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)
        self.assertTrue((self.root / "sources" / "sample.md").exists())
        self.assertEqual(list((self.root / "cards").glob("*.md")), [])

    def test_filename_terms_must_be_distinctive_title_terms(self):
        evidence = self.evidence()
        evidence["filename_keywords"] = ["Generative", "English"]
        with self.assertRaisesRegex(ValueError, "filename_keywords"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)
        self.assertTrue((self.root / "sources" / "sample.md").exists())
        self.assertEqual(list((self.root / "cards").glob("*.md")), [])

    def test_unavailable_checks_do_not_become_verified(self):
        card = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", self.evidence())
        data, _ = summary_builder.read_yaml_md(card)
        self.assertEqual(data["metadata_status"], "open")
        self.assertEqual(data["metadata_verification"]["status"], "needs_review")
        self.assertTrue((self.root / data["metadata_verification"]["report"]).is_file())

    def test_conflicting_crossref_record_does_not_supply_publication_dates(self):
        with patch("verify_metadata.check_crossref", return_value={"status": "conflict", "metadata": {"publication_dates": {"published-print": [[1999]]}}}):
            card = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", self.evidence())
        data, _ = summary_builder.read_yaml_md(card)
        self.assertEqual(data["publication_dates"], {})

    def test_article_number_is_preserved_separately_from_pages(self):
        evidence = self.evidence()
        evidence.update({"article_number": "e12345", "pages": ""})
        card = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)
        data, _ = summary_builder.read_yaml_md(card)
        self.assertEqual(data["citation_info"]["article_number"], "e12345")
        self.assertEqual(data["citation_info"]["pages"], "")

    def test_locked_record_is_protected_before_any_rekey(self):
        card = self.root / "cards" / "sample.md"
        summary_builder.write_yaml_md(card, {"metadata_status": "locked"}, "Existing locked card")
        before = card.read_bytes()
        with self.assertRaisesRegex(PermissionError, "locked record"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", self.evidence())
        self.assertEqual(card.read_bytes(), before)

    def test_verified_metadata_remains_open_with_a_matching_digest(self):
        from verify_metadata import metadata_digest, metadata_values
        evidence = self.evidence()
        evidence.update({"doi": "10.1234/sample", "source_type": "journal", "source_title": "Fixture Journal", "volume": "1", "article_number": "e12", "publisher": "Fixture Publisher"})
        evidence["publisher_verification"] = {"method": "aside", "status": "verified", "url": "https://publisher.example.test/sample", "checked_at": utc_now(), "session_id": "synthetic-test-session", "metadata": metadata_values(evidence), "evidence": "Synthetic page excerpt.", "notes": "Test only.", "publication_stage": "online_first", "publication_note": "Awaiting final issue assignment."}
        with patch("verify_metadata.check_crossref", return_value={"status": "match", "metadata": {"publication_dates": {"published-online": [[2026, 1]]}}}):
            card = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)
        data, _ = summary_builder.read_yaml_md(card)
        self.assertEqual(data["metadata_status"], "open")
        self.assertEqual(data["metadata_verification"]["status"], "verified")
        self.assertEqual(data["metadata_verification"]["metadata_digest"], metadata_digest(data))
        self.assertEqual(data["publication_stage"], "online_first")
        self.assertEqual(data["publication_dates"]["published-online"], [[2026, 1]])

    def test_rejects_quote_not_found_in_its_declared_page(self):
        evidence = self.evidence()
        evidence["sections"][1]["claims"][0]["page"] = 1
        with self.assertRaisesRegex(ValueError, "not found on source page 1"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)

    def test_rejects_shallow_major_section(self):
        evidence = self.evidence()
        evidence["sections"][1]["claims"] = evidence["sections"][1]["claims"][:2]
        with self.assertRaisesRegex(ValueError, "at least 3 substantive claims"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)

    def test_rejects_unverified_claims_for_summarized_cards(self):
        evidence = self.evidence()
        evidence["sections"][2]["claims"][0]["verification"] = "partial"
        with self.assertRaisesRegex(ValueError, "must be source_page or source_text"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)

    def test_allows_source_text_verified_claim_without_page(self):
        evidence = self.evidence()
        claim = evidence["sections"][1]["claims"][0]
        claim["page"] = ""
        claim["verification"] = "source_text"
        result = summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)
        data, body = summary_builder.read_yaml_md(result)
        self.assertEqual(data["verification"]["quote_verification_status"], "partial")
        self.assertIn("page unavailable; source-text-verified", body)

    def test_source_text_verification_rejects_a_page_number(self):
        evidence = self.evidence()
        claim = evidence["sections"][1]["claims"][0]
        claim["verification"] = "source_text"
        with self.assertRaisesRegex(ValueError, "source_text verification must leave page blank"):
            summary_builder.build_summary_card(self.root, self.root / "sources" / "sample.md", evidence)


if __name__ == "__main__":
    unittest.main()

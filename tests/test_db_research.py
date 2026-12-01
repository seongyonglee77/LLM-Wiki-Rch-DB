import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("db_research", ROOT / "scripts" / "db_research.py")
rch = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules["db_research"] = rch
SPEC.loader.exec_module(rch)


def make_db(base: Path) -> Path:
    db = base / "db"
    for folder in ("wiki/papers", "wiki/concepts", "cards", "sources", "indexes", "registry"):
        (db / folder).mkdir(parents=True)
    (db / "km-config.json").write_text("{}", encoding="utf-8")
    (db / "cards" / "2025_A_Agency.md").write_text(
        '---\ntitle: "Teacher agency with chatbots"\n---\n# Quick Card\n\n## One-sentence Summary\n\n'
        "Teachers exercised agency when adapting chatbots.\n",
        encoding="utf-8",
    )
    (db / "wiki" / "papers" / "2025_A_Agency.md").write_text("# Teacher agency with chatbots\n[[teacher-agency]]\n", encoding="utf-8")
    (db / "wiki" / "concepts" / "teacher-agency.md").write_text("# Teacher agency\n\nAgency concept.\n", encoding="utf-8")
    (db / "cards" / "2024_B_Reading.md").write_text(
        '---\ntitle: "Reading fluency"\n---\n# Quick Card\nThe author said the teacher paid attention.\n', encoding="utf-8"
    )
    (db / "sources" / "2024_B_Reading.md").write_text("onlyinsource marker\n", encoding="utf-8")
    (db / "indexes" / "papers.md").write_text("teacher agency chatbot reading fluency\n", encoding="utf-8")
    rows = [
        {"record_id": "paper:2025_A_Agency", "stem": "2025_A_Agency", "title": "Teacher agency with chatbots",
         "doi": "10.1000/ABC", "citation_key": "a2025", "year": 2025, "metadata_status": "open"},
        {"record_id": "paper:2024_B_Reading", "stem": "2024_B_Reading", "title": "Reading fluency", "doi": ""},
    ]
    (db / "registry" / "works.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return db


class DbResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.db = make_db(self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def test_short_english_terms_match_whole_words_only(self):
        self.assertFalse(rch.term_pattern("ai").search("the author said it paid"))
        self.assertTrue(rch.term_pattern("ai").search("generative ai tools"))
        self.assertTrue(rch.term_pattern("agency").search("teacher agencies"))

    def test_two_character_korean_terms_match(self):
        self.assertTrue(rch.term_pattern("교사").search("교사의 행위주체성"))

    def test_db_search_groups_layers_and_returns_one_sentence(self):
        out = rch.search_db(self.db, ["teacher agency chatbot"], deep=False, sources=False, limit=None)
        first = out["results"][0]
        self.assertEqual(first["record_id"], "paper:2025_A_Agency")
        self.assertEqual(first["paths"], ["wiki/papers/2025_A_Agency.md", "cards/2025_A_Agency.md"])
        self.assertEqual(first["one_sentence"], "Teachers exercised agency when adapting chatbots.")
        self.assertFalse(any(p.startswith("indexes/") for r in out["results"] for p in r["paths"]))

    def test_sources_are_searched_only_on_request(self):
        self.assertEqual(rch.search_db(self.db, ["onlyinsource"], False, False, None)["results"], [])
        found = rch.search_db(self.db, ["onlyinsource"], False, True, None)["results"]
        self.assertEqual(found[0]["paths"][-1], "sources/2024_B_Reading.md")

    def test_deep_search_follows_wiki_links(self):
        out = rch.search_db(self.db, ["chatbots"], deep=True, sources=False, limit=None)
        self.assertIn("wiki/concepts/teacher-agency.md", out["linked_pages"])

    def test_korean_only_queries_are_flagged(self):
        out = rch.search_db(self.db, ["교사 행위주체성"], False, False, None)
        self.assertTrue(any("add English queries" in n for n in out["notes"]))

    def test_project_search_reads_only_allowed_files(self):
        project = self.base / "project"
        (project / "data").mkdir(parents=True)
        (project / "STATUS.md").write_text("agency draft\n", encoding="utf-8")
        (project / "data" / "interview.md").write_text("agency SECRET\n", encoding="utf-8")
        config_file = self.base / "search.json"
        rch.register_project(config_file, "P-ALPHA", str(project), self.db.resolve())
        out = rch.search_projects(rch.load_config(config_file), ["agency"], None, None)
        self.assertEqual([(r["source"], Path(r["file"]).name) for r in out["results"]], [("P-ALPHA", "STATUS.md")])
        self.assertNotIn("SECRET", json.dumps(out))

    def make_workspace(self) -> Path:
        work = self.base / "phd"
        for folder in ("study_a/notes", "study_a/interview_files", "study_b/ignored", "study_b/drafts"):
            (work / folder).mkdir(parents=True)
        (work / "study_a" / "AGENTS.md").write_text("# Study A\n", encoding="utf-8")
        (work / "study_a" / "notes" / "outline.md").write_text("# Outline\nteacher agency argument\n", encoding="utf-8")
        (work / "study_a" / "notes" / "participant_list.md").write_text("teacher agency HIDDEN-BY-NAME\n", encoding="utf-8")
        (work / "study_a" / "interview_files" / "t1.md").write_text("teacher agency HIDDEN-BY-FOLDER\n", encoding="utf-8")
        speech = "".join(f"P{n}: teacher agency HIDDEN-TRANSCRIPT\n" for n in range(1, 8))
        (work / "study_b" / "drafts" / "session.md").write_text(speech, encoding="utf-8")
        (work / "study_b" / "ignored" / ".rch-ignore").write_text("", encoding="utf-8")
        (work / "study_b" / "ignored" / "x.md").write_text("teacher agency HIDDEN-OPT-OUT\n", encoding="utf-8")
        (work / "study_b" / "drafts" / "teacher agency manuscript.docx").write_bytes(b"not opened")
        return work

    def test_workspace_search_skips_sensitive_content(self):
        work = self.make_workspace()
        config = {"workspaces": [{"id": "PHD", "path": str(work)}]}
        out = rch.search_projects(config, ["teacher agency"], None, None)
        self.assertEqual([Path(r["file"]).name for r in out["results"]], ["outline.md"])
        self.assertEqual(out["results"][0]["folder"], "study_a")
        self.assertNotIn("HIDDEN", json.dumps(out))
        self.assertEqual(out["skipped"]["looks like a transcript"], 1)
        self.assertEqual(out["skipped"]["folder with .rch-ignore"], 1)
        self.assertNotIn("file_name_matches", out)

    def test_workspace_file_names_are_matched_only_on_request(self):
        config = {"workspaces": [{"id": "PHD", "path": str(self.make_workspace())}]}
        out = rch.search_projects(config, ["teacher agency"], "PHD", None, file_names=True)
        self.assertEqual([Path(m["file"]).suffix for m in out["file_name_matches"]], [".docx"])

    def test_workspace_excludes_configured_words_and_the_database(self):
        work = self.make_workspace()
        nested = work / "db_copy"
        nested.mkdir()
        (nested / "n.md").write_text("teacher agency\n", encoding="utf-8")
        config = {"workspaces": [{"id": "PHD", "path": str(work)}], "exclude": ["notes"]}
        out = rch.search_projects(config, ["teacher agency"], None, None, skip_roots=[nested.resolve()])
        self.assertEqual(out["results"], [])

    def test_korean_query_reaches_english_text_through_synonyms(self):
        (self.db / "search-synonyms.json").write_text(
            json.dumps({"_comment": "x", "교사": ["teacher"], "행위주체성": ["agency"]}, ensure_ascii=False), encoding="utf-8"
        )
        out = rch.search_db(self.db, ["교사의 행위주체성"], False, False, None)
        self.assertIn("teacher agency", [q for q in out["queries"]] + [" ".join(sorted(out["queries"][-1].split(), reverse=True))])
        self.assertEqual(out["results"][0]["title"], "Teacher agency with chatbots")
        self.assertFalse(any("add English queries" in n for n in out["notes"]))

    def test_synonym_keys_in_english_match_whole_words(self):
        self.assertEqual(rch.expand_queries(["agency"], {"age": ["years"]}), ["agency"])

    def test_all_command_returns_database_and_project_zones(self):
        config_file = self.base / "search.json"
        config_file.write_text(
            json.dumps({"db_root": str(self.db), "workspaces": [{"id": "PHD", "path": str(self.make_workspace())}]}),
            encoding="utf-8",
        )
        with mock.patch("builtins.print") as printed, mock.patch.dict("os.environ", {}, clear=False) as environment:
            environment.pop("RCH_DB_ROOT", None)
            code = rch.main(["--config", str(config_file), "all", "teacher agency"])
        self.assertEqual(code, 0)
        out = json.loads(printed.call_args[0][0])
        self.assertEqual(sorted(out), ["DB", "PROJECT"])
        self.assertTrue(out["DB"]["results"] and out["PROJECT"]["results"])

    def test_unsafe_project_file_names_are_refused(self):
        config = {"projects": [{"id": "P-A", "path": str(self.base)}], "project_files": ["../x.md"]}
        with self.assertRaises(rch.SearchError):
            rch.search_projects(config, ["x"], None, None)

    def test_register_refuses_bad_targets(self):
        config_file = self.base / "search.json"
        for project_id, folder in (("p-low", self.base), ("P-DB", self.db / "wiki"), ("P-HOME", Path.home())):
            with self.assertRaises(rch.SearchError):
                rch.register_project(config_file, project_id, str(folder), self.db.resolve())
        self.assertFalse(config_file.exists())

    def test_db_root_comes_from_config_and_must_be_a_db(self):
        with mock.patch.dict("os.environ", {}, clear=False) as environment:
            environment.pop("RCH_DB_ROOT", None)
            root, origin = rch.resolve_db_root(None, {"db_root": str(self.db)})
        self.assertEqual((root, origin), (self.db.resolve(), "config"))
        with self.assertRaises(rch.SearchError):
            rch.resolve_db_root(str(self.base), {})

    def test_web_results_are_merged_and_marked_when_already_in_db(self):
        crossref = {"message": {"items": [{"title": ["Teacher agency with chatbots"], "DOI": "10.1000/abc", "issued": {"date-parts": [[2025]]}}]}}
        eric = {"response": {"docs": [{"title": "Teacher Agency with Chatbots", "id": "EJ1", "description": "An abstract."},
                                       {"title": "Another study", "id": "EJ2"}]}}

        def fake(url, headers=None):
            if "openalex" in url:
                raise OSError("offline")
            return crossref if "crossref" in url else eric

        with mock.patch.object(rch, "fetch_json", side_effect=fake):
            out = rch.search_web(["agency"], ["openalex", "crossref", "eric"], 5, None, rch.load_registry(self.db))
        self.assertTrue(out["source_status"]["openalex"].startswith("failed"))
        self.assertEqual(len(out["results"]), 2)
        top = out["results"][0]
        self.assertTrue(top["already_in_db"])
        self.assertEqual(sorted(top["found_by"]), ["crossref", "eric"])
        self.assertEqual(top["evidence_level"], "metadata+abstract (from API)")


if __name__ == "__main__":
    unittest.main()

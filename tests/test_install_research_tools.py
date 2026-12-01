import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("install_research_tools", ROOT / "scripts" / "install_research_tools.py")
installer = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules["install_research_tools"] = installer
SPEC.loader.exec_module(installer)


class InstallResearchToolsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        self.home = self.base / "home"
        self.db = self.base / "my research db"
        self.home.mkdir()
        (self.db / "registry").mkdir(parents=True)
        (self.db / "scripts").mkdir()
        (self.db / "km-config.json").write_text("{}", encoding="utf-8")
        (self.db / "scripts" / "db_research.py").write_text("# search\n", encoding="utf-8")
        (self.db / "AGENTS.md").write_text("# Rules\n\nKeep this line.\n", encoding="utf-8")
        for name in installer.ALL_SKILLS:
            folder = self.db / "templates" / "research-skills" / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\nDB {{{{DB_ROOT}}}}\n", encoding="utf-8")
        references = self.db / "templates" / "research-skills" / "db-research" / "references"
        references.mkdir()
        (references / "external-search.md").write_text("external\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_install(self, apply=True, clients=("claude", "codex"), skills=installer.ALL_SKILLS, workspaces=(), **extra):
        return installer.install(self.db, self.home, list(clients), list(skills), list(workspaces), apply=apply, **extra)

    def config(self):
        return json.loads((self.home / ".rch" / "search.json").read_text(encoding="utf-8"))

    def test_preview_writes_nothing(self):
        before = (self.db / "AGENTS.md").read_bytes()
        result = self.run_install(apply=False)
        self.assertFalse(result["applied"])
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual((self.db / "AGENTS.md").read_bytes(), before)

    def test_apply_installs_skills_for_each_client_with_the_database_path(self):
        self.run_install()
        for folder in (self.home / ".claude" / "skills", self.home / ".agents" / "skills"):
            for name in installer.ALL_SKILLS:
                text = (folder / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(self.db.as_posix(), text)
                self.assertNotIn("{{DB_ROOT}}", text)
            self.assertTrue((folder / "db-research" / "references" / "external-search.md").is_file())
        self.assertEqual(self.config()["db_root"], self.db.as_posix())

    def test_path_is_recorded_in_agents_once_per_system(self):
        self.run_install()
        self.run_install()
        text = (self.db / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Keep this line.", text)
        self.assertEqual(text.count(installer.BLOCK_BEGIN), 1)
        self.assertEqual(text.count(f"- {installer.system_label()}: DB root `{self.db.as_posix()}`"), 1)

    def test_lines_for_other_systems_are_kept(self):
        other = f"{installer.BLOCK_BEGIN}\n- OtherOS: DB root `/x`; search config `y`\n{installer.BLOCK_END}\n"
        (self.db / "AGENTS.md").write_text("# Rules\n" + other + "after\n", encoding="utf-8")
        self.run_install()
        text = (self.db / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("- OtherOS: DB root `/x`", text)
        self.assertIn(f"- {installer.system_label()}: DB root", text)
        self.assertTrue(text.rstrip().endswith("after"))

    def test_selected_skills_only(self):
        self.run_install(clients=["claude"], skills=["db-research"])
        self.assertEqual([p.name for p in (self.home / ".claude" / "skills").iterdir()], ["db-research"])
        self.assertFalse((self.home / ".agents").exists())

    def test_existing_unmanaged_skill_is_not_replaced_without_force(self):
        target = self.home / ".claude" / "skills" / "db-research"
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text("mine\n", encoding="utf-8")
        result = self.run_install(clients=["claude"], skills=["db-research"])
        self.assertEqual((target / "SKILL.md").read_text(encoding="utf-8"), "mine\n")
        self.assertTrue(any(a["action"].startswith("skipped") for a in result["actions"]))
        self.run_install(clients=["claude"], skills=["db-research"], force=True)
        self.assertIn("name: db-research", (target / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(len(list(target.glob("SKILL.md.*.bak"))), 1)

    def test_existing_legacy_codex_folder_is_updated_in_place(self):
        legacy = self.home / ".codex" / "skills" / "db-research"
        legacy.mkdir(parents=True)
        (legacy / "binding.json").write_text(json.dumps({"managed_by": installer.MANAGED_BY}), encoding="utf-8")
        (legacy / "SKILL.md").write_text("old\n", encoding="utf-8")
        self.run_install(clients=["codex"], skills=["db-research"])
        self.assertIn("name: db-research", (legacy / "SKILL.md").read_text(encoding="utf-8"))
        self.assertFalse((self.home / ".agents" / "skills" / "db-research").exists())

    def test_workspace_is_added_and_other_settings_survive(self):
        research = self.base / "research"
        research.mkdir()
        (self.home / ".rch").mkdir()
        (self.home / ".rch" / "search.json").write_text(
            json.dumps({"exclude": ["secret"], "projects": [{"id": "P-A", "path": "x"}]}), encoding="utf-8"
        )
        self.run_install(workspaces=[("PHD", research)])
        data = self.config()
        self.assertEqual(data["workspaces"], [{"id": "PHD", "path": research.as_posix()}])
        self.assertEqual(data["exclude"], ["secret"])
        self.assertEqual(data["projects"], [{"id": "P-A", "path": "x"}])

    def test_other_database_in_config_needs_force(self):
        (self.home / ".rch").mkdir()
        (self.home / ".rch" / "search.json").write_text(json.dumps({"db_root": str(self.base / "elsewhere")}), encoding="utf-8")
        with self.assertRaises(installer.InstallError):
            self.run_install()

    def test_home_cannot_be_a_workspace(self):
        with self.assertRaises(installer.InstallError):
            self.run_install(workspaces=[("PHD", self.home)])

    def test_incomplete_database_is_refused(self):
        (self.db / "scripts" / "db_research.py").unlink()
        with self.assertRaises(installer.InstallError):
            self.run_install(apply=False)

    def test_former_skill_name_is_retired_only_when_installer_made_it(self):
        mine = self.home / ".claude" / "skills" / "rch-search"
        mine.mkdir(parents=True)
        (mine / "SKILL.md").write_text("old", encoding="utf-8")
        (mine / "binding.json").write_text(json.dumps({"managed_by": installer.MANAGED_BY}), encoding="utf-8")
        theirs = self.home / ".agents" / "skills" / "rch-search"
        theirs.mkdir(parents=True)
        (theirs / "SKILL.md").write_text("someone else", encoding="utf-8")

        self.run_install(apply=False, skills=["db-research"])
        self.assertTrue(mine.is_dir())

        self.run_install(skills=["db-research"])
        self.assertFalse(mine.exists())
        self.assertTrue((theirs / "SKILL.md").is_file())
        retired = list((self.home / ".rch" / "retired").iterdir())
        self.assertEqual(len(retired), 1)
        self.assertEqual((retired[0] / "SKILL.md").read_text(encoding="utf-8"), "old")

    def test_repository_templates_are_complete(self):
        for name in installer.ALL_SKILLS:
            self.assertIn("SKILL.md", installer.render_source(ROOT / "templates" / "research-skills" / name, "D:/db"))


if __name__ == "__main__":
    unittest.main()

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rebuild_all


class RebuildSiteTests(unittest.TestCase):
    def test_site_runs_after_synthesis(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            calls = []
            with patch.object(rebuild_all, "iter_cards", return_value=[]), \
                 patch.object(rebuild_all, "build_synthesis_links", side_effect=lambda _: calls.append("synthesis") or 0), \
                 patch.object(rebuild_all, "build_html_site", side_effect=lambda *a: calls.append("site") or 4):
                stats = rebuild_all.rebuild_all(root)
            self.assertEqual(calls, ["synthesis", "site"])
            self.assertEqual(stats["site_pages"], 4)

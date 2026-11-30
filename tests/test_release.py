import json
import re
import unittest
from pathlib import Path

from odc import __version__, verify

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_release_identity(self):
        self.assertEqual(__version__, "0.5.0.dev0")
        self.assertIn('version = "0.5.0.dev0"', (ROOT / "pyproject.toml").read_text())
        for path in ("examples/bea/index.html", "site/index.html"):
            page = (ROOT / path).read_text()
            self.assertIn("v0.5 development", page)
            self.assertNotIn("v0.4 development", page)
            self.assertIn("verify-export", page)

    def test_all_embedded_receipts(self):
        for path in ("examples/bea/index.html", "site/index.html"):
            page = (ROOT / path).read_text()
            def payload(key):
                return json.loads(re.search(r'<script type="application/json" id="' + key + r'">(.*?)</script>', page, re.S).group(1))
            data, records = payload("data"), payload("raw-records")
            self.assertEqual(len(data["cases"]), 24)
            for case in data["cases"]:
                self.assertTrue(verify(dict(schema_version=1, evidence=records, decisions=[case["decision"]]), case["receipt"]))

    def test_public_results_are_not_double_counted(self):
        result = json.loads((ROOT / "examples/research_results.json").read_text())
        self.assertEqual(result["case_count"], 39)
        self.assertEqual(result["aggregate"]["odc"]["matched"], 39)
        self.assertEqual(result["mismatches"], [])
        self.assertIn("including the 15 UCI cases", (ROOT / "docs/RELEASE_NOTES.md").read_text())

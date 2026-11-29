import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from examples.ml_lagged import CASES, CANDIDATES, CUTOFFS, HOUR, materialize, read_archive, run, select_cutoffs, synthetic_rows
from odc import audit, verify


class LaggedIntegrationTests(unittest.TestCase):
    def test_all_cases_paired_values_and_exact_versions(self):
        rows = synthetic_rows()
        for cutoff in CUTOFFS:
            vectors = []
            for scenario, expected in CASES.items():
                vector, bundle = materialize(rows, cutoff, scenario, synthetic=True)
                vectors.append(vector)
                receipt = audit(bundle)
                self.assertEqual(receipt["status"], expected)
                self.assertTrue(verify(bundle, receipt))
                self.assertEqual(bundle["experiment"]["availability"], "SIMULATED_NOT_HISTORICAL_CAPTURE")
                self.assertNotIn("target", {r["feature"] for r in bundle["evidence"]})
                by_id = {r["id"]: r for r in bundle["evidence"]}
                self.assertEqual(vector, [by_id[r]["value"] for r in bundle["decisions"][0]["evidence_ids"]])
                if scenario == "old-version":
                    self.assertTrue(any(r["id"].endswith(":revision") for r in bundle["evidence"]))
                    self.assertTrue(all(not p.endswith(":revision") for r in bundle["evidence"] for p in r["parents"]))
                if scenario == "late-parent":
                    self.assertIn("DERIVED_BEFORE_PARENT", {f["code"] for f in receipt["findings"]})
            self.assertTrue(all(v == vectors[0] for v in vectors))

    def test_missing_hour_is_not_previous_row(self):
        rows = synthetic_rows()
        del rows[CUTOFFS[0] - HOUR]
        with self.assertRaises(KeyError):
            materialize(rows, CUTOFFS[0], "timely", synthetic=True)

    def test_export_and_counts_without_optional_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = run(synthetic_rows(), tmp, synthetic=True, with_model=False)
            self.assertEqual(summary["counts"], {"PASS": 6, "BLOCK": 6, "UNVERIFIED": 3})
            self.assertEqual(summary["matched"], 15)
            self.assertEqual(summary["predictions"], 0)
            for item in summary["results"]:
                artifact = json.loads((Path(tmp) / item["artifact"]).read_text())
                self.assertTrue(verify(artifact["bundle"], artifact["receipt"]))

    def test_cutoff_selection_by_membership_not_values(self):
        rows = synthetic_rows()
        del rows[CANDIDATES[0]]
        del rows[CANDIDATES[1] - HOUR]
        chosen, excluded = select_cutoffs(rows)
        self.assertEqual(chosen, list(CANDIDATES[2:5]))
        self.assertEqual(len(excluded), 2)
        changed = {k: (0, v[1]) for k, v in rows.items()}
        self.assertEqual(select_cutoffs(changed), (chosen, excluded))

    def test_unpinned_csv_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("hour.csv", "instant,dteday,hr,cnt\n1,2011-01-01,0,5\n")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                read_archive(path)

import unittest
from examples.ml_lagged import synthetic_rows
from examples.research_benchmark import run, profile_inputs
from odc import audit


class ResearchBenchmarkTests(unittest.TestCase):
    def test_frozen_manifest(self):
        result = run(synthetic_rows(), synthetic=True)
        self.assertEqual(result["case_count"], 39)
        self.assertEqual(result["mismatches"], [])
        self.assertEqual(result["aggregate"]["odc"]["matched"], 39)
        self.assertEqual(len(result["operational"]), 2)
        self.assertGreater(result["aggregate"]["event_only"]["false_pass_on_block"], 0)
        self.assertGreater(result["aggregate"]["availability_only"]["false_pass_on_block"], 0)
        self.assertGreater(result["aggregate"]["availability_only"]["pass_on_unknown"], 0)
        self.assertEqual(result["by_family"]["lagged"]["availability_only"]["matrix"]["BLOCK"]["BLOCK"], 3)

    def test_profile_cases_pass(self):
        for name, value in profile_inputs().items():
            with self.subTest(profile=name):
                self.assertEqual(audit(value)["status"], "PASS")

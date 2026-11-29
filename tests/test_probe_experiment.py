import unittest

from src.hash_table import HashTable
from experiments.probe_experiment import (
    BUCKET_COUNT,
    LOAD_FACTORS,
    count_probes,
    run_experiment,
)


class ProbeExperimentTests(unittest.TestCase):
    def test_count_probes_traverses_the_bucket_chain(self):
        table = HashTable(3)
        table.put("a", "first")
        table.put("d", "second")

        self.assertEqual(count_probes(table, "d", expected_present=True), 1)
        self.assertEqual(count_probes(table, "a", expected_present=True), 2)
        self.assertEqual(count_probes(table, "g", expected_present=False), 2)

    def test_experiment_uses_target_load_factors_and_fixed_bucket_count(self):
        results = run_experiment()

        self.assertEqual(tuple(result.load_factor for result in results), LOAD_FACTORS)
        self.assertTrue(all(result.bucket_count == BUCKET_COUNT for result in results))
        self.assertEqual(
            tuple(result.item_count for result in results),
            (1023, 2047, 4093, 8186, 12279, 16372),
        )
        self.assertTrue(all(result.actual_load_factor > 0 for result in results))
        self.assertTrue(all(result.successful_average > 0 for result in results))
        self.assertTrue(all(result.unsuccessful_average > 0 for result in results))


if __name__ == "__main__":
    unittest.main()

import csv
import tempfile
import unittest
from pathlib import Path

from experiments.compare_experiment import (
    BUCKET_COUNT,
    LOAD_FACTORS,
    _write_csv,
    _write_svg,
    run_experiment,
)


class CompareExperimentTests(unittest.TestCase):
    def test_experiment_compares_both_tables_at_each_target_load(self):
        results = run_experiment()

        self.assertEqual(
            tuple(result.load_factor for result in results), LOAD_FACTORS
        )
        self.assertEqual(LOAD_FACTORS, tuple(step / 10 for step in range(1, 10)))
        self.assertTrue(all(result.bucket_count == BUCKET_COUNT for result in results))

        for result in results:
            alpha = result.load_factor
            self.assertAlmostEqual(
                result.chaining_successful_theoretical, 1 + alpha / 2
            )
            self.assertAlmostEqual(result.chaining_unsuccessful_theoretical, alpha)
            self.assertAlmostEqual(
                result.linear_successful_theoretical,
                0.5 * (1 + 1 / (1 - alpha)),
            )
            self.assertAlmostEqual(
                result.linear_unsuccessful_theoretical,
                0.5 * (1 + 1 / (1 - alpha) ** 2),
            )
            self.assertGreater(result.chaining_successful_average, 0)
            self.assertGreater(result.linear_successful_average, 0)
            self.assertGreater(result.linear_unsuccessful_average, 0)

    def test_outputs_include_measured_and_theoretical_series(self):
        results = run_experiment()
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "compare.csv"
            svg_path = Path(temporary_directory) / "compare.svg"

            _write_csv(results, csv_path)
            _write_svg(results, svg_path)

            with csv_path.open(newline="", encoding="utf-8") as input_file:
                rows = list(csv.reader(input_file))
            self.assertEqual(len(rows), 10)
            self.assertEqual(len(rows[0]), 12)
            self.assertIn("linear_unsuccessful_theoretical", rows[0])

            svg = svg_path.read_text(encoding="utf-8")
            self.assertIn("Chaining successful measured", svg)
            self.assertIn("Chaining unsuccessful theory: α", svg)
            self.assertIn(
                "Linear probing successful theory: 1/2(1 + 1/(1−α))", svg
            )
            self.assertIn("Linear probing unsuccessful measured", svg)
            self.assertIn("<polyline", svg)


if __name__ == "__main__":
    unittest.main()

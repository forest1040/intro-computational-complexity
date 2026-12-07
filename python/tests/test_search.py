"""Unit tests for the Chapter 1 search experiment."""

from itertools import combinations_with_replacement
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments import plot_style
from experiments.search import (  # noqa: E402
    binary_search,
    count_binary_comparisons,
    count_linear_comparisons,
    linear_search,
    measure,
    missing_key,
)


class SearchExperimentTests(unittest.TestCase):
    def test_chapter01_example_counts(self) -> None:
        values = list(range(0, 16, 2))
        self.assertEqual(len(values), 8)
        self.assertEqual(missing_key(8), 13)
        self.assertEqual(count_linear_comparisons(values, 13), (False, 8))
        self.assertEqual(count_binary_comparisons(values, 13), (False, 8))

        values16 = list(range(0, 32, 2))
        self.assertEqual(missing_key(16), 29)
        self.assertEqual(count_linear_comparisons(values16, 29), (False, 16))
        self.assertEqual(count_binary_comparisons(values16, 29), (False, 10))

    def test_interior_left_missing_key_uses_one_fewer_probe_on_eight_elements(self) -> None:
        values = list(range(0, 16, 2))
        # Floor midpoint visits indices 3 -> 1 -> 2 (3 probes * 2 comparisons = 6).
        self.assertEqual(count_linear_comparisons(values, 5), (False, 8))
        self.assertEqual(count_binary_comparisons(values, 5), (False, 6))

    def test_missing_key_hits_exact_worst_case_for_all_sizes(self) -> None:
        for size in range(1, 65):
            values = list(range(0, 2 * size, 2))
            self.assertEqual(
                count_binary_comparisons(values, missing_key(size)),
                (False, 2 * size.bit_length()),
            )

    def test_edge_cases_and_agreement_with_membership(self) -> None:
        for length in range(0, 6):
            for tup in combinations_with_replacement(range(0, 4), length):
                values = list(tup)
                for target in range(-1, 5):
                    expected = target in values
                    self.assertEqual(linear_search(values, target), expected)
                    self.assertEqual(binary_search(values, target), expected)
                    lin_found, lin_cmp = count_linear_comparisons(values, target)
                    bin_found, bin_cmp = count_binary_comparisons(values, target)
                    self.assertEqual(lin_found, expected)
                    self.assertEqual(bin_found, expected)
                    self.assertGreaterEqual(lin_cmp, 0)
                    self.assertGreaterEqual(bin_cmp, 0)

    def test_cli_generates_lf_csv_metadata_and_plots(self) -> None:
        script = Path(__file__).resolve().parents[1] / "experiments" / "search.py"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "search"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--sizes",
                    "8",
                    "16",
                    "--repeat",
                    "2",
                    "--number",
                    "5",
                    "--output-dir",
                    str(out_dir),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Chapter 1", proc.stdout)
            self.assertIn("measurements.csv", proc.stdout)
            self.assertIn(str(out_dir.resolve()), proc.stdout)
            csv_bytes = (out_dir / "measurements.csv").read_bytes()
            self.assertNotIn(b"\r\n", csv_bytes)
            self.assertTrue((out_dir / "environment.json").is_file())
            self.assertTrue((out_dir / "comparisons.pdf").is_file())
            self.assertTrue((out_dir / "timings.pdf").is_file())
            self.assertNotIn(b"/Subtype /Type3", (out_dir / "comparisons.pdf").read_bytes())
            self.assertNotIn(b"/Subtype /Type3", (out_dir / "timings.pdf").read_bytes())

    def test_plot_style_configures_type42_and_spines(self) -> None:
        import matplotlib

        plot_style.apply_style()
        self.assertEqual(matplotlib.rcParams["pdf.fonttype"], 42)
        self.assertFalse(matplotlib.rcParams["axes.spines.top"])
        self.assertFalse(matplotlib.rcParams["axes.spines.right"])
        self.assertEqual(
            plot_style.PALETTE,
            (
                plot_style.NAVY,
                plot_style.TEAL,
                plot_style.AMBER,
                plot_style.CORAL,
                plot_style.SLATE,
            ),
        )

    def test_measure_returns_expected_fields(self) -> None:
        row8 = measure(size=8, repeat=2, number=5)
        self.assertEqual(row8["size"], 8)
        self.assertEqual(row8["linear_comparisons"], 8)
        self.assertEqual(row8["binary_comparisons"], 8)
        self.assertGreater(row8["linear_median_ns"], 0.0)
        self.assertGreater(row8["binary_median_ns"], 0.0)

        row16 = measure(size=16, repeat=2, number=5)
        self.assertEqual(row16["size"], 16)
        self.assertEqual(row16["linear_comparisons"], 16)
        self.assertEqual(row16["binary_comparisons"], 10)


if __name__ == "__main__":
    unittest.main()

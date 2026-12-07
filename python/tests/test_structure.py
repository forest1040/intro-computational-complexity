"""Unit tests for structure.py (Chapters 22-32, Lab 5)."""

from pathlib import Path
import csv
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.structure import (  # noqa: E402
    DEFAULT_OUTPUT_DIR,
    cg_iterations,
    cover,
    crossover_size,
    examples,
    matching_cover,
    percentile,
    selection,
    ski,
    sorted_contains,
    subset_dp,
    subset_enum,
    subset_halves,
    summarize_selection_row,
    sums,
    write_rows,
)


class StructureTests(unittest.TestCase):
    def test_buy_on_the_morning_of_day_b(self) -> None:
        for price in range(1, 11):
            for days in range(1, 2 * price + 1):
                cost = ski(days, price)
                self.assertEqual(cost, days if days < price else 2 * price - 1)
                self.assertLessEqual(cost * price, (2 * price - 1) * min(days, price))

    def test_examples_and_algorithms(self) -> None:
        examples()
        edges = [(0, 1), (1, 2), (2, 3)]
        self.assertEqual(cover(edges, 1), None)
        found = cover(edges, 2)
        self.assertIsNotNone(found)
        assert found is not None
        self.assertTrue(all(u in found or v in found for u, v in edges))
        approx = matching_cover(edges)
        self.assertTrue(all(u in approx or v in approx for u, v in edges))
        self.assertLessEqual(len(approx), 4)

        values = [3, 8, 5, 9]
        all_sums = set(sums(values))
        for target in range(28):
            expected = target in all_sums
            self.assertEqual(subset_dp(values, target), expected)
            self.assertEqual(subset_enum(values, target), expected)
            self.assertEqual(subset_halves(values, target), expected)

        self.assertTrue(sorted_contains([1, 4, 9], 4))
        self.assertFalse(sorted_contains([1, 4, 9], 5))
        self.assertEqual(percentile([1, 2, 3, 4, 5], 0.5), 3.0)
        self.assertAlmostEqual(percentile([0, 10], 0.25), 2.5)

    def test_selection_cg_and_crossover(self) -> None:
        values = [10, 4, 2, 8]
        keys = [2, 3, 10]
        scan_out, scan_times = selection(values, keys, indexed=False)
        sort_out, sort_times = selection(values, keys, indexed=True)
        self.assertEqual(scan_out, bytes([True, False, True]))
        self.assertEqual(scan_out, sort_out)
        self.assertEqual(len(scan_times), 3)
        self.assertEqual(len(sort_times), 3)

        diag_1 = [1.0] * 32
        iters_1, rel_1 = cg_iterations(diag_1, 1e-5)
        self.assertEqual(iters_1, 1)
        self.assertLessEqual(rel_1, 1e-5)

        diag_10 = [10 ** (i / 31) for i in range(32)]
        iters_10, rel_10 = cg_iterations(diag_10, 1e-5)
        self.assertEqual(iters_10, 17)
        self.assertLessEqual(rel_10, 1e-5)

        self.assertAlmostEqual(crossover_size(1e-9, 1e-6, 0.0), 1e6)

    def test_default_out_and_write_rows_lf(self) -> None:
        expected_default = Path(__file__).resolve().parents[1] / "output" / "structure"
        self.assertEqual(DEFAULT_OUTPUT_DIR, expected_default)
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "sample.csv"
            write_rows(csv_path, ("a", "b"), [(1, 2), (3, 4)])
            self.assertNotIn(b"\r\n", csv_path.read_bytes())

    def test_cli_generates_eight_pdfs_and_lf_csvs(self) -> None:
        script = Path(__file__).resolve().parents[1] / "experiments" / "structure.py"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "structure"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--out",
                    str(out_dir),
                    "--size",
                    "128",
                    "--repeat",
                    "2",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Lab 5", proc.stdout)
            self.assertIn("selection", proc.stdout)
            self.assertIn(str(out_dir.resolve()), proc.stdout)
            expected_pdfs = [
                "search_dist.pdf",
                "subset_dp_vs_enum.pdf",
                "mitm_tradeoff.pdf",
                "ski.pdf",
                "learning_curve.pdf",
                "crossover_sensitivity.pdf",
                "cg_convergence.pdf",
                "selection.pdf",
            ]
            for name in expected_pdfs:
                pdf = out_dir / name
                self.assertTrue(pdf.is_file(), f"Missing {name}")
                self.assertNotIn(b"/Subtype /Type3", pdf.read_bytes())
            csv_files = list(out_dir.glob("*.csv"))
            self.assertGreaterEqual(len(csv_files), 8)
            for csv_path in csv_files:
                self.assertNotIn(b"\r\n", csv_path.read_bytes())

    def test_summarize_selection_row_uses_median_of_trial_totals(self) -> None:
        trials = [(100, 10, 10), (10, 100, 10), (10, 10, 100)]
        row = summarize_selection_row(16, "scan", trials)
        self.assertEqual(row, (16, "scan", 10, 10, 10, 120))
        self.assertNotEqual(row[-1], sum(row[2:5]))

        even_trials = [(10, 20, 30), (20, 30, 40)]
        even_row = summarize_selection_row(4, "sorted", even_trials)
        self.assertEqual(even_row, (4, "sorted", 15.0, 25.0, 35.0, 75.0))

    def test_cli_query_counts_and_validation(self) -> None:
        script = Path(__file__).resolve().parents[1] / "experiments" / "structure.py"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "structure"
            custom_counts = [4, 6, 8, 10, 12, 16]
            subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--out",
                    str(out_dir),
                    "--size",
                    "128",
                    "--repeat",
                    "3",
                    "--query-counts",
                    *(str(c) for c in custom_counts),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            with (out_dir / "selection.csv").open(encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(
                [(int(r["queries"]), r["method"]) for r in rows],
                [(c, m) for c in custom_counts for m in ("scan", "sorted")],
            )
            self.assertTrue((out_dir / "selection.pdf").is_file())

            for bad in ("0", "-2"):
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(script),
                        "--out",
                        str(out_dir),
                        "--size",
                        "64",
                        "--repeat",
                        "2",
                        "--query-counts",
                        "4",
                        bad,
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(proc.returncode, 0)

    def test_query_counts_above_1024_preserves_other_chapter_csvs(self) -> None:
        script = Path(__file__).resolve().parents[1] / "experiments" / "structure.py"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_small = Path(tmpdir) / "small"
            out_large = Path(tmpdir) / "large"
            common_args = [
                sys.executable,
                str(script),
                "--seed",
                "2026",
                "--size",
                "128",
                "--repeat",
                "1",
            ]
            subprocess.run(
                [*common_args, "--out", str(out_small), "--query-counts", "1", "4", "16"],
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                [*common_args, "--out", str(out_large), "--query-counts", "1025"],
                check=True,
                capture_output=True,
                text=True,
            )
            for name in ("search_distribution.csv", "learning.csv"):
                self.assertEqual(
                    (out_small / name).read_bytes(),
                    (out_large / name).read_bytes(),
                    f"{name} differed when --query-counts exceeded 1024",
                )


if __name__ == "__main__":
    unittest.main()

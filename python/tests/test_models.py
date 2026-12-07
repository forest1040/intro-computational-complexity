"""Unit tests for models.py (Chapters 13-21, Labs 3-4)."""

from contextlib import redirect_stdout
import csv
import io
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments import plot_style  # noqa: E402
from experiments.models import (  # noqa: E402
    collect_amplification_rows,
    collect_parallel_speedup_rows,
    collect_quantum_rows,
    communication_lab,
    grover_curve,
    period_lab,
    plot_lab4_queries,
    quantum_lab,
    recover_period,
    sample,
    sampling_lab,
    scan,
    simon_equations,
    stream,
    unknown_schedule,
)


class ModelsTests(unittest.TestCase):
    def test_sampling_primitives_boundaries(self) -> None:
        rng = random.Random(13)
        zeros = bytes(8)
        self.assertEqual(scan(zeros, 3, rng), (False, 8))
        self.assertEqual(stream(zeros, 3, rng), (False, 8))
        self.assertEqual(sample(zeros, 3, rng), (False, 3))

        tail_marked = bytes(7) + bytes([1])
        self.assertEqual(scan(tail_marked, 3, rng), (True, 8))
        self.assertEqual(stream(tail_marked, 3, rng), (True, 8))

        all_marked = bytes([1]) * 8
        self.assertEqual(sample(all_marked, 3, rng), (True, 1))

    def test_grover_with_and_without_a_mark(self) -> None:
        self.assertEqual(grover_curve([False] * 4, 3), [0.0] * 4)
        self.assertAlmostEqual(grover_curve([True, False, False, False], 1)[1], 1.0)
        # Peak probabilities from Chapter 19 table (N=16, 64, 256).
        self.assertAlmostEqual(grover_curve([True] + [False] * 15, 4)[3], 0.961, places=3)
        self.assertAlmostEqual(grover_curve([True] + [False] * 63, 7)[6], 0.997, places=3)
        self.assertGreaterEqual(len(unknown_schedule(16)), 3)

    def test_unknown_solution_count_uses_the_same_budget(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            quantum_lab()
        raw = output.getvalue()
        self.assertNotIn("\r\n", raw)
        budgets: dict[tuple[int, str], int] = {}
        cases = set()
        for row in csv.DictReader(io.StringIO(raw)):
            key = (int(row["n"]), row["method"])
            budget = int(row["query_budget"])
            self.assertEqual(budgets.setdefault(key, budget), budget)
            success = float(row["decision_success"])
            self.assertGreaterEqual(success, 2 / 3)
            if int(row["M"]) == 0:
                self.assertEqual(success, 1.0)
            cases.add((key[0], int(row["M"])))
        self.assertEqual(cases, {(n, m) for n in range(3, 11) for m in (0, 1, 2)})

    def test_simon_equations_and_period_recovery(self) -> None:
        rng = random.Random(13)
        secret, width = 0b101, 3
        self.assertIsNone(recover_period([0b010], width))
        eqs = []
        period = None
        while period is None:
            candidates = simon_equations(secret, width, rng)
            for z in candidates:
                self.assertEqual((z & secret).bit_count() % 2, 0)
            eqs.append(rng.choice(candidates))
            period = recover_period(eqs, width)
        self.assertEqual(period, secret)

    def test_stdout_csv_uses_lf_endings_for_sampling_and_communication(self) -> None:
        samp_out = io.StringIO()
        with redirect_stdout(samp_out):
            sampling_lab(trials=40, seed=13)
        self.assertNotIn("\r\n", samp_out.getvalue())

        comm_out = io.StringIO()
        with redirect_stdout(comm_out):
            communication_lab(trials=40, seed=13)
        self.assertNotIn("\r\n", comm_out.getvalue())

        period_out = io.StringIO()
        with redirect_stdout(period_out):
            period_lab(seed=13)
        self.assertIn("recovered XOR period: 101", period_out.getvalue())

    def test_amplification_and_parallel_speedup_models(self) -> None:
        amp = collect_amplification_rows(max_k=5)
        self.assertEqual(amp[0][0], 1)
        self.assertAlmostEqual(amp[1][1], 0.125)
        self.assertAlmostEqual(amp[1][2], 7 / 27)
        amdahl, brent = collect_parallel_speedup_rows()
        s10_p10_approx = next(r[2] for r in amdahl if r[0] == 0.10 and r[1] == 8)
        self.assertGreater(s10_p10_approx, 4.0)
        self.assertTrue(all(r[3] <= r[4] + 1e-12 for r in brent))

    def test_cli_all_generates_five_pdfs_and_lf_csvs(self) -> None:
        script = Path(__file__).resolve().parents[1] / "experiments" / "models.py"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "models"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "all",
                    "--trials",
                    "100",
                    "--seed",
                    "13",
                    "--output-dir",
                    str(out_dir),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Lab 3", proc.stdout)
            self.assertIn("grover_unknown", proc.stdout)
            self.assertIn(str(out_dir.resolve()), proc.stdout)
            expected_pdfs = [
                "amplification.pdf",
                "parallel_speedup.pdf",
                "communication_error.pdf",
                "grover_prob.pdf",
                "lab4_queries.pdf",
            ]
            for name in expected_pdfs:
                pdf = out_dir / name
                self.assertTrue(pdf.is_file(), f"Missing {name}")
                self.assertNotIn(b"/Subtype /Type3", pdf.read_bytes())
            csv_files = list(out_dir.glob("*.csv"))
            self.assertEqual(len(csv_files), 5)
            for csv_path in csv_files:
                self.assertNotIn(b"\r\n", csv_path.read_bytes())

    def test_plot_lab4_queries_uses_m_equals_1_series(self) -> None:
        rows = collect_quantum_rows()
        captured: list[object] = []

        def fake_save(figure, destination) -> None:
            captured.append((figure, destination))

        with patch.object(plot_style, "save_figure", side_effect=fake_save):
            plot_lab4_queries(rows, Path("unused.pdf"))

        self.assertEqual(len(captured), 1)
        figure, _ = captured[0]
        try:
            ax_success = figure.axes[1]
            series_by_label = {
                line.get_label(): list(line.get_ydata()) for line in ax_success.get_lines()
            }
            expected_random = [
                row[6] for row in rows if row[2] == 1 and row[3] == "random_distinct"
            ]
            expected_grover = [
                row[6] for row in rows if row[2] == 1 and row[3] == "grover_unknown"
            ]
            self.assertEqual(series_by_label["Random distinct"], expected_random)
            self.assertAlmostEqual(series_by_label["Random distinct"][0], 0.75)
            self.assertAlmostEqual(series_by_label["Random distinct"][-1], 683 / 1024)
            self.assertEqual(series_by_label["Grover unknown-M"], expected_grover)
        finally:
            plt.close(figure)


if __name__ == "__main__":
    unittest.main()

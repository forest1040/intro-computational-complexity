"""Unit tests for foundations.py (Chapters 2-12, Labs 1-2)."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.foundations import (  # noqa: E402
    bipartite_sparse_graph,
    build_word_index,
    check_small_graphs,
    clique_exists,
    clique_to_independent_set,
    count_all_pairs,
    count_insertion_comparisons,
    count_merge_comparisons,
    count_three_colorings,
    count_tree,
    independent_set_exists,
    independent_set_to_vertex_cover,
    insertion_sort,
    intro_coloring,
    intro_doubling,
    intro_knapsack,
    intro_prep,
    intro_sort,
    intro_two_color,
    knapsack_carried,
    knapsack_recomputed,
    lab_cost,
    merge_sort,
    reachable,
    reachable_matrix,
    recover_clique_assignment,
    recover_sat_assignment,
    satisfiable,
    satisfies,
    scan_word_pairs,
    shortest_tour,
    strip_three_colorable_graph,
    subset_growth,
    subset_sum_carried,
    subset_sum_recomputed,
    three_sat_to_clique,
    two_colorable_list,
    two_colorable_matrix,
    verify_knapsack,
    verify_subset_sum,
    verify_three_coloring,
    verify_vs_solve,
    vertex_cover,
)


class FoundationsTests(unittest.TestCase):
    def test_subset_sum_variants_and_verifier(self) -> None:
        values = (2, 3, 6)
        for target in range(0, 13):
            expected = target in {0, 2, 3, 5, 6, 8, 9, 11}
            self.assertEqual(subset_sum_recomputed(values, target), expected)
            self.assertEqual(subset_sum_carried(values, target), expected)
        self.assertTrue(verify_subset_sum(values, 5, (0, 1)))
        self.assertTrue(verify_subset_sum(values, 0, ()))
        self.assertFalse(verify_subset_sum(values, 4, (0, 0)))
        self.assertFalse(verify_subset_sum(values, 4, (0, -1)))
        self.assertFalse(verify_subset_sum(values, 2, (99,)))

    def test_tree_tour_and_lab_cost(self) -> None:
        self.assertEqual(count_tree(0), 1)
        self.assertEqual(count_tree(3), 15)
        weights = (
            (0, 1, 2, 3),
            (1, 0, 1, 2),
            (2, 1, 0, 1),
            (3, 2, 1, 0),
        )
        self.assertEqual(shortest_tour(weights), 6)
        self.assertEqual(lab_cost("recomputed", 4), (16, 64))
        self.assertEqual(lab_cost("carried", 4), (16, 15))
        self.assertEqual(lab_cost("tour", 4), (6, 24))

    def test_bfs_reachability_list_and_matrix(self) -> None:
        neighbors = [[1, 2], [3], [], []]
        matrix = [[j in neighbors[i] for j in range(4)] for i in range(4)]
        self.assertEqual(reachable(neighbors, 0, 3), (True, 3))
        self.assertEqual(reachable_matrix(matrix, 0, 3), (True, 12))

        isolated_neighbors = [[1], [2], [], []]
        isolated_matrix = [[j in isolated_neighbors[i] for j in range(4)] for i in range(4)]
        self.assertEqual(reachable(isolated_neighbors, 0, 3), (False, 2))
        self.assertEqual(reachable_matrix(isolated_matrix, 0, 3), (False, 12))

    def test_reduction_chain_and_witness_recovery(self) -> None:
        self.assertGreater(check_small_graphs(), 0)
        formula = ((1, 2, 3), (-1, 2, -3))
        self.assertTrue(satisfiable(formula))
        clique, threshold = three_sat_to_clique(formula)
        independent, minimum = clique_to_independent_set(clique, threshold)
        cover_graph, budget = independent_set_to_vertex_cover(independent, minimum)
        self.assertTrue(clique_exists(clique, threshold))
        self.assertTrue(independent_set_exists(independent, minimum))
        cover = vertex_cover(cover_graph, budget)
        self.assertIsNotNone(cover)
        assert cover is not None
        vertices = frozenset(range(clique[0]))
        recovered = recover_clique_assignment(formula, vertices - cover)
        self.assertTrue(satisfies(formula, recovered))

        assignment, calls = recover_sat_assignment(formula)
        self.assertIsNotNone(assignment)
        assert assignment is not None
        self.assertTrue(satisfies(formula, assignment))
        self.assertEqual(calls, 4)

        unsat = ((1, 1, 1), (-1, -1, -1))
        self.assertEqual(recover_sat_assignment(unsat), (None, 1))

        with self.assertRaises(ValueError):
            three_sat_to_clique(((1, 2),))
        with self.assertRaises(ValueError):
            recover_clique_assignment(formula, frozenset({0, 1}))

    def test_subset_growth_helper_writes_lf_csv_and_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            rows = subset_growth(out, min_n=8, max_n=10, repeat=1)
            self.assertEqual([r["size"] for r in rows], [8, 9, 10])
            csv_bytes = (out / "subset_growth.csv").read_bytes()
            self.assertNotIn(b"\r\n", csv_bytes)
            pdf = out / "subset_growth.pdf"
            self.assertTrue(pdf.is_file())
            self.assertNotIn(b"/Subtype /Type3", pdf.read_bytes())

    def test_cli_all_generates_five_pdfs_and_lf_csvs(self) -> None:
        script = Path(__file__).resolve().parents[1] / "experiments" / "foundations.py"
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "foundations"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "all",
                    "--output-dir",
                    str(out_dir),
                    "--subset-max",
                    "9",
                    "--tour-max",
                    "5",
                    "--repeat",
                    "1",
                    "--random-cases",
                    "5",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("doubling", proc.stdout)
            self.assertIn("preprocessing", proc.stdout)
            self.assertIn("Lab 1", proc.stdout)
            self.assertIn("Validated", proc.stdout)
            self.assertIn(str(out_dir.resolve()), proc.stdout)
            expected_pdfs = [
                "doubling.pdf",
                "subset_growth.pdf",
                "preprocessing.pdf",
                "lab1.pdf",
                "lab2_scaling.pdf",
            ]
            for name in expected_pdfs:
                pdf = out_dir / name
                self.assertTrue(pdf.is_file(), f"Missing {name}")
                self.assertNotIn(b"/Subtype /Type3", pdf.read_bytes())
            csv_files = list(out_dir.glob("*.csv"))
            self.assertGreaterEqual(len(csv_files), 6)
            for csv_path in csv_files:
                self.assertNotIn(b"\r\n", csv_path.read_bytes())

    def test_verify_vs_solve_helper_and_cli_intro_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "helper"
            out.mkdir(parents=True, exist_ok=True)
            rows = verify_vs_solve(out, min_n=8, max_n=10, repeat=1)
            self.assertEqual([r["size"] for r in rows], [8, 9, 10])
            self.assertEqual([r["solve_candidates"] for r in rows], [256, 512, 1024])
            self.assertEqual([r["verify_checks"] for r in rows], [8, 9, 10])
            self.assertLess(float(rows[-1]["verify_seconds"]), float(rows[-1]["solve_seconds"]))
            csv_bytes = (out / "verify-vs-solve.csv").read_bytes()
            self.assertNotIn(b"\r\n", csv_bytes)
            pdf = out / "verify_vs_solve.pdf"
            self.assertTrue(pdf.is_file())
            self.assertNotIn(b"/Subtype /Type3", pdf.read_bytes())

            cli_dir = Path(tmpdir) / "cli"
            script = Path(__file__).resolve().parents[1] / "experiments" / "foundations.py"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "intro_verify",
                    "--output-dir",
                    str(cli_dir),
                    "--repeat",
                    "1",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Subset Sum solve vs verify", proc.stdout)
            self.assertTrue((cli_dir / "verify-vs-solve.csv").is_file())
            self.assertTrue((cli_dir / "verify_vs_solve.pdf").is_file())

    def test_sorting_variants_and_counts(self) -> None:
        self.assertEqual(insertion_sort([]), [])
        self.assertEqual(merge_sort([]), [])
        self.assertEqual(insertion_sort([7]), [7])
        self.assertEqual(merge_sort([7]), [7])

        sample = [3, 1, 2, 1]
        original = list(sample)
        self.assertEqual(insertion_sort(sample), [1, 1, 2, 3])
        self.assertEqual(merge_sort(sample), [1, 1, 2, 3])
        self.assertEqual(sample, original)

        for n, expected_ins, expected_mrg in [
            (4, 6, 4),
            (8, 28, 12),
            (16, 120, 32),
            (32, 496, 80),
            (64, 2016, 192),
        ]:
            rev = list(range(n, 0, -1))
            s1, c1 = count_insertion_comparisons(rev)
            s2, c2 = count_merge_comparisons(rev)
            self.assertEqual(s1, list(range(1, n + 1)))
            self.assertEqual(s2, list(range(1, n + 1)))
            self.assertEqual(c1, expected_ins)
            self.assertEqual(c2, expected_mrg)

        asc = list(range(1, 9))
        self.assertEqual(count_insertion_comparisons(asc), (asc, 7))
        self.assertEqual(count_merge_comparisons(asc), (asc, 12))

    def test_intro_sort_helper_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "helper"
            out.mkdir(parents=True, exist_ok=True)
            rows = intro_sort(out, sizes=[8, 16, 32], repeat=1)
            self.assertEqual([r["size"] for r in rows], [8, 16, 32])
            self.assertEqual([r["insertion_comparisons"] for r in rows], [28, 120, 496])
            self.assertEqual([r["merge_comparisons"] for r in rows], [12, 32, 80])
            csv_bytes = (out / "sort-benchmark.csv").read_bytes()
            self.assertNotIn(b"\r\n", csv_bytes)
            self.assertTrue((out / "sort-environment.json").is_file())
            for pdf_name in ("sort_comparisons.pdf", "sort_timings.pdf"):
                pdf = out / pdf_name
                self.assertTrue(pdf.is_file())
                self.assertNotIn(b"/Subtype /Type3", pdf.read_bytes())

            cli_dir = Path(tmpdir) / "cli"
            script = Path(__file__).resolve().parents[1] / "experiments" / "foundations.py"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "intro_sort",
                    "--output-dir",
                    str(cli_dir),
                    "--repeat",
                    "1",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Insertion Sort vs Merge Sort", proc.stdout)
            self.assertTrue((cli_dir / "sort-benchmark.csv").is_file())
            self.assertTrue((cli_dir / "sort_comparisons.pdf").is_file())
            self.assertTrue((cli_dir / "sort_timings.pdf").is_file())

    def test_intro_doubling_and_prep_and_knapsack(self) -> None:
        self.assertEqual(count_all_pairs([1, 2, 3, 4]), 6)
        weights = (2, 3, 5)
        values = (12, 18, 28)
        self.assertTrue(knapsack_recomputed(weights, values, 5, 30))
        self.assertTrue(knapsack_carried(weights, values, 5, 30))
        self.assertFalse(knapsack_recomputed(weights, values, 5, 31))
        self.assertFalse(knapsack_carried(weights, values, 5, 31))
        self.assertTrue(verify_knapsack(weights, values, 5, 30, (0, 1)))
        self.assertFalse(verify_knapsack(weights, values, 5, 30, (0, 2)))  # overweight
        self.assertFalse(verify_knapsack(weights, values, 5, 30, (0, 0)))  # duplicate

        pairs = [("w00001", 1), ("w00002", 2)]
        idx = build_word_index(pairs)
        self.assertEqual(idx.get("w00002"), 2)
        self.assertIsNone(scan_word_pairs(pairs, "missing"))

        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            d_rows = intro_doubling(out)
            self.assertEqual([r["constant"] for r in d_rows], [1] * len(d_rows))
            self.assertTrue((out / "intro-doubling.csv").is_file())
            self.assertNotIn(b"\r\n", (out / "intro-doubling.csv").read_bytes())
            self.assertNotIn(b"/Subtype /Type3", (out / "intro_doubling.pdf").read_bytes())

            g_rows, b_rows = intro_knapsack(out, min_n=8, max_n=10, repeat=1)
            self.assertEqual([r["size"] for r in g_rows], [8, 9, 10])
            self.assertTrue(any(r["budget_seconds"] == 1 for r in b_rows))
            self.assertNotIn(b"/Subtype /Type3", (out / "intro_knapsack_growth.pdf").read_bytes())
            self.assertNotIn(b"/Subtype /Type3", (out / "intro_knapsack_budget.pdf").read_bytes())

            p_rows = intro_prep(out, sizes=[64, 128])
            self.assertEqual(len(p_rows), 12)
            self.assertNotIn(b"/Subtype /Type3", (out / "intro_prep.pdf").read_bytes())

    def test_intro_two_color_and_coloring_and_intro_all_cli(self) -> None:
        adj, matrix = bipartite_sparse_graph(8)
        c1 = two_colorable_list(adj)
        c2 = two_colorable_matrix(matrix)
        self.assertIsNotNone(c1)
        self.assertIsNotNone(c2)
        for u, nbrs in enumerate(adj):
            for v in nbrs:
                self.assertNotEqual(c1[u], c1[v])
                self.assertNotEqual(c2[u], c2[v])
        # Triangle is not 2-colorable
        tri_adj = [[1, 2], [0, 2], [0, 1]]
        tri_mat = [[0, 1, 1], [1, 0, 1], [1, 1, 0]]
        self.assertIsNone(two_colorable_list(tri_adj))
        self.assertIsNone(two_colorable_matrix(tri_mat))

        g6 = strip_three_colorable_graph(6)
        cert6 = tuple(i % 3 for i in range(6))
        self.assertTrue(verify_three_coloring(g6, cert6))
        self.assertFalse(verify_three_coloring(g6, (0,) * 6))
        self.assertEqual(count_three_colorings(g6), 6)  # 3! permutations of colors

        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            tc_rows = intro_two_color(out, sizes=[16, 32], repeat=1)
            self.assertEqual([r["vertices"] for r in tc_rows], [16, 32])
            self.assertTrue((out / "intro-two-color.csv").is_file())

            col_rows = intro_coloring(out, sizes=[4, 6], repeat=1)
            self.assertEqual([r["solve_candidates"] for r in col_rows], [81, 729])
            self.assertNotIn(b"/Subtype /Type3", (out / "intro_coloring_verify.pdf").read_bytes())

            cli_dir = out / "cli_all"
            script = Path(__file__).resolve().parents[1] / "experiments" / "foundations.py"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "intro_all",
                    "--output-dir",
                    str(cli_dir),
                    "--repeat",
                    "1",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Intro Chapter 1", proc.stdout)
            self.assertIn("Intro Chapter 6", proc.stdout)
            for fname in (
                "sort_comparisons.pdf",
                "sort_timings.pdf",
                "intro_doubling.pdf",
                "intro_knapsack_growth.pdf",
                "intro_knapsack_budget.pdf",
                "intro_prep.pdf",
                "intro-two-color.csv",
                "intro_coloring_verify.pdf",
            ):
                self.assertTrue((cli_dir / fname).is_file(), fname)

    def test_knapsack_and_prep_defensive_edge_cases(self) -> None:
        from experiments.foundations import _max_size_within_budget

        for fn in (knapsack_recomputed, knapsack_carried):
            with self.assertRaises(ValueError):
                fn((1, 2), (10,), 5, 10)
        with self.assertRaises(ValueError):
            verify_knapsack((1, 2), (10,), 5, 10, (0,))

        self.assertEqual(
            _max_size_within_budget(10, 10.0, lambda n: n, budget_seconds=0.1),
            (0, 0.0),
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            rows = intro_prep(out, sizes=[64])
            self.assertEqual(len(rows), 6)
            self.assertTrue((out / "intro_prep.pdf").is_file())


if __name__ == "__main__":
    unittest.main()

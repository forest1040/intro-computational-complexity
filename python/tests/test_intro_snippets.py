"""Regression tests for standalone Python snippets from the entry book."""

import contextlib
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments import foundations  # noqa: E402

# Embedded verbatim snippets synced from the manuscript during export.
SNIPPETS: dict[tuple[str, str], str] = {
    ('part1.tex', 'def insertion_sort'): 'def insertion_sort(cards):\n    result = list(cards)\n    for i in range(1, len(result)):\n        card = result[i]\n        j = i - 1\n        while j >= 0 and result[j] > card:\n            result[j + 1] = result[j]\n            j -= 1\n        result[j + 1] = card\n    return result\n',
    ('part1.tex', 'def count_matching_pairs'): 'def count_matching_pairs(values):\n    size = len(values)\n    matches = 0\n    for i in range(size):\n        for j in range(i + 1, size):\n            if values[i] == values[j]:\n                matches += 1\n    return matches\n',
    ('part1.tex', 'def knapsack_carried'): 'def knapsack_carried(weights, values, capacity, target_value):\n    def search(index, total_w, total_v):\n        if index == len(weights):\n            return total_w <= capacity and total_v >= target_value\n        return search(index + 1, total_w, total_v) or search(\n            index + 1,\n            total_w + weights[index],\n            total_v + values[index],\n        )\n\n    return search(0, 0, 0)\n',
    ('part1.tex', 'def fib_memo'): 'def fib_memo(n, memo=None):\n    if memo is None:\n        memo = {}\n    if n <= 1:\n        return n\n    if n not in memo:\n        memo[n] = fib_memo(n - 1, memo) + fib_memo(n - 2, memo)\n    return memo[n]\n',
    ('part1.tex', 'def build_word_index'): 'def build_word_index(pairs):\n    return {word: value for word, value in pairs}\n\ndef scan_word_pairs(pairs, target):\n    for word, value in pairs:\n        if word == target:\n            return value\n    return None\n',
    ('part1.tex', 'def hybrid_lookup'): 'def hybrid_lookup(index, recent_pairs, target):\n    if target in index:\n        return index[target]\n    return scan_word_pairs(recent_pairs, target)\n',
    ('part2.tex', 'def min_cost_by_decision'): 'def min_cost_by_decision(is_ok, low, high):\n    while low < high:\n        mid = (low + high) // 2\n        if is_ok(mid):\n            high = mid\n        else:\n            low = mid + 1\n    return low\n',
    ('part2.tex', 'def verify_three_coloring'): 'def verify_three_coloring(graph, coloring):\n    size, edges = graph\n    if len(coloring) != size:\n        return False\n    for color in coloring:\n        if color not in (0, 1, 2):\n            return False\n    for u, v in edges:\n        if coloring[u] == coloring[v]:\n            return False\n    return True\n',
    ('part2.tex', 'def trace_colorings'): 'def trace_colorings(size, edges):\n    results = []\n\n    def dfs(node, chosen):\n        if node == size:\n            if all(chosen[u] != chosen[v] for u, v in edges):\n                results.append(chosen)\n            return\n        for color in (0, 1, 2):\n            dfs(node + 1, chosen + (color,))\n\n    dfs(0, ())\n    return results\n',
    ('part2.tex', 'def solve_is_via_vc'): 'def solve_is_via_vc(graph, k):\n    vc_graph, budget = independent_set_to_vertex_cover(graph, k)\n    return vertex_cover(vc_graph, budget) is not None\n',
    ('part2.tex', 'def solve_clique_via_vc'): 'def solve_clique_via_vc(graph, k):\n    is_graph, is_k = clique_to_independent_set(graph, k)\n    vc_graph, budget = independent_set_to_vertex_cover(is_graph, is_k)\n    return vertex_cover(vc_graph, budget) is not None\n',
    ('part2.tex', 'def pack_boxes'): 'def pack_boxes(weights, capacity):\n    boxes = []\n    for w in weights:\n        placed = False\n        for i in range(len(boxes)):\n            if boxes[i] + w <= capacity:\n                boxes[i] += w\n                placed = True\n                break\n        if not placed:\n            boxes.append(w)\n    return boxes\n',
    ('part3.tex', 'def grover_step'): 'def grover_step(amps, target):\n    n = len(amps)\n    marked = []\n    total = 0.0\n    for i in range(n):\n        if i == target:\n            val = -amps[i]\n        else:\n            val = amps[i]\n        marked.append(val)\n        total += val\n    mean = total / n\n    result = []\n    for val in marked:\n        result.append(2 * mean - val)\n    return result\n\namps = [0.5, 0.5, 0.5, 0.5]  # N=4 の均等状態 (確率は各 0.25)\nafter = grover_step(amps, 2)  # 結果は [0.0, 0.0, 1.0, 0.0]\n',
    ('part3.tex', 'def factor_from_period'): 'import math\n\ndef factor_from_period(n, a):\n    if n <= 1 or math.gcd(a, n) != 1:\n        return None\n    # 教材用：本来の量子計算（QFT）の代わりに余りを順に調べて周期 r を求める\n    x, r = a % n, 1\n    while x != 1:\n        x, r = (x * a) % n, r + 1\n    # ここから下が、量子側で周期 r が分かった後の Shor の古典後処理\n    if r % 2 != 0:\n        return None\n    mid = pow(a, r // 2, n)  # a^(r//2) を n で割った余り\n    if mid == n - 1:\n        return None\n    return r, math.gcd(mid - 1, n), math.gcd(mid + 1, n)\n\nassert factor_from_period(35, 4) == (6, 7, 5) and factor_from_period(33, 5) == (10, 11, 3)\nassert factor_from_period(35, 34) is None and factor_from_period(1, 2) is None\n',
}


def exec_intro_snippet(
    tex_filename: str, marker: str, globals_dict: dict[str, object] | None = None
) -> tuple[dict[str, object], str]:
    """Compile and execute an embedded snippet cleanly."""
    source = SNIPPETS[(tex_filename, marker)]
    namespace: dict[str, object] = dict(globals_dict or {})
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(source, f"{tex_filename}:{marker}", "exec"), namespace)
    return namespace, buf.getvalue()


class IntroBookSnippetTests(unittest.TestCase):
    def test_ch01_insertion_sort_snippet(self) -> None:
        ns, _ = exec_intro_snippet("part1.tex", "def insertion_sort")
        fn = ns["insertion_sort"]
        cards = [8, 7, 6, 5, 4, 3, 2, 1]
        self.assertEqual(fn(cards), [1, 2, 3, 4, 5, 6, 7, 8])
        self.assertEqual(cards, [8, 7, 6, 5, 4, 3, 2, 1])
        self.assertEqual(fn([3, 1, 2, 1]), [1, 1, 2, 3])
        self.assertEqual(fn([]), [])

    def test_ch02_count_matching_pairs_snippet(self) -> None:
        ns, _ = exec_intro_snippet("part1.tex", "def count_matching_pairs")
        fn = ns["count_matching_pairs"]
        self.assertEqual(fn([0, 2, 4, 6]), 0)
        self.assertEqual(fn([1, 2, 1, 3, 2]), 2)
        self.assertEqual(fn([7, 7, 7, 7]), 6)

    def test_ch03_knapsack_carried_and_fib_memo_snippets(self) -> None:
        ns_ks, _ = exec_intro_snippet("part1.tex", "def knapsack_carried")
        ks_fn = ns_ks["knapsack_carried"]
        self.assertTrue(ks_fn((2, 3, 5), (12, 18, 28), 5, 30))
        self.assertFalse(ks_fn((2, 3, 5), (12, 18, 28), 5, 31))

        ns, _ = exec_intro_snippet("part1.tex", "def fib_memo")
        fn = ns["fib_memo"]
        self.assertEqual(fn(0), 0)
        self.assertEqual(fn(5), 5)
        self.assertEqual(fn(10), 55)

    def test_ch04_dict_prep_and_hybrid_lookup_snippets(self) -> None:
        ns_prep, _ = exec_intro_snippet("part1.tex", "def build_word_index")
        build_fn = ns_prep["build_word_index"]
        scan_fn = ns_prep["scan_word_pairs"]
        pairs = [("alice", 10), ("bob", 25)]
        index = build_fn(pairs)
        self.assertEqual(index, {"alice": 10, "bob": 25})
        self.assertEqual(scan_fn(pairs, "bob"), 25)
        self.assertIsNone(scan_fn(pairs, "carol"))

        ns_hyb, _ = exec_intro_snippet(
            "part1.tex",
            "def hybrid_lookup",
            {"scan_word_pairs": scan_fn},
        )
        hyb_fn = ns_hyb["hybrid_lookup"]
        self.assertEqual(hyb_fn(index, [("carol", 30)], "alice"), 10)
        self.assertEqual(hyb_fn(index, [("carol", 30)], "carol"), 30)
        self.assertIsNone(hyb_fn(index, [("carol", 30)], "dave"))

    def test_ch05_min_cost_by_decision_snippet(self) -> None:
        ns, _ = exec_intro_snippet("part2.tex", "def min_cost_by_decision")
        fn = ns["min_cost_by_decision"]
        self.assertEqual(fn(lambda k: k >= 43, 0, 120), 43)
        self.assertEqual(fn(lambda k: k >= 0, 0, 10), 0)

    def test_ch06_three_coloring_verifier_and_tracer_snippets(self) -> None:
        ns_v, _ = exec_intro_snippet("part2.tex", "def verify_three_coloring")
        v_fn = ns_v["verify_three_coloring"]
        graph = (4, [(0, 1), (0, 2), (1, 2), (1, 3), (2, 3)])
        self.assertTrue(v_fn(graph, (0, 1, 2, 0)))
        self.assertFalse(v_fn(graph, (0, 1, 2, 1)))
        self.assertFalse(v_fn(graph, (0, 1, 1, 2)))
        self.assertFalse(v_fn(graph, (0, 1, 2, 3)))
        self.assertFalse(v_fn(graph, (0, 1, 2)))

        ns_t, _ = exec_intro_snippet("part2.tex", "def trace_colorings")
        t_fn = ns_t["trace_colorings"]
        self.assertEqual(len(t_fn(3, [(0, 1), (1, 2)])), 12)
        k4 = [(i, j) for i in range(4) for j in range(i + 1, 4)]
        self.assertEqual(t_fn(4, k4), [])

    def test_ch07_reduction_wrapper_snippets(self) -> None:
        ctx = {
            "Graph": foundations.Graph,
            "independent_set_to_vertex_cover": foundations.independent_set_to_vertex_cover,
            "clique_to_independent_set": foundations.clique_to_independent_set,
            "vertex_cover": foundations.vertex_cover,
        }
        ns_is, _ = exec_intro_snippet("part2.tex", "def solve_is_via_vc", ctx)
        ns_cl, _ = exec_intro_snippet("part2.tex", "def solve_clique_via_vc", ctx)
        graph = (4, frozenset({(0, 1), (1, 2), (1, 3), (2, 3)}))
        self.assertTrue(ns_is["solve_is_via_vc"](graph, 2))
        self.assertFalse(ns_is["solve_is_via_vc"](graph, 3))
        self.assertTrue(ns_cl["solve_clique_via_vc"](graph, 3))
        self.assertFalse(ns_cl["solve_clique_via_vc"](graph, 4))

    def test_ch09_pack_boxes_snippet(self) -> None:
        ns, _ = exec_intro_snippet("part2.tex", "def pack_boxes")
        fn = ns["pack_boxes"]
        self.assertEqual(fn([4, 4, 6, 6], 10), [8, 6, 6])
        self.assertEqual(fn([6, 4, 5, 5], 10), [10, 10])
        self.assertEqual(fn([2, 2, 2, 2, 6, 6], 10), [8, 6, 6])

    def test_ch10_signed_amplitude_grover_snippet(self) -> None:
        ns, _ = exec_intro_snippet("part3.tex", "def grover_step")
        after = [round(a * a, 6) for a in ns["after"]]
        self.assertEqual(after, [0.0, 0.0, 1.0, 0.0])
        step_fn = ns["grover_step"]
        amps = [1.0 / (8**0.5)] * 8
        for _ in range(2):
            amps = step_fn(amps, 0)
        self.assertAlmostEqual(amps[0] ** 2, 121.0 / 128.0, places=6)

    def test_ch11_factor_from_period_snippet(self) -> None:
        ns, _ = exec_intro_snippet("part3.tex", "def factor_from_period")
        fn = ns["factor_from_period"]
        self.assertEqual(fn(35, 4), (6, 7, 5))
        self.assertEqual(fn(33, 5), (10, 11, 3))
        self.assertEqual(fn(21, 2), (6, 7, 3))
        self.assertIsNone(fn(35, 34))
        self.assertIsNone(fn(35, 11))
        # Non-coprime and n <= 1 inputs must return None cleanly.
        self.assertIsNone(fn(35, 5))
        self.assertIsNone(fn(1, 2))


if __name__ == "__main__":
    unittest.main()

"""Run the doubling, preprocessing, exhaustive search, and reduction experiments."""

import argparse
import csv
from collections import deque
from collections.abc import Callable
from itertools import combinations, permutations, product
import json
from math import factorial
from pathlib import Path
import platform
from random import Random
from statistics import median
from time import perf_counter
from timeit import Timer
from typing import Literal

if __package__:
    from . import plot_style, search as search_experiment
else:
    import plot_style
    import search as search_experiment


Graph = tuple[int, frozenset[tuple[int, int]]]
Formula = tuple[tuple[int, ...], ...]
Variant = Literal["carried", "recomputed", "tour"]
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output" / "foundations"
DEFAULT_INTRO_SORT_SIZES = [8, 16, 24, 32, 48, 64, 128, 256, 512, 1024]


def save_csv(destination: Path, rows: list[dict]) -> None:
    with destination.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def doubling(output: Path) -> list[dict[str, int]]:
    rows = []
    for size in [8, 16, 32, 64, 128, 256, 512]:
        values = list(range(0, 2 * size, 2))
        key = search_experiment.missing_key(size)
        pair_checks = 0
        for i in range(size):
            for j in range(i + 1, size):
                _ = values[i] == values[j]
                pair_checks += 1
        rows.append({
            "size": size,
            "linear": search_experiment.count_linear_comparisons(values, key)[1],
            "binary": search_experiment.count_binary_comparisons(values, key)[1],
            "pairs": pair_checks,
        })
    save_csv(output / "doubling.csv", rows)
    figure, axes_pair = plot_style.new_figure(1, 2, figsize=(8.2, 3.5))
    styles = [
        ("linear", "Linear search", "o-", plot_style.NAVY),
        ("binary", "Binary search", "s--", plot_style.TEAL),
        ("pairs", "All pairs", "^:", plot_style.AMBER),
    ]
    sizes = [row["size"] for row in rows]
    for axes, plot_kind, title in zip(
        axes_pair, ("plot", "loglog"), ("Linear scale", "Log-log scale"), strict=True
    ):
        for metric, label, fmt, color in styles:
            getattr(axes, plot_kind)(
                sizes, [row[metric] for row in rows], fmt, color=color, label=label
            )
        plot_style.style_axes(
            axes, title=title, xlabel="Input length", ylabel="Comparisons", legend=True
        )
    plot_style.save_figure(figure, output / "doubling.pdf")
    return rows


def median_seconds(function: Callable, repeat: int, number: int) -> float:
    return median(Timer(function).repeat(repeat=repeat, number=number)) / number


def preprocessing(output: Path) -> list[dict[str, int | float | None]]:
    rows = []
    for size in [128, 1024, 8192]:
        values = list(range(0, 2 * size, 2))
        key = search_experiment.missing_key(size)
        Random(2026).shuffle(values)
        ordered = sorted(values)
        sorting = median_seconds(lambda: sorted(values), 5, 100)
        linear = median_seconds(lambda: search_experiment.linear_search(values, key), 5, 100)
        binary = median_seconds(lambda: search_experiment.binary_search(ordered, key), 5, 100)
        crossing = sorting / (linear - binary) if linear > binary else None
        for queries in [1, 2, 4, 8, 16, 32, 64, 128]:
            rows.append({
                "size": size,
                "queries": queries,
                "sort_seconds": sorting,
                "linear_seconds_per_query": linear,
                "binary_seconds_per_query": binary,
                "linear_total_seconds": queries * linear,
                "indexed_total_seconds": sorting + queries * binary,
                "crossing_queries": crossing,
            })
    save_csv(output / "preprocessing.csv", rows)
    figure, axes_row = plot_style.new_figure(1, 3, figsize=(9.6, 3.4))
    for axes, size in zip(axes_row, [128, 1024, 8192], strict=True):
        series = [row for row in rows if row["size"] == size]
        x = [row["queries"] for row in series]
        axes.plot(
            x,
            [row["linear_total_seconds"] for row in series],
            "o-",
            color=plot_style.NAVY,
            label="Linear",
        )
        axes.plot(
            x,
            [row["indexed_total_seconds"] for row in series],
            "s--",
            color=plot_style.TEAL,
            label="Sort + binary",
        )
        plot_style.style_axes(
            axes, title=f"n = {size}", xlabel="Queries", ylabel="Seconds", legend=True
        )
    plot_style.save_figure(figure, output / "preprocessing.pdf")
    return rows


def subset_sum_recomputed(values: tuple[int, ...], target: int) -> bool:
    for choices in product((0, 1), repeat=len(values)):
        if sum(value * choice for value, choice in zip(values, choices)) == target:
            return True
    return False


def subset_sum_carried(values: tuple[int, ...], target: int) -> bool:
    def search(index: int, total: int) -> bool:
        if index == len(values):
            return total == target
        return search(index + 1, total) or search(index + 1, total + values[index])

    return search(0, 0)


def verify_subset_sum(values: tuple[int, ...], target: int, indices: tuple[int, ...]) -> bool:
    if len(indices) > len(values):
        return False
    seen = set()
    for index in indices:
        if not 0 <= index < len(values) or index in seen:
            return False
        seen.add(index)
    return sum(values[index] for index in indices) == target


def count_tree(depth: int) -> int:
    if depth == 0:
        return 1
    return 1 + count_tree(depth - 1) + count_tree(depth - 1)


def shortest_tour(weights: tuple[tuple[int, ...], ...]) -> int:
    return min(
        sum(weights[start][end] for start, end in zip((0,) + order, order + (0,)))
        for order in permutations(range(1, len(weights)))
    )


def lab_cost(variant: Variant, size: int) -> tuple[int, int]:
    if variant == "recomputed":
        return 2**size, size * 2**size
    if variant == "carried":
        return 2**size, 2**size - 1
    candidates = factorial(size - 1)
    return candidates, candidates * size


def lab_measure(variant: Variant, size: int, repeat: int) -> float:
    if variant == "tour":
        weights = tuple(tuple(abs(i - j) for j in range(size)) for i in range(size))
        return median_seconds(lambda: shortest_tour(weights), repeat, 1)
    values = (2,) * size
    solve = subset_sum_carried if variant == "carried" else subset_sum_recomputed
    return median_seconds(lambda: solve(values, 1), repeat, 1)


def subset_growth(
    output: Path, min_n: int = 8, max_n: int = 18, repeat: int = 3
) -> list[dict[str, int | float]]:
    """Measure Chapter 3 subset sum recomputed vs carried variants for n=8..18."""
    rows: list[dict[str, int | float]] = []
    for size in range(min_n, max_n + 1):
        _, recomputed_ops = lab_cost("recomputed", size)
        _, carried_ops = lab_cost("carried", size)
        recomputed_s = lab_measure("recomputed", size, repeat)
        carried_s = lab_measure("carried", size, repeat)
        rows.append(
            {
                "size": size,
                "candidates": 2**size,
                "recomputed_operations": recomputed_ops,
                "carried_operations": carried_ops,
                "recomputed_seconds": recomputed_s,
                "carried_seconds": carried_s,
            }
        )
    save_csv(output / "subset_growth.csv", rows)
    figure, (ax_ops, ax_time) = plot_style.new_figure(1, 2, figsize=(8.8, 3.5))
    sizes = [row["size"] for row in rows]
    ax_ops.semilogy(
        sizes,
        [row["recomputed_operations"] for row in rows],
        "s--",
        color=plot_style.AMBER,
        label=r"Recomputed ($n \cdot 2^n$)",
    )
    ax_ops.semilogy(
        sizes,
        [row["carried_operations"] for row in rows],
        "o-",
        color=plot_style.NAVY,
        label=r"Carried ($2^n - 1$)",
    )
    plot_style.style_axes(
        ax_ops,
        title="Operation counts",
        xlabel="Number of items (n)",
        ylabel="Operations",
        legend=True,
    )
    ax_time.semilogy(
        sizes,
        [row["recomputed_seconds"] for row in rows],
        "s--",
        color=plot_style.AMBER,
        label="subset_sum_recomputed",
    )
    ax_time.semilogy(
        sizes,
        [row["carried_seconds"] for row in rows],
        "o-",
        color=plot_style.NAVY,
        label="subset_sum_carried",
    )
    plot_style.style_axes(
        ax_time,
        title="Measured runtime",
        xlabel="Number of items (n)",
        ylabel="Median time (s)",
        legend=True,
    )
    plot_style.save_figure(figure, output / "subset_growth.pdf")
    return rows


def insertion_sort(cards: list[int]) -> list[int]:
    """Return a newly sorted copy using insertion sort (non-destructive)."""
    result = list(cards)
    for i in range(1, len(result)):
        card = result[i]
        j = i - 1
        while j >= 0 and result[j] > card:
            result[j + 1] = result[j]
            j -= 1
        result[j + 1] = card
    return result


def count_insertion_comparisons(cards: list[int]) -> tuple[list[int], int]:
    """Return sorted copy and exact number of card-to-card comparisons in insertion sort."""
    result = list(cards)
    comparisons = 0
    for i in range(1, len(result)):
        card = result[i]
        j = i - 1
        while j >= 0:
            comparisons += 1
            if result[j] > card:
                result[j + 1] = result[j]
                j -= 1
            else:
                break
        result[j + 1] = card
    return result, comparisons


def _merge_sorted_plain(left: list[int], right: list[int]) -> list[int]:
    merged: list[int] = []
    i = 0
    j = 0
    len_left = len(left)
    len_right = len(right)
    while i < len_left and j < len_right:
        if left[i] <= right[j]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    if i < len_left:
        merged.extend(left[i:])
    if j < len_right:
        merged.extend(right[j:])
    return merged


def _merge_sorted(left: list[int], right: list[int], count_ops: bool = False) -> tuple[list[int], int]:
    merged: list[int] = []
    comparisons = 0
    i = 0
    j = 0
    len_left = len(left)
    len_right = len(right)
    while i < len_left and j < len_right:
        if count_ops:
            comparisons += 1
        if left[i] <= right[j]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    if i < len_left:
        merged.extend(left[i:])
    if j < len_right:
        merged.extend(right[j:])
    return merged, comparisons


def merge_sort(values: list[int]) -> list[int]:
    """Return a newly sorted copy using top-down binary merge sort."""
    n = len(values)
    if n <= 1:
        return list(values)
    mid = n // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return _merge_sorted_plain(left, right)


def count_merge_comparisons(values: list[int]) -> tuple[list[int], int]:
    """Return sorted copy and exact number of key comparisons in merge sort."""
    n = len(values)
    if n <= 1:
        return list(values), 0
    mid = n // 2
    left, left_cmp = count_merge_comparisons(values[:mid])
    right, right_cmp = count_merge_comparisons(values[mid:])
    merged, merge_cmp = _merge_sorted(left, right, count_ops=True)
    return merged, left_cmp + right_cmp + merge_cmp


def _save_intro_sort_plot(
    rows: list[dict[str, int | float]],
    ins_key: str,
    mrg_key: str,
    title: str,
    ylabel: str,
    destination: Path,
) -> None:
    figure, axes = plot_style.new_figure(figsize=(6.0, 3.4))
    sizes = [int(row["size"]) for row in rows]
    axes.loglog(
        sizes,
        [float(row[ins_key]) for row in rows],
        "o-",
        color=plot_style.NAVY,
        label="Insertion sort",
    )
    axes.loglog(
        sizes,
        [float(row[mrg_key]) for row in rows],
        "s--",
        color=plot_style.TEAL,
        label="Merge sort",
    )
    plot_style.style_axes(
        axes,
        title=title,
        xlabel="Number of cards (n)",
        ylabel=ylabel,
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def intro_sort(
    output: Path, sizes: list[int] | None = None, repeat: int = 7
) -> list[dict[str, int | float]]:
    """Compare insertion sort vs merge sort on reversed decks (Intro Chapter 1)."""
    target_sizes = list(sizes) if sizes is not None else list(DEFAULT_INTRO_SORT_SIZES)
    rows: list[dict[str, int | float]] = []
    for size in target_sizes:
        cards = list(range(size, 0, -1))
        expected = list(range(1, size + 1))
        ins_sorted, ins_cmp = count_insertion_comparisons(cards)
        mrg_sorted, mrg_cmp = count_merge_comparisons(cards)
        if (
            insertion_sort(cards) != expected
            or merge_sort(cards) != expected
            or ins_sorted != expected
            or mrg_sorted != expected
        ):
            raise RuntimeError(f"Sort output mismatch at n={size}")

        number = 200 if size <= 64 else (40 if size <= 256 else 5)
        ins_us = median_seconds(lambda c=cards: insertion_sort(c), repeat, number) * 1e6
        mrg_us = median_seconds(lambda c=cards: merge_sort(c), repeat, number) * 1e6
        rows.append(
            {
                "size": size,
                "insertion_comparisons": ins_cmp,
                "merge_comparisons": mrg_cmp,
                "insertion_median_us": ins_us,
                "merge_median_us": mrg_us,
                "batch_number": number,
            }
        )

    save_csv(output / "sort-benchmark.csv", rows)
    environment = {
        "input": "list(range(size, 0, -1)) (reversed deck)",
        "sizes": target_sizes,
        "repeat": repeat,
        "batch_policy": "200 if size <= 64 else (40 if size <= 256 else 5)",
        "cpu": search_experiment.cpu_model(),
        "os": platform.platform(),
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
    }
    (output / "sort-environment.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _save_intro_sort_plot(
        rows,
        "insertion_comparisons",
        "merge_comparisons",
        "Card Sorting: Element Comparisons (Reversed Deck)",
        "Key comparisons",
        output / "sort_comparisons.pdf",
    )
    _save_intro_sort_plot(
        rows,
        "insertion_median_us",
        "merge_median_us",
        "Card Sorting: Wall-Clock Time (Reversed Deck)",
        r"Median time per sort ($\mu\mathrm{s}$)",
        output / "sort_timings.pdf",
    )
    return rows


def verify_vs_solve(
    output: Path, min_n: int = 8, max_n: int = 18, repeat: int = 3
) -> list[dict[str, int | float]]:
    """Compare Subset Sum exponential search vs polynomial verification for n=8..18."""
    rows: list[dict[str, int | float]] = []
    for size in range(min_n, max_n + 1):
        values = tuple(range(1, size + 1))
        target = sum(values)
        indices = tuple(range(size))
        if not subset_sum_carried(values, target):
            raise RuntimeError(f"Expected subset_sum_carried to find sum for n={size}")
        if not verify_subset_sum(values, target, indices):
            raise RuntimeError(f"Expected verify_subset_sum to accept full witness for n={size}")
        solve_s = median_seconds(lambda v=values, t=target: subset_sum_carried(v, t), repeat, 1)
        verify_number = 500
        verify_s = median_seconds(
            lambda v=values, t=target, idx=indices: verify_subset_sum(v, t, idx),
            repeat,
            verify_number,
        )
        rows.append(
            {
                "size": size,
                "solve_candidates": 2**size,
                "verify_checks": size,
                "solve_seconds": solve_s,
                "verify_seconds": verify_s,
                "speedup_ratio": solve_s / verify_s if verify_s > 0 else float("inf"),
            }
        )
    save_csv(output / "verify-vs-solve.csv", rows)

    figure, axes = plot_style.new_figure(figsize=(6.4, 3.6))
    sizes = [int(row["size"]) for row in rows]
    axes.semilogy(
        sizes,
        [float(row["solve_seconds"]) for row in rows],
        "o-",
        color=plot_style.NAVY,
        label=r"subset_sum_carried (solve, $O(2^n)$)",
    )
    axes.semilogy(
        sizes,
        [float(row["verify_seconds"]) for row in rows],
        "s--",
        color=plot_style.TEAL,
        label=r"verify_subset_sum (verify, $O(n)$)",
    )
    axes.set_xticks(sizes[::2] if len(sizes) > 6 else sizes)
    plot_style.style_axes(
        axes,
        title="Subset Sum: Solving vs Verifying a Witness",
        xlabel="Items (n)",
        ylabel="Median time (s)",
        legend=True,
    )
    plot_style.save_figure(figure, output / "verify_vs_solve.pdf")
    return rows


def lab1(
    output: Path, subset_max: int, tour_max: int, repeat: int, verify_near_one: bool
) -> list[dict[str, int | float | None]]:
    rows = []
    budgets = []
    variants: list[tuple[Variant, int, int]] = [
        ("carried", 8, subset_max), ("recomputed", 8, subset_max), ("tour", 4, tour_max)
    ]
    for variant, minimum, maximum in variants:
        for size in range(minimum, maximum + 1):
            candidates, operations = lab_cost(variant, size)
            elapsed = lab_measure(variant, size, repeat)
            rows.append({
                "variant": variant,
                "size": size,
                "candidates": candidates,
                "operations": operations,
                "elapsed_seconds": elapsed,
                "visited_nodes": 2 * candidates - 1 if variant == "carried" else None,
            })
        pilot_seconds_per_operation = elapsed / operations
        for budget in [1, 60, 3600]:
            predicted = minimum - 1
            while lab_cost(variant, predicted + 1)[1] * pilot_seconds_per_operation <= budget:
                predicted += 1
            estimate = lab_cost(variant, predicted)[1] * pilot_seconds_per_operation
            measured = None
            if verify_near_one and budget == 1 and predicted >= minimum:
                cap = 12 if variant == "tour" else 26
                if predicted <= cap:
                    measured = lab_measure(variant, predicted, 1)
            budgets.append({
                "variant": variant,
                "pilot_size": maximum,
                "pilot_seconds_per_operation": pilot_seconds_per_operation,
                "budget_seconds": budget,
                "predicted_size_at_most_budget": predicted,
                "predicted_seconds": estimate,
                "verified_seconds": measured,
            })
    save_csv(output / "lab1-measurements.csv", rows)
    save_csv(output / "lab1-predictions.csv", budgets)
    figure, axes_pair = plot_style.new_figure(1, 2, figsize=(8.8, 3.5))
    variant_styles = {
        "carried": ("o-", plot_style.NAVY),
        "recomputed": ("s--", plot_style.AMBER),
        "tour": ("^:", plot_style.TEAL),
    }
    ylabels = {
        "candidates": "Candidate count",
        "elapsed_seconds": "Median time (s)",
    }
    for axes, metric in zip(axes_pair, ("candidates", "elapsed_seconds"), strict=True):
        for variant, _, _ in variants:
            series = [row for row in rows if row["variant"] == variant]
            fmt, color = variant_styles[variant]
            axes.semilogy(
                [row["size"] for row in series],
                [row[metric] for row in series],
                fmt,
                color=color,
                label=variant,
            )
        plot_style.style_axes(
            axes, xlabel="Items or cities", ylabel=ylabels[metric], legend=True
        )
    plot_style.save_figure(figure, output / "lab1.pdf")
    return budgets


def reachable(neighbors: list[list[int]], source: int, target: int) -> tuple[bool, int]:
    visited = {source}
    queue = deque([source])
    checks = 0
    while queue:
        vertex = queue.popleft()
        if vertex == target:
            return True, checks
        for other in neighbors[vertex]:
            checks += 1
            if other not in visited:
                visited.add(other)
                queue.append(other)
    return False, checks


def reachable_matrix(matrix: list[list[bool]], source: int, target: int) -> tuple[bool, int]:
    visited = {source}
    queue = deque([source])
    checks = 0
    while queue:
        vertex = queue.popleft()
        if vertex == target:
            return True, checks
        for other, connected in enumerate(matrix[vertex]):
            checks += 1
            if connected and other not in visited:
                visited.add(other)
                queue.append(other)
    return False, checks


def decision_examples(output: Path) -> list[dict[str, int]]:
    rows = []
    for size in [4, 8, 16, 32, 64]:
        neighbors = [[i + 1] for i in range(size - 2)] + [[], []]
        matrix = [[j in neighbors[i] for j in range(size)] for i in range(size)]
        list_answer, list_checks = reachable(neighbors, 0, size - 1)
        matrix_answer, matrix_checks = reachable_matrix(matrix, 0, size - 1)
        if list_answer or matrix_answer:
            raise RuntimeError("The final vertex should be isolated")
        rows.append({
            "vertices": size,
            "edges": size - 2,
            "adjacency_list_checks": list_checks,
            "adjacency_matrix_checks": matrix_checks,
        })
    save_csv(output / "reachability.csv", rows)
    return rows


def clique_to_independent_set(graph: Graph, threshold: int) -> tuple[Graph, int]:
    size, edges = graph
    complement = frozenset(edge for edge in combinations(range(size), 2) if edge not in edges)
    return (size, complement), threshold


def independent_set_to_vertex_cover(graph: Graph, threshold: int) -> tuple[Graph, int]:
    return graph, graph[0] - threshold


def clique_exists(graph: Graph, threshold: int) -> bool:
    size, edges = graph
    if threshold <= 0:
        return True
    if threshold > size:
        return False
    return any(
        all(edge in edges for edge in combinations(vertices, 2))
        for vertices in combinations(range(size), threshold)
    )


def independent_set_exists(graph: Graph, threshold: int) -> bool:
    size, edges = graph
    if threshold <= 0:
        return True
    if threshold > size:
        return False
    return any(
        all(edge not in edges for edge in combinations(vertices, 2))
        for vertices in combinations(range(size), threshold)
    )


def vertex_cover(graph: Graph, budget: int) -> frozenset[int] | None:
    size, edges = graph
    for count in range(min(size, budget) + 1):
        for vertices in combinations(range(size), count):
            selected = frozenset(vertices)
            if all(u in selected or v in selected for u, v in edges):
                return selected
    return None


def variable_names(formula: Formula) -> list[int]:
    return sorted({abs(literal) for clause in formula for literal in clause})


def satisfies(formula: Formula, assignment: dict[int, bool]) -> bool:
    return all(
        any(assignment[abs(literal)] == (literal > 0) for literal in clause)
        for clause in formula
    )


def satisfiable(formula: Formula) -> bool:
    names = variable_names(formula)
    return any(
        satisfies(formula, dict(zip(names, values, strict=True)))
        for values in product((False, True), repeat=len(names))
    )


def recover_sat_assignment(
    formula: Formula, decide: Callable[[Formula], bool] = satisfiable
) -> tuple[dict[int, bool] | None, int]:
    calls = 1
    if not decide(formula):
        return None, calls
    assignment = {}
    restricted = formula
    for name in variable_names(formula):
        true_restriction = restricted + ((name,),)
        calls += 1
        if decide(true_restriction):
            assignment[name] = True
            restricted = true_restriction
        else:
            assignment[name] = False
            restricted += ((-name,),)
    return assignment, calls


def three_sat_to_clique(formula: Formula) -> tuple[Graph, int]:
    if any(len(clause) != 3 or 0 in clause for clause in formula):
        raise ValueError("Each clause must have three nonzero signed literals")
    occurrences = [(clause_index, literal) for clause_index, clause in enumerate(formula)
                   for literal in clause]
    edges = frozenset(
        (i, j) for i, j in combinations(range(len(occurrences)), 2)
        if occurrences[i][0] != occurrences[j][0] and occurrences[i][1] != -occurrences[j][1]
    )
    return (len(occurrences), edges), len(formula)


def recover_clique_assignment(formula: Formula, clique: frozenset[int]) -> dict[int, bool]:
    literals = [literal for clause in formula for literal in clause]
    if (
        len(clique) != len(formula)
        or any(not 0 <= vertex < len(literals) for vertex in clique)
        or len({vertex // 3 for vertex in clique}) != len(formula)
    ):
        raise ValueError("The clique must pick one literal occurrence per clause")
    assignment = dict.fromkeys(variable_names(formula), False)
    assigned = set()
    for vertex in clique:
        literal = literals[vertex]
        name, value = abs(literal), literal > 0
        if name in assigned and assignment[name] != value:
            raise ValueError("The chosen literals are inconsistent")
        assignment[name] = value
        assigned.add(name)
    return assignment


def check_small_graphs() -> int:
    checked = 0
    for size in range(5):
        possible_edges = list(combinations(range(size), 2))
        for choices in product((False, True), repeat=len(possible_edges)):
            graph = (size, frozenset(edge for edge, keep in zip(possible_edges, choices) if keep))
            for threshold in range(-1, size + 2):
                independent, minimum = clique_to_independent_set(graph, threshold)
                cover_graph, budget = independent_set_to_vertex_cover(independent, minimum)
                if not (
                    clique_exists(graph, threshold)
                    == independent_set_exists(independent, minimum)
                    == (vertex_cover(cover_graph, budget) is not None)
                ):
                    raise RuntimeError("Reduction disagrees on a small graph")
                checked += 1
    return checked


def lab2(output: Path, random_cases: int) -> list[dict[str, int | float]]:
    random = Random(2026)
    formulas: list[Formula] = [
        (), ((1, -1, 1),), ((1, 1, 1), (-1, -1, -1)), ((1, 2, 3), (-1, 2, -3)),
    ]
    literals = [-3, -2, -1, 1, 2, 3]
    for _ in range(random_cases):
        clauses = random.randint(1, 4)
        formulas.append(tuple(tuple(random.choices(literals, k=3)) for _ in range(clauses)))
    graph_cases = check_small_graphs()
    rows = []
    for index, formula in enumerate(formulas):
        start = perf_counter()
        clique, threshold = three_sat_to_clique(formula)
        after_clique = perf_counter()
        independent, minimum = clique_to_independent_set(clique, threshold)
        after_independent = perf_counter()
        cover_graph, budget = independent_set_to_vertex_cover(independent, minimum)
        after_cover_graph = perf_counter()
        cover = vertex_cover(cover_graph, budget)
        answer = satisfiable(formula)
        assignment, calls = recover_sat_assignment(formula)
        if not (
            answer == (cover is not None)
            == clique_exists(clique, threshold)
            == independent_set_exists(independent, minimum)
            == (assignment is not None)
        ):
            raise RuntimeError(f"Reduction disagrees on {formula!r}")
        if assignment is not None and cover is not None:
            vertices = frozenset(range(clique[0]))
            recovered = recover_clique_assignment(formula, vertices - cover)
            if not satisfies(formula, recovered) or not satisfies(formula, assignment):
                raise RuntimeError(f"Invalid witness for {formula!r}")

            chosen = set()
            for clause_index, clause in enumerate(formula):
                position = next(
                    i for i, literal in enumerate(clause)
                    if assignment[abs(literal)] == (literal > 0)
                )
                chosen.add(3 * clause_index + position)
            reconstructed_cover = vertices - chosen
            if len(reconstructed_cover) > budget or any(
                u not in reconstructed_cover and v not in reconstructed_cover
                for u, v in cover_graph[1]
            ):
                raise RuntimeError(f"Assignment did not produce a cover for {formula!r}")
        rows.append({
            "case": index,
            "clauses": len(formula),
            "variables": len(variable_names(formula)),
            "satisfiable": int(answer),
            "vertices": clique[0],
            "clique_edges": len(clique[1]),
            "cover_edges": len(cover_graph[1]),
            "cover_budget": budget,
            "minimum_cover_size": len(cover) if cover is not None else None,
            "sat_recovery_calls": calls,
            "clique_seconds": after_clique - start,
            "independent_set_seconds": after_independent - after_clique,
            "vertex_cover_seconds": after_cover_graph - after_independent,
        })
    save_csv(output / "lab2.csv", rows)
    scaling_rows = measure_lab2_scaling(repeat=3, number=10)
    save_csv(output / "lab2-scaling.csv", scaling_rows)
    plot_lab2_scaling(scaling_rows, output / "lab2_scaling.pdf")
    print(f"Validated {len(rows)} formulas and {graph_cases} graph-threshold pairs.")
    return scaling_rows


def measure_lab2_scaling(
    clause_counts: tuple[int, ...] = (1, 2, 4, 6, 8, 10, 12, 16, 20),
    repeat: int = 3,
    number: int = 10,
) -> list[dict[str, int | float]]:
    """Measure graph size and polynomial reduction runtime across clause counts."""
    rng = Random(2026)
    literals = [-3, -2, -1, 1, 2, 3]
    scaling_rows: list[dict[str, int | float]] = []
    for clauses in clause_counts:
        formula: Formula = tuple(tuple(rng.choices(literals, k=3)) for _ in range(clauses))
        clique, threshold = three_sat_to_clique(formula)
        independent, minimum = clique_to_independent_set(clique, threshold)
        cover_graph, _ = independent_set_to_vertex_cover(independent, minimum)

        def run_reduction(f: Formula = formula) -> None:
            c, t = three_sat_to_clique(f)
            ind, m = clique_to_independent_set(c, t)
            independent_set_to_vertex_cover(ind, m)

        clique_s = median_seconds(lambda f=formula: three_sat_to_clique(f), repeat, number)
        is_s = median_seconds(
            lambda c=clique, t=threshold: clique_to_independent_set(c, t), repeat, number
        )
        total_s = median_seconds(run_reduction, repeat, number)
        scaling_rows.append(
            {
                "clauses": clauses,
                "vertices": clique[0],
                "clique_edges": len(clique[1]),
                "cover_edges": len(cover_graph[1]),
                "clique_seconds": clique_s,
                "independent_set_seconds": is_s,
                "total_reduction_seconds": total_s,
            }
        )
    return scaling_rows


def plot_lab2_scaling(rows: list[dict[str, int | float]], destination: Path) -> None:
    """Plot Lab 2 vertex/edge growth and reduction runtime against clause count m."""
    figure, (ax_size, ax_time) = plot_style.new_figure(1, 2, figsize=(8.8, 3.5))
    clauses = [row["clauses"] for row in rows]
    ax_size.semilogy(
        clauses, [row["vertices"] for row in rows], "o-", color=plot_style.NAVY, label="Vertices (3m)"
    )
    ax_size.semilogy(
        clauses,
        [row["clique_edges"] for row in rows],
        "s--",
        color=plot_style.TEAL,
        label="Clique edges",
    )
    ax_size.semilogy(
        clauses,
        [row["cover_edges"] for row in rows],
        "^:",
        color=plot_style.AMBER,
        label="Vertex Cover edges",
    )
    plot_style.style_axes(
        ax_size,
        title="Reduced graph size",
        xlabel="Clauses (m)",
        ylabel="Count (log scale)",
        legend=True,
    )
    ax_time.plot(
        clauses,
        [row["total_reduction_seconds"] * 1000 for row in rows],
        "o-",
        color=plot_style.NAVY,
        label="Total reduction",
    )
    ax_time.plot(
        clauses,
        [row["clique_seconds"] * 1000 for row in rows],
        "s--",
        color=plot_style.TEAL,
        label="3-SAT to Clique",
    )
    ax_time.plot(
        clauses,
        [row["independent_set_seconds"] * 1000 for row in rows],
        "^:",
        color=plot_style.AMBER,
        label="Clique to IS",
    )
    plot_style.style_axes(
        ax_time,
        title="Reduction runtime",
        xlabel="Clauses (m)",
        ylabel="Median time (ms)",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def print_doubling_summary(rows: list[dict[str, int]]) -> None:
    print("=== Chapter 2: doubling (linear, binary, all-pairs) ===")
    print(f"{'n':>5} {'linear':>8} {'binary':>8} {'pairs':>9} {'pair_ratio':>11}")
    prev_pairs = None
    for row in rows:
        ratio = f"{row['pairs'] / prev_pairs:.3f}" if prev_pairs else "---"
        prev_pairs = row["pairs"]
        print(f"{row['size']:>5d} {row['linear']:>8d} {row['binary']:>8d} {row['pairs']:>9d} {ratio:>11}")
    print("Saved: doubling.csv, doubling.pdf")


def print_subset_summary(rows: list[dict[str, int | float]]) -> None:
    print(f"=== Chapter 3: subset_growth (n={rows[0]['size']}..{rows[-1]['size']}) ===")
    print(f"{'n':>4} {'carried_ms':>12} {'recomputed_ms':>14}")
    for row in rows:
        print(
            f"{int(row['size']):>4d} "
            f"{row['carried_seconds'] * 1000:>12.3f} "
            f"{row['recomputed_seconds'] * 1000:>14.3f}"
        )
    print("Saved: subset_growth.csv, subset_growth.pdf")


def print_preprocessing_summary(rows: list[dict[str, int | float | None]]) -> None:
    print("=== Chapter 4: preprocessing (Sort + Binary vs Linear) ===")
    print(f"{'n':>6} {'sort_us':>10} {'linear_us':>10} {'binary_us':>10} {'q_cross':>9}")
    seen: set[int] = set()
    for row in rows:
        size = int(row["size"])  # type: ignore[arg-type]
        if size in seen:
            continue
        seen.add(size)
        cross = row["crossing_queries"]
        cross_str = f"{cross:.2f}" if cross is not None else "none"
        print(
            f"{size:>6d} "
            f"{float(row['sort_seconds']) * 1e6:>10.2f} "
            f"{float(row['linear_seconds_per_query']) * 1e6:>10.3f} "
            f"{float(row['binary_seconds_per_query']) * 1e6:>10.3f} "
            f"{cross_str:>9}"
        )
    print("Saved: preprocessing.csv, preprocessing.pdf")


def print_decision_summary(rows: list[dict[str, int]]) -> None:
    print("=== Chapter 6: decision reachability (BFS list vs matrix) ===")
    print(f"{'V':>5} {'E':>5} {'list_checks':>12} {'matrix_checks':>14}")
    for row in rows:
        print(
            f"{row['vertices']:>5d} {row['edges']:>5d} "
            f"{row['adjacency_list_checks']:>12d} {row['adjacency_matrix_checks']:>14d}"
        )
    print("Saved: reachability.csv")


def print_lab1_summary(budgets: list[dict[str, int | float | None]]) -> None:
    print("=== Lab 1: predicted max size per budget ===")
    print(f"{'variant':<11} {'pilot_n':>7} {'budget_s':>8} {'max_n':>6} {'est_s':>10} {'verified_s':>11}")
    for row in budgets:
        ver = row["verified_seconds"]
        ver_str = f"{ver:.4f}" if ver is not None else "---"
        print(
            f"{str(row['variant']):<11} {int(row['pilot_size']):>7d} "
            f"{int(row['budget_seconds']):>8d} {int(row['predicted_size_at_most_budget']):>6d} "
            f"{float(row['predicted_seconds']):>10.4f} {ver_str:>11}"
        )
    print("Saved: lab1-measurements.csv, lab1-predictions.csv, lab1.pdf")


def print_lab2_summary(scaling_rows: list[dict[str, int | float]]) -> None:
    print("=== Lab 2: 3-SAT -> Clique -> IS -> VC scaling ===")
    print(f"{'clauses':>7} {'vertices':>9} {'edges_vc':>10} {'total_ms':>10}")
    for row in scaling_rows:
        print(
            f"{int(row['clauses']):>7d} {int(row['vertices']):>9d} "
            f"{int(row['cover_edges']):>10d} {float(row['total_reduction_seconds']) * 1000:>10.3f}"
        )
    print("Saved: lab2.csv, lab2-scaling.csv, lab2_scaling.pdf")


def print_verify_vs_solve_summary(rows: list[dict[str, int | float]]) -> None:
    print("=== Intro Chapter 6: Subset Sum solve vs verify ===")
    print(f"{'n':>3} {'solve_cands':>12} {'verify_n':>9} {'solve_ms':>10} {'verify_us':>10} {'ratio':>10}")
    for row in rows:
        print(
            f"{int(row['size']):>3d} {int(row['solve_candidates']):>12d} {int(row['verify_checks']):>9d} "
            f"{float(row['solve_seconds']) * 1000:>10.3f} {float(row['verify_seconds']) * 1e6:>10.3f} "
            f"{float(row['speedup_ratio']):>10.1f}"
        )
    print("Saved: verify-vs-solve.csv, verify_vs_solve.pdf")


def count_all_pairs(values: list[int] | tuple[int, ...]) -> int:
    """Count unordered pair comparisons over all distinct indices."""
    checks = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            _ = values[i] == values[j]
            checks += 1
    return checks


def intro_doubling(output: Path) -> list[dict[str, int]]:
    """Measure Chapter 2 Intro comparison curves: O(1), O(log n), O(n), O(n^2)."""
    rows: list[dict[str, int]] = []
    for size in [8, 16, 32, 64, 128, 256, 512]:
        values = list(range(0, 2 * size, 2))
        key = search_experiment.missing_key(size)
        rows.append(
            {
                "size": size,
                "constant": 1,
                "binary": search_experiment.count_binary_comparisons(values, key)[1],
                "linear": search_experiment.count_linear_comparisons(values, key)[1],
                "pairs": count_all_pairs(values),
            }
        )
    save_csv(output / "intro-doubling.csv", rows)
    figure, axes_pair = plot_style.new_figure(1, 2, figsize=(8.4, 3.5))
    styles = [
        ("pairs", r"All pairs $O(n^2)$", "^:", plot_style.CORAL),
        ("linear", r"Linear scan $O(n)$", "o-", plot_style.NAVY),
        ("binary", r"Binary search $O(\log n)$", "s--", plot_style.TEAL),
        ("constant", r"Direct lookup $O(1)$", "d-.", plot_style.AMBER),
    ]
    sizes = [row["size"] for row in rows]
    for axes, plot_kind, title in zip(
        axes_pair, ("plot", "loglog"), ("Linear scale", "Log-log scale"), strict=True
    ):
        for metric, label, fmt, color in styles:
            getattr(axes, plot_kind)(
                sizes, [row[metric] for row in rows], fmt, color=color, label=label
            )
        plot_style.style_axes(
            axes, title=title, xlabel="Input length (n)", ylabel="Operations", legend=True
        )
    plot_style.save_figure(figure, output / "intro_doubling.pdf")
    return rows


def knapsack_recomputed(
    weights: tuple[int, ...],
    values: tuple[int, ...],
    capacity: int,
    target_value: int,
) -> bool:
    """Decide 0-1 Knapsack exhaustively by recomputing subset totals from scratch."""
    if len(weights) != len(values):
        raise ValueError("weights and values must have the same length")
    for choices in product((0, 1), repeat=len(weights)):
        if (
            sum(w * c for w, c in zip(weights, choices)) <= capacity
            and sum(v * c for v, c in zip(values, choices)) >= target_value
        ):
            return True
    return False


def knapsack_carried(
    weights: tuple[int, ...],
    values: tuple[int, ...],
    capacity: int,
    target_value: int,
) -> bool:
    """Decide 0-1 Knapsack exhaustively while carrying running weight and value."""
    if len(weights) != len(values):
        raise ValueError("weights and values must have the same length")

    def search(index: int, total_w: int, total_v: int) -> bool:
        if index == len(weights):
            return total_w <= capacity and total_v >= target_value
        return search(index + 1, total_w, total_v) or search(
            index + 1,
            total_w + weights[index],
            total_v + values[index],
        )

    return search(0, 0, 0)


def verify_knapsack(
    weights: tuple[int, ...],
    values: tuple[int, ...],
    capacity: int,
    target_value: int,
    indices: tuple[int, ...],
) -> bool:
    """Verify a candidate item index list for the 0-1 Knapsack decision problem."""
    if len(weights) != len(values):
        raise ValueError("weights and values must have the same length")
    if len(indices) > len(weights):
        return False
    seen = set()
    total_w = 0
    total_v = 0
    for idx in indices:
        if not 0 <= idx < len(weights) or idx in seen:
            return False
        seen.add(idx)
        total_w += weights[idx]
        total_v += values[idx]
    return total_w <= capacity and total_v >= target_value


def _knapsack_instance(size: int) -> tuple[tuple[int, ...], tuple[int, ...], int, int]:
    weights = tuple(range(1, size + 1))
    values = tuple(10 * i for i in range(1, size + 1))
    capacity = sum(weights) // 2
    impossible_target = sum(values) + 1
    return weights, values, capacity, impossible_target


def _max_size_within_budget(
    pilot_size: int,
    pilot_seconds: float,
    cost_fn: Callable[[int], int],
    budget_seconds: float,
    upper: int = 80,
) -> tuple[int, float]:
    unit = pilot_seconds / cost_fn(pilot_size)
    best_n = 0
    for candidate in range(1, upper + 1):
        if unit * cost_fn(candidate) <= budget_seconds:
            best_n = candidate
        else:
            break
    if best_n == 0:
        return 0, 0.0
    return best_n, unit * cost_fn(best_n)


def intro_knapsack(
    output: Path, min_n: int = 8, max_n: int = 18, repeat: int = 3
) -> tuple[list[dict[str, int | float]], list[dict[str, int | float]]]:
    """Measure Chapter 3 Intro 0-1 Knapsack growth and 1-second budget extrapolation."""
    growth_rows: list[dict[str, int | float]] = []
    for size in range(min_n, max_n + 1):
        weights, values, capacity, target = _knapsack_instance(size)
        recomputed_s = median_seconds(
            lambda w=weights, v=values, c=capacity, t=target: knapsack_recomputed(w, v, c, t),
            repeat,
            1,
        )
        carried_s = median_seconds(
            lambda w=weights, v=values, c=capacity, t=target: knapsack_carried(w, v, c, t),
            repeat,
            1,
        )
        growth_rows.append(
            {
                "size": size,
                "candidates": 2**size,
                "recomputed_operations": size * (2**size),
                "carried_operations": (2**size) - 1,
                "recomputed_seconds": recomputed_s,
                "carried_seconds": carried_s,
            }
        )
    save_csv(output / "intro-knapsack-growth.csv", growth_rows)

    fig_g, (ax_ops, ax_time) = plot_style.new_figure(1, 2, figsize=(8.8, 3.5))
    sizes = [row["size"] for row in growth_rows]
    ax_ops.semilogy(
        sizes,
        [row["recomputed_operations"] for row in growth_rows],
        "s--",
        color=plot_style.AMBER,
        label=r"Recomputed ($n \cdot 2^n$)",
    )
    ax_ops.semilogy(
        sizes,
        [row["carried_operations"] for row in growth_rows],
        "o-",
        color=plot_style.NAVY,
        label=r"Carried ($2^n - 1$)",
    )
    plot_style.style_axes(
        ax_ops,
        title="Operation counts",
        xlabel="Number of items (n)",
        ylabel="Operations",
        legend=True,
    )
    ax_time.semilogy(
        sizes,
        [row["recomputed_seconds"] for row in growth_rows],
        "s--",
        color=plot_style.AMBER,
        label="knapsack_recomputed",
    )
    ax_time.semilogy(
        sizes,
        [row["carried_seconds"] for row in growth_rows],
        "o-",
        color=plot_style.NAVY,
        label="knapsack_carried",
    )
    plot_style.style_axes(
        ax_time,
        title="Measured runtime",
        xlabel="Number of items (n)",
        ylabel="Median time (s)",
        legend=True,
    )
    plot_style.save_figure(fig_g, output / "intro_knapsack_growth.pdf")

    pilot_ks = 14
    pilot_row = next((r for r in growth_rows if r["size"] == pilot_ks), growth_rows[-1])
    tour_pilot_n = 8
    tour_pilot_s = lab_measure("tour", tour_pilot_n, repeat)

    budget_specs = [
        (
            "carried",
            "Knapsack carried",
            int(pilot_row["size"]),
            float(pilot_row["carried_seconds"]),
            lambda k: (2**k) - 1,
        ),
        (
            "recomputed",
            "Knapsack recomputed",
            int(pilot_row["size"]),
            float(pilot_row["recomputed_seconds"]),
            lambda k: k * (2**k),
        ),
        (
            "tour",
            "Delivery tour",
            tour_pilot_n,
            tour_pilot_s,
            lambda k: factorial(max(k - 1, 1)) * k,
        ),
    ]
    budget_rows: list[dict[str, int | float | str]] = []
    for key, label, p_size, p_sec, cost_fn in budget_specs:
        for budget in (1, 60, 3600):
            pred_n, pred_s = _max_size_within_budget(p_size, p_sec, cost_fn, float(budget))
            budget_rows.append(
                {
                    "variant": key,
                    "label": label,
                    "pilot_size": p_size,
                    "pilot_seconds": p_sec,
                    "budget_seconds": budget,
                    "predicted_max_n": pred_n,
                    "predicted_seconds": pred_s,
                }
            )
    save_csv(output / "intro-knapsack-budget.csv", budget_rows)

    fig_b, (ax_scale, ax_bar) = plot_style.new_figure(1, 2, figsize=(8.8, 3.5))
    ks_range = list(range(8, 19))
    tour_range = list(range(4, 11))
    ax_scale.semilogy(
        ks_range, [k * (2**k) for k in ks_range], "s--", color=plot_style.AMBER, label="Knapsack recomputed"
    )
    ax_scale.semilogy(
        ks_range, [(2**k) - 1 for k in ks_range], "o-", color=plot_style.NAVY, label="Knapsack carried"
    )
    ax_scale.semilogy(
        tour_range,
        [factorial(k - 1) * k for k in tour_range],
        "^:",
        color=plot_style.CORAL,
        label="Delivery tour ((n-1)!n)",
    )
    plot_style.style_axes(
        ax_scale,
        title="2^n vs n! operation explosion",
        xlabel="Problem size (n)",
        ylabel="Operations",
        legend=True,
    )
    one_sec = [r for r in budget_rows if r["budget_seconds"] == 1]
    labels = [str(r["label"]) for r in one_sec]
    max_ns = [int(r["predicted_max_n"]) for r in one_sec]
    bars = ax_bar.bar(
        labels,
        max_ns,
        color=[plot_style.NAVY, plot_style.AMBER, plot_style.CORAL],
    )
    for bar, val in zip(bars, max_ns, strict=True):
        ax_bar.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.4,
            f"n={val}",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax_bar.set_ylim(0, max(max_ns) + 5)
    plot_style.style_axes(
        ax_bar,
        title="Estimated max n within 1 second",
        xlabel="Method",
        ylabel="Max problem size (n)",
        legend=False,
    )
    plot_style.save_figure(fig_b, output / "intro_knapsack_budget.pdf")
    return growth_rows, budget_rows


def build_word_index(pairs: list[tuple[str, int]]) -> dict[str, int]:
    """Build a dictionary mapping keys to values in O(n) average time."""
    return {word: value for word, value in pairs}


def scan_word_pairs(pairs: list[tuple[str, int]], target: str) -> int | None:
    """Linearly scan unsorted (key, value) pairs for a matching target key."""
    for word, value in pairs:
        if word == target:
            return value
    return None


def intro_prep(
    output: Path, sizes: list[int] | None = None
) -> list[dict[str, int | float | None]]:
    """Measure Chapter 4 Intro hash dict preprocessing vs linear pair scan."""
    target_sizes = sizes if sizes is not None else [128, 1024, 8192]
    query_counts = [1, 2, 4, 8, 12, 16]
    rows: list[dict[str, int | float | None]] = []
    for size in target_sizes:
        pairs = [(f"w{i:05d}", i) for i in range(size)]
        Random(2026).shuffle(pairs)
        missing = f"w{size:05d}"
        index = build_word_index(pairs)
        build_s = median_seconds(lambda p=pairs: build_word_index(p), 5, 100)
        scan_s = median_seconds(lambda p=pairs, m=missing: scan_word_pairs(p, m), 5, 100)
        get_s = median_seconds(lambda d=index, m=missing: d.get(m), 5, 100)
        crossing = build_s / (scan_s - get_s) if scan_s > get_s else None
        for queries in query_counts:
            rows.append(
                {
                    "size": size,
                    "queries": queries,
                    "build_seconds": build_s,
                    "scan_seconds_per_query": scan_s,
                    "get_seconds_per_query": get_s,
                    "scan_total_seconds": queries * scan_s,
                    "dict_total_seconds": build_s + queries * get_s,
                    "crossing_queries": crossing,
                }
            )
    save_csv(output / "intro-prep.csv", rows)
    figure, axes_row = plot_style.new_figure(1, len(target_sizes), figsize=(9.6, 3.4))
    axes_list = [axes_row] if len(target_sizes) == 1 else list(axes_row)
    for axes, size in zip(axes_list, target_sizes, strict=True):
        series = [row for row in rows if row["size"] == size]
        x = [row["queries"] for row in series]
        axes.plot(
            x,
            [float(row["scan_total_seconds"]) * 1e3 for row in series],
            "o-",
            color=plot_style.NAVY,
            label="Linear scan",
        )
        axes.plot(
            x,
            [float(row["dict_total_seconds"]) * 1e3 for row in series],
            "s--",
            color=plot_style.TEAL,
            label="Build dict + O(1) get",
        )
        plot_style.style_axes(
            axes, title=f"n = {size}", xlabel="Queries", ylabel="Total time (ms)", legend=True
        )
    plot_style.save_figure(figure, output / "intro_prep.pdf")
    return rows


def bipartite_sparse_graph(size: int) -> tuple[list[list[int]], list[list[int]]]:
    """Build a connected bipartite 4-regular graph (E = 2V) as both list and matrix."""
    if size < 8 or size % 2 != 0:
        raise ValueError("size must be an even integer >= 8")
    adj: list[list[int]] = [[] for _ in range(size)]
    matrix: list[list[int]] = [[0] * size for _ in range(size)]
    for u in range(size):
        for step in (1, 3):
            v = (u + step) % size
            if v not in adj[u]:
                adj[u].append(v)
                adj[v].append(u)
                matrix[u][v] = 1
                matrix[v][u] = 1
    return adj, matrix


def two_colorable_list(adj: list[list[int]]) -> list[int] | None:
    """Check 2-colorability via BFS on an adjacency list in O(V + E)."""
    n = len(adj)
    color = [-1] * n
    for start in range(n):
        if color[start] != -1:
            continue
        color[start] = 0
        queue = deque([start])
        while queue:
            u = queue.popleft()
            for v in adj[u]:
                if color[v] == -1:
                    color[v] = 1 - color[u]
                    queue.append(v)
                elif color[v] == color[u]:
                    return None
    return color


def two_colorable_matrix(matrix: list[list[int]]) -> list[int] | None:
    """Check 2-colorability via BFS on an adjacency matrix in O(V^2)."""
    n = len(matrix)
    color = [-1] * n
    for start in range(n):
        if color[start] != -1:
            continue
        color[start] = 0
        queue = deque([start])
        while queue:
            u = queue.popleft()
            row = matrix[u]
            for v in range(n):
                if row[v]:
                    if color[v] == -1:
                        color[v] = 1 - color[u]
                        queue.append(v)
                    elif color[v] == color[u]:
                        return None
    return color


def intro_two_color(
    output: Path, sizes: list[int] | None = None, repeat: int = 3
) -> list[dict[str, int | float]]:
    """Measure Chapter 5 Intro 2-coloring BFS: adjacency list O(V+E) vs matrix O(V^2)."""
    target_sizes = sizes if sizes is not None else [100, 200, 400, 800, 1600]
    rows: list[dict[str, int | float]] = []
    for size in target_sizes:
        adj, matrix = bipartite_sparse_graph(size)
        edges = sum(len(nbrs) for nbrs in adj) // 2
        list_s = median_seconds(lambda a=adj: two_colorable_list(a), repeat, 10)
        matrix_s = median_seconds(lambda m=matrix: two_colorable_matrix(m), repeat, 5)
        rows.append(
            {
                "vertices": size,
                "edges": edges,
                "list_seconds": list_s,
                "matrix_seconds": matrix_s,
                "matrix_over_list": matrix_s / list_s if list_s > 0 else 0.0,
            }
        )
    save_csv(output / "intro-two-color.csv", rows)
    return rows


def strip_three_colorable_graph(size: int) -> Graph:
    """Build a sparse planar K3-strip graph with E = 2n - 3 and canonical 3-coloring i % 3."""
    edges = frozenset(
        [(i, i + 1) for i in range(size - 1)]
        + [(i, i + 2) for i in range(size - 2)]
    )
    return size, edges


def verify_three_coloring(graph: Graph, coloring: tuple[int, ...] | list[int]) -> bool:
    """Verify a 3-coloring (colors in {0, 1, 2}) in O(V + E) time."""
    size, edges = graph
    if len(coloring) != size:
        return False
    if any(c not in (0, 1, 2) for c in coloring):
        return False
    return all(coloring[u] != coloring[v] for u, v in edges)


def count_three_colorings(graph: Graph) -> int:
    """Count all valid 3-colorings by checking every 3^V assignment exhaustively."""
    size, _ = graph
    return sum(
        1
        for coloring in product((0, 1, 2), repeat=size)
        if verify_three_coloring(graph, coloring)
    )


def intro_coloring(
    output: Path, sizes: list[int] | None = None, repeat: int = 3
) -> list[dict[str, int | float]]:
    """Measure Chapter 6 Intro Map 3-Coloring counting all 3^n candidates vs O(V+E) verify."""
    target_sizes = sizes if sizes is not None else [6, 8, 10, 12, 13]
    rows: list[dict[str, int | float]] = []
    for size in target_sizes:
        graph = strip_three_colorable_graph(size)
        certificate = tuple(i % 3 for i in range(size))
        solve_s = median_seconds(lambda g=graph: count_three_colorings(g), repeat, 1)
        verify_s = median_seconds(
            lambda g=graph, c=certificate: verify_three_coloring(g, c), repeat, 100
        )
        rows.append(
            {
                "size": size,
                "edges": len(graph[1]),
                "solve_candidates": 3**size,
                "verify_edges_checked": len(graph[1]),
                "solve_seconds": solve_s,
                "verify_seconds": verify_s,
                "speedup_ratio": solve_s / verify_s if verify_s > 0 else 0.0,
            }
        )
    save_csv(output / "intro-coloring-verify.csv", rows)
    figure, ax = plot_style.new_figure(1, 1, figsize=(6.2, 3.6))
    xs = [row["size"] for row in rows]
    ax.semilogy(
        xs,
        [float(row["solve_seconds"]) * 1e3 for row in rows],
        "s--",
        color=plot_style.AMBER,
        label=r"Count all $3^n$ candidates $O((V+E)\cdot 3^n)$",
    )
    ax.semilogy(
        xs,
        [float(row["verify_seconds"]) * 1e3 for row in rows],
        "o-",
        color=plot_style.NAVY,
        label=r"Certificate check $O(V+E)$",
    )
    plot_style.style_axes(
        ax,
        title="Map 3-Coloring: counting all 3^n candidates vs verification",
        xlabel="Regions (n)",
        ylabel="Median time (ms)",
        legend=True,
    )
    plot_style.save_figure(figure, output / "intro_coloring_verify.pdf")
    return rows


def print_intro_doubling_summary(rows: list[dict[str, int]]) -> None:
    print("=== Intro Chapter 2: O(1), O(log n), O(n), O(n^2) ===")
    print(f"{'n':>5} {'const':>6} {'binary':>8} {'linear':>8} {'pairs':>10}")
    for row in rows:
        print(
            f"{row['size']:>5d} {row['constant']:>6d} {row['binary']:>8d} "
            f"{row['linear']:>8d} {row['pairs']:>10d}"
        )
    print("Saved: intro-doubling.csv, intro_doubling.pdf")


def print_intro_knapsack_summary(
    growth_rows: list[dict[str, int | float]],
    budget_rows: list[dict[str, int | float | str]],
) -> None:
    print("=== Intro Chapter 3: 0-1 Knapsack Growth ===")
    print(f"{'n':>3} {'recomputed_ms':>14} {'carried_ms':>12} {'speedup':>8}")
    for row in growth_rows:
        r_ms = float(row["recomputed_seconds"]) * 1000
        c_ms = float(row["carried_seconds"]) * 1000
        print(
            f"{int(row['size']):>3d} {r_ms:>14.3f} {c_ms:>12.3f} "
            f"{(r_ms / c_ms if c_ms > 0 else 0.0):>8.2f}x"
        )
    print("=== Intro Chapter 3: 1s / 60s / 3600s Budget ===")
    for row in budget_rows:
        print(
            f"{str(row['variant']):<11} budget={int(row['budget_seconds']):>4d}s "
            f"max_n={int(row['predicted_max_n']):>2d}"
        )
    print(
        "Saved: intro-knapsack-growth.csv, intro_knapsack_growth.pdf, "
        "intro-knapsack-budget.csv, intro_knapsack_budget.pdf"
    )


def print_intro_prep_summary(rows: list[dict[str, int | float | None]]) -> None:
    print("=== Intro Chapter 4: Hash dict vs Linear Scan ===")
    seen: set[int] = set()
    for row in rows:
        size = int(row["size"])
        if size in seen:
            continue
        seen.add(size)
        cross = row["crossing_queries"]
        cross_str = f"{cross:.2f}" if isinstance(cross, float) else "none"
        print(
            f"n={size:>4d} build={float(row['build_seconds']) * 1e6:>7.2f}us "
            f"scan={float(row['scan_seconds_per_query']) * 1e6:>7.3f}us "
            f"get={float(row['get_seconds_per_query']) * 1e6:>6.4f}us q_cross={cross_str}"
        )
    print("Saved: intro-prep.csv, intro_prep.pdf")


def print_intro_two_color_summary(rows: list[dict[str, int | float]]) -> None:
    print("=== Intro Chapter 5: Bipartite 2-Coloring (list vs matrix) ===")
    print(f"{'V':>5} {'E':>6} {'list_ms':>10} {'matrix_ms':>11} {'ratio':>8}")
    for row in rows:
        print(
            f"{int(row['vertices']):>5d} {int(row['edges']):>6d} "
            f"{float(row['list_seconds']) * 1000:>10.3f} "
            f"{float(row['matrix_seconds']) * 1000:>11.3f} "
            f"{float(row['matrix_over_list']):>8.2f}x"
        )
    print("Saved: intro-two-color.csv")


def print_intro_coloring_summary(rows: list[dict[str, int | float]]) -> None:
    print("=== Intro Chapter 6: Map 3-Coloring count-all vs verify ===")
    print(f"{'n':>3} {'E':>4} {'cands':>10} {'count_ms':>10} {'verify_us':>10} {'ratio':>10}")
    for row in rows:
        print(
            f"{int(row['size']):>3d} {int(row['edges']):>4d} "
            f"{int(row['solve_candidates']):>10d} "
            f"{float(row['solve_seconds']) * 1000:>10.3f} "
            f"{float(row['verify_seconds']) * 1e6:>10.3f} "
            f"{float(row['speedup_ratio']):>10.1f}"
        )
    print("Saved: intro-coloring-verify.csv, intro_coloring_verify.pdf")


def print_intro_sort_summary(
    rows: list[dict[str, int | float]], repeat: int
) -> None:
    print(f"=== Intro Chapter 1: Insertion Sort vs Merge Sort (reversed deck, repeat={repeat}) ===")
    print(f"{'n':>5} {'ins_cmp':>9} {'mrg_cmp':>9} {'ins_us':>11} {'mrg_us':>10} {'batch':>6}  faster")
    crossover = None
    for row in rows:
        faster = (
            "merge"
            if float(row["merge_median_us"]) < float(row["insertion_median_us"])
            else "insertion"
        )
        if crossover is None and faster == "merge":
            crossover = int(row["size"])
        print(
            f"{int(row['size']):>5d} {int(row['insertion_comparisons']):>9d} "
            f"{int(row['merge_comparisons']):>9d} {float(row['insertion_median_us']):>11.2f} "
            f"{float(row['merge_median_us']):>10.2f} {int(row['batch_number']):>6d}  {faster}"
        )
    if crossover is not None:
        print(f"Wall-clock crossover: merge sort becomes faster at n >= {crossover}")
    else:
        print("Wall-clock crossover: none within tested sizes")
    print("Saved: sort-benchmark.csv, sort-environment.json, sort_comparisons.pdf, sort_timings.pdf")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "experiment",
        choices=[
            "all",
            "doubling",
            "subset_growth",
            "preprocessing",
            "decision",
            "lab1",
            "lab2",
            "intro_sort",
            "intro_verify",
            "intro_doubling",
            "intro_knapsack",
            "intro_prep",
            "intro_two_color",
            "intro_coloring",
            "intro_all",
        ],
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--subset-max", type=int, choices=range(8, 19), default=16,
                        metavar="8..18")
    parser.add_argument("--tour-max", type=int, choices=range(4, 11), default=8,
                        metavar="4..10")
    parser.add_argument("--repeat", type=search_experiment.positive_int, default=None)
    parser.add_argument("--random-cases", type=search_experiment.positive_int, default=40)
    parser.add_argument("--verify-near-one", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    repeat = args.repeat if args.repeat is not None else (7 if args.experiment == "intro_sort" else 3)

    if args.experiment in ("all", "doubling"):
        print_doubling_summary(doubling(args.output_dir))
    if args.experiment in ("all", "subset_growth"):
        print_subset_summary(subset_growth(args.output_dir, min_n=8, max_n=18, repeat=repeat))
    if args.experiment in ("all", "preprocessing"):
        print_preprocessing_summary(preprocessing(args.output_dir))
    if args.experiment in ("all", "decision"):
        print_decision_summary(decision_examples(args.output_dir))
    if args.experiment in ("all", "lab1"):
        print_lab1_summary(
            lab1(args.output_dir, args.subset_max, args.tour_max, repeat, args.verify_near_one)
        )
    if args.experiment in ("all", "lab2"):
        print_lab2_summary(lab2(args.output_dir, args.random_cases))
    if args.experiment in ("intro_all", "intro_sort"):
        sort_repeat = args.repeat if args.repeat is not None else 7
        print_intro_sort_summary(intro_sort(args.output_dir, repeat=sort_repeat), sort_repeat)
    if args.experiment == "intro_verify":
        print_verify_vs_solve_summary(verify_vs_solve(args.output_dir, min_n=8, max_n=18, repeat=repeat))
    if args.experiment in ("intro_all", "intro_doubling"):
        print_intro_doubling_summary(intro_doubling(args.output_dir))
    if args.experiment in ("intro_all", "intro_knapsack"):
        growth_rows, budget_rows = intro_knapsack(args.output_dir, min_n=8, max_n=18, repeat=repeat)
        print_intro_knapsack_summary(growth_rows, budget_rows)
    if args.experiment in ("intro_all", "intro_prep"):
        print_intro_prep_summary(intro_prep(args.output_dir))
    if args.experiment in ("intro_all", "intro_two_color"):
        print_intro_two_color_summary(intro_two_color(args.output_dir, repeat=repeat))
    if args.experiment in ("intro_all", "intro_coloring"):
        print_intro_coloring_summary(intro_coloring(args.output_dir, repeat=repeat))
    print(f"Output directory: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()

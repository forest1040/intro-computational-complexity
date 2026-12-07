"""Examples for chapters 22–32 and the Lab 5 selection experiment."""

import argparse
import csv
import random
from bisect import bisect_left
from itertools import combinations
from math import sqrt
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns
from timeit import Timer

if __package__:
    from . import plot_style
else:
    import plot_style

DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output" / "structure"
DEFAULT_QUERY_COUNTS = [1, 4, 16, 64, 256, 1024]


def percentile(values: list[int] | list[float], fraction: float) -> float:
    """Return the linear-interpolated quantile at fraction in [0, 1]."""
    ordered = sorted(values)
    pos = fraction * (len(ordered) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    weight = pos - lo
    return ordered[lo] * (1.0 - weight) + ordered[hi] * weight


def cover(edges, budget):
    if not edges:
        return ()
    if budget == 0:
        return None
    for vertex in edges[0]:
        left = [edge for edge in edges if vertex not in edge]
        tail = cover(left, budget - 1)
        if tail is not None:
            return (vertex, *tail)
    return None


def matching_cover(edges):
    selected = set()
    for u, v in edges:
        if u not in selected and v not in selected:
            selected.update((u, v))
    return selected


def subset_dp(values, target):
    reachable = [True] + [False] * target
    for value in values:
        for s in range(target, value - 1, -1):
            reachable[s] |= reachable[s - value]
    return reachable[target]


def subset_enum(values, target):
    """Decide Subset Sum by recursive 2^n enumeration with carried sum."""

    def search(index: int, total: int) -> bool:
        if index == len(values):
            return total == target
        return search(index + 1, total) or search(index + 1, total + values[index])

    return search(0, 0)


def sums(values):
    table = [0]
    for value in values:
        table += [s + value for s in table]
    return table


def subset_halves(values, target):
    middle = len(values) // 2
    right = sorted(sums(values[middle:]))
    return any(sorted_contains(right, target - s) for s in sums(values[:middle]))


def sorted_contains(values, key):
    i = bisect_left(values, key)
    return i < len(values) and values[i] == key


def ski(days, price):
    return days if days < price else 2 * price - 1


def examples():
    for n in range(5):
        edges = list(combinations(range(n), 2))
        for mask in range(1 << len(edges)):
            graph = [e for i, e in enumerate(edges) if mask & (1 << i)]
            optimum = next(
                size
                for size in range(n + 1)
                if any(
                    all(u in s or v in s for u, v in graph)
                    for s in combinations(range(n), size)
                )
            )
            found = cover(graph, optimum)
            assert found is not None and len(found) == optimum
            assert all(u in found or v in found for u, v in graph)
            assert optimum == 0 or cover(graph, optimum - 1) is None
            approx = matching_cover(graph)
            assert all(u in approx or v in approx for u, v in graph)
            assert len(approx) <= 2 * optimum
    for values in ([], [0], [3, 4, 5], [3, 8, 5, 9]):
        brute = set(sums(values))
        for target in range(sum(values) + 2):
            assert subset_dp(values, target) == (target in brute)
            assert subset_halves(values, target) == (target in brute)
            assert subset_enum(values, target) == (target in brute)
    for price in range(1, 51):
        for days in range(1, 2 * price + 1):
            assert price * ski(days, price) <= (2 * price - 1) * min(days, price)


def selection(values, keys, indexed):
    start = perf_counter_ns()
    table = sorted(values) if indexed else values
    ready = perf_counter_ns()
    if indexed:
        answers = [sorted_contains(table, key) for key in keys]
    else:
        answers = [key in table for key in keys]
    done = perf_counter_ns()
    encoded = bytes(answers)
    end = perf_counter_ns()
    return encoded, (ready - start, done - ready, end - done)


def summarize_selection_row(
    count: int, method: str, trials: list[tuple[int, int, int]]
) -> tuple[int, str, float, float, float, float]:
    """Summarize per-stage medians and the median of total trial durations."""
    stages = [median(stage) for stage in zip(*trials)]
    total = median(sum(durations) for durations in trials)
    return (count, method, *stages, total)


def cg_iterations(diagonal, tolerance):
    # A diagonal SPD system, b = (1,...,1), initial x = 0.
    residual = [1.0] * len(diagonal)
    direction = residual.copy()
    square = float(len(diagonal))
    initial = sqrt(square)
    for iteration in range(1, 4 * len(diagonal) + 1):
        product = [a * d for a, d in zip(diagonal, direction)]
        alpha = square / sum(d * p for d, p in zip(direction, product))
        residual = [r - alpha * p for r, p in zip(residual, product)]
        next_square = sum(r * r for r in residual)
        relative = sqrt(next_square) / initial
        if relative <= tolerance:
            return iteration, relative
        beta = next_square / square
        direction = [r + beta * d for r, d in zip(residual, direction)]
        square = next_square
    return iteration, relative


def crossover_size(classical_step_s: float, quantum_step_s: float, setup_s: float) -> float:
    """Return continuous crossover N where a*N = P + b*sqrt(N)."""
    root = quantum_step_s + sqrt(quantum_step_s**2 + 4 * classical_step_s * setup_s)
    return (root / (2 * classical_step_s)) ** 2


def write_rows(path, headers, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)


def model_tables(out):
    cg = []
    for condition in (1, 10, 100, 1000):
        diagonal = [condition ** (i / 31) for i in range(32)]
        for tolerance in (1e-2, 1e-5, 1e-8):
            iterations, residual = cg_iterations(diagonal, tolerance)
            cg.append((condition, tolerance, iterations, residual, residual <= tolerance))
    write_rows(
        out / "linear_system.csv",
        ("condition", "tolerance", "iterations", "relative_residual", "converged"),
        cg,
    )
    crossover = []
    classical_step_s = 1e-9
    for quantum_step_s in (1e-6, 1e-5, 1e-4, 1e-3):
        for setup_s in (0.0, 0.1, 10.0):
            size = crossover_size(classical_step_s, quantum_step_s, setup_s)
            crossover.append((quantum_step_s, setup_s, size, classical_step_s * size))
    write_rows(
        out / "crossover.csv", ("step_s", "setup_s", "continuous_size", "tie_s"), crossover
    )
    return cg, crossover


def plot_selection(rows: list[tuple], counts: list[int], destination: Path) -> None:
    """Plot Lab 5 scan vs sorted query total time."""
    figure, axes = plot_style.new_figure(figsize=(6.0, 3.5))
    styles = [
        ("scan", "Linear scan", "o-", plot_style.CORAL),
        ("sorted", "Sort + binary search", "s--", plot_style.NAVY),
    ]
    for method, label, fmt, color in styles:
        axes.loglog(
            counts,
            [row[-1] for row in rows if row[1] == method],
            fmt,
            color=color,
            label=label,
        )
    plot_style.style_axes(
        axes,
        title="Table scan vs indexed query cost",
        xlabel="Queries per unchanged table",
        ylabel="Total time (ns)",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_ski(costs: list[tuple[int, int, int]], destination: Path) -> None:
    """Plot Chapter 26 ski rental competitive ratio for B=4."""
    figure, axes = plot_style.new_figure(figsize=(6.0, 3.4))
    days = [d for d, _, _ in costs]
    ratios = [online / offline for _, online, offline in costs]
    axes.step(days, ratios, where="mid", color=plot_style.NAVY, label="Online / offline ratio")
    axes.axhline(1.75, color=plot_style.AMBER, linestyle="--", linewidth=1.2, label="Bound 2 - 1/B = 1.75")
    axes.set_xticks(days)
    axes.set_ylim(0.9, 1.9)
    plot_style.style_axes(
        axes,
        title="Ski rental competitive ratio (B = 4)",
        xlabel="Days",
        ylabel="Online cost / offline optimum",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_search_dist(distribution: list[tuple[int, str, int]], destination: Path) -> None:
    """Plot Chapter 22 comparison histograms, mean, and 95th percentile."""
    figure, (ax_hist, ax_stat) = plot_style.new_figure(1, 2, figsize=(9.2, 3.6))
    names = ["early", "uniform", "mostly_absent"]
    labels = {"early": "Early hit", "uniform": "Uniform", "mostly_absent": "Mostly absent (75%)"}
    colors = {"early": plot_style.TEAL, "uniform": plot_style.NAVY, "mostly_absent": plot_style.AMBER}
    ks = list(range(1, 9))
    width = 0.25

    means = []
    p95s = []
    for offset, name in zip((-width, 0.0, width), names, strict=True):
        vals = [row[2] for row in distribution if row[1] == name]
        freqs = [vals.count(k) / len(vals) for k in ks]
        ax_hist.bar(
            [k + offset for k in ks],
            freqs,
            width=width,
            color=colors[name],
            alpha=0.88,
            label=labels[name],
        )
        means.append(mean(vals))
        p95s.append(percentile(vals, 0.95))

    ax_hist.set_xticks(ks)
    plot_style.style_axes(
        ax_hist,
        title="Empirical comparison distribution",
        xlabel="Comparisons",
        ylabel="Probability",
        legend=True,
        grid_axis="y",
    )

    positions = list(range(len(names)))
    bar_w = 0.34
    bars_mean = ax_stat.bar(
        [p - bar_w / 2 for p in positions],
        means,
        width=bar_w,
        color=plot_style.NAVY,
        label="Mean",
    )
    bars_p95 = ax_stat.bar(
        [p + bar_w / 2 for p in positions],
        p95s,
        width=bar_w,
        color=plot_style.CORAL,
        label="95th percentile",
    )
    for bar in list(bars_mean) + list(bars_p95):
        height = bar.get_height()
        ax_stat.annotate(
            f"{height:.1f}",
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.0,
        )
    ax_stat.set_xticks(positions)
    ax_stat.set_xticklabels([labels[n] for n in names])
    ax_stat.set_ylim(0, 9.5)
    plot_style.style_axes(
        ax_stat,
        title="Mean vs tail comparisons",
        ylabel="Comparisons",
        legend=True,
        grid_axis="y",
    )
    plot_style.save_figure(figure, destination)


def measure_median_seconds(fn, repeat: int) -> float:
    return median(Timer(fn).repeat(repeat=repeat, number=1))


def measure_subset_dp_vs_enum(
    out: Path, repeat: int, fixed_n: int = 14
) -> list[tuple[int, int, int, float, float]]:
    """Measure Chapter 23 O(2^n) enumeration vs O(nt) DP across target bit-lengths."""
    values = (2,) * fixed_n
    enum_s = measure_median_seconds(lambda: subset_enum(values, 1), repeat)
    rows: list[tuple[int, int, int, float, float]] = []
    for bits in range(4, 16):
        target = (1 << bits) - 1
        dp_s = measure_median_seconds(lambda t=target: subset_dp(values, t), repeat)
        rows.append((fixed_n, bits, target, enum_s, dp_s))
    write_rows(
        out / "subset_dp_vs_enum.csv",
        ("n", "target_bits", "target", "enum_seconds", "dp_seconds"),
        rows,
    )
    return rows


def plot_subset_dp_vs_enum(
    rows: list[tuple[int, int, int, float, float]], destination: Path
) -> None:
    """Plot Chapter 23 target bit-length vs DP and full enumeration runtime."""
    figure, axes = plot_style.new_figure(figsize=(6.2, 3.6))
    bits = [row[1] for row in rows]
    fixed_n = rows[0][0]
    axes.semilogy(
        bits,
        [row[3] * 1000 for row in rows],
        "s--",
        color=plot_style.NAVY,
        label=rf"Full enumeration $O(2^n)$, $n={fixed_n}$",
    )
    axes.semilogy(
        bits,
        [row[4] * 1000 for row in rows],
        "o-",
        color=plot_style.TEAL,
        label=r"Dynamic programming $O(nt)$",
    )
    axes.set_xticks(bits)
    plot_style.style_axes(
        axes,
        title="Pseudo-polynomial DP vs exponential enumeration",
        xlabel="Target sum bit-length b (t = 2^b - 1)",
        ylabel="Median time (ms, log scale)",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def measure_mitm_tradeoff(
    out: Path, repeat: int, sizes: tuple[int, ...] = (8, 10, 12, 14, 16, 18)
) -> list[tuple[int, int, int, float, float]]:
    """Measure Chapter 24 full enumeration vs meet-in-the-middle subset_halves."""
    rows: list[tuple[int, int, int, float, float]] = []
    for n in sizes:
        values = (2,) * n
        enum_s = measure_median_seconds(lambda v=values: subset_enum(v, 1), repeat)
        mitm_s = measure_median_seconds(lambda v=values: subset_halves(v, 1), repeat)
        full_table = 2**n
        mitm_table = 2 ** (n // 2) + 2 ** (n - n // 2)
        rows.append((n, full_table, mitm_table, enum_s, mitm_s))
    write_rows(
        out / "mitm_tradeoff.csv",
        ("n", "full_table_entries", "mitm_table_entries", "enum_seconds", "mitm_seconds"),
        rows,
    )
    return rows


def plot_mitm_tradeoff(
    rows: list[tuple[int, int, int, float, float]], destination: Path
) -> None:
    """Plot Chapter 24 runtime and candidate table size: full vs subset_halves."""
    figure, (ax_time, ax_mem) = plot_style.new_figure(1, 2, figsize=(8.8, 3.5))
    ns = [row[0] for row in rows]
    ax_time.semilogy(
        ns,
        [row[3] * 1000 for row in rows],
        "s--",
        color=plot_style.CORAL,
        label=r"Full enumeration ($2^n$)",
    )
    ax_time.semilogy(
        ns,
        [row[4] * 1000 for row in rows],
        "o-",
        color=plot_style.NAVY,
        label="Meet-in-the-middle (subset_halves)",
    )
    ax_time.set_xticks(ns)
    plot_style.style_axes(
        ax_time,
        title="Runtime comparison",
        xlabel="Items (n)",
        ylabel="Median time (ms, log scale)",
        legend=True,
    )

    ax_mem.semilogy(
        ns,
        [row[1] for row in rows],
        "s--",
        color=plot_style.CORAL,
        label=r"Full sum table ($2^n$)",
    )
    ax_mem.semilogy(
        ns,
        [row[2] for row in rows],
        "o-",
        color=plot_style.NAVY,
        label=r"Half tables ($2 \cdot 2^{n/2}$)",
    )
    ax_mem.set_xticks(ns)
    plot_style.style_axes(
        ax_mem,
        title="Candidate table size",
        xlabel="Items (n)",
        ylabel="Stored sums (log scale)",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_learning_curve(learning: list[tuple[int, int, int, float]], destination: Path) -> None:
    """Plot Chapter 27 test error mean and quantile bands vs sample size m."""
    figure, axes = plot_style.new_figure(figsize=(6.2, 3.5))
    counts = sorted({row[0] for row in learning})
    means, medians, p10s, p90s, p25s, p75s = [], [], [], [], [], []
    for m in counts:
        errs = [row[3] for row in learning if row[0] == m]
        means.append(mean(errs))
        medians.append(median(errs))
        p10s.append(percentile(errs, 0.10))
        p90s.append(percentile(errs, 0.90))
        p25s.append(percentile(errs, 0.25))
        p75s.append(percentile(errs, 0.75))

    axes.fill_between(counts, p10s, p90s, color=plot_style.TEAL, alpha=0.16, label="10th–90th pct")
    axes.fill_between(counts, p25s, p75s, color=plot_style.NAVY, alpha=0.22, label="25th–75th pct")
    axes.plot(counts, means, "o-", color=plot_style.NAVY, label="Mean test error")
    axes.plot(counts, medians, "s--", color=plot_style.AMBER, label="Median test error")
    axes.set_xscale("log", base=2)
    axes.set_xticks(counts)
    axes.get_xaxis().set_major_formatter(lambda x, pos: str(int(x)))
    axes.set_ylim(-0.02, max(p90s) + 0.05)
    plot_style.style_axes(
        axes,
        title="Threshold learning curve (100 trials per m)",
        xlabel="Training samples (m)",
        ylabel="Population test error",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_crossover_sensitivity(destination: Path) -> None:
    """Plot Chapter 30 sensitivity of N_cross to step-cost ratio b/a and setup P."""
    figure, (ax_ratio, ax_setup) = plot_style.new_figure(1, 2, figsize=(9.2, 3.6))
    classical_step_s = 1e-9

    ratios = [10 ** (3 + 0.25 * i) for i in range(13)]  # 1e3 .. 1e6
    setup_styles = [
        (0.0, plot_style.NAVY, "o-"),
        (0.1, plot_style.TEAL, "s--"),
        (10.0, plot_style.AMBER, "^:"),
    ]
    for setup_s, color, fmt in setup_styles:
        ncross = [
            crossover_size(classical_step_s, ratio * classical_step_s, setup_s) for ratio in ratios
        ]
        ax_ratio.loglog(ratios, ncross, fmt[1:], color=color, label=f"P = {setup_s:g} s")
        grid_ratios = [1e3, 1e4, 1e5, 1e6]
        ax_ratio.loglog(
            grid_ratios,
            [crossover_size(classical_step_s, r * classical_step_s, setup_s) for r in grid_ratios],
            fmt[0],
            color=color,
        )
    plot_style.style_axes(
        ax_ratio,
        title="Sensitivity to step-cost ratio (b / a)",
        xlabel="Quantum / classical step ratio (b / a)",
        ylabel="Crossover size N_cross",
        legend=True,
    )

    setups = [10 ** (-3 + 0.5 * i) for i in range(11)]  # 1e-3 .. 1e2
    ratio_styles = [
        (1e3, plot_style.SLATE, "o-"),
        (1e4, plot_style.TEAL, "s--"),
        (1e5, plot_style.AMBER, "^-"),
        (1e6, plot_style.CORAL, "d-"),
    ]
    for ratio, color, fmt in ratio_styles:
        ncross = [
            crossover_size(classical_step_s, ratio * classical_step_s, p) for p in setups
        ]
        ax_setup.loglog(setups, ncross, fmt, color=color, label=f"b/a = 1e{int(len(str(int(ratio)))-1)}")
    plot_style.style_axes(
        ax_setup,
        title="Sensitivity to one-time setup cost P",
        xlabel="Setup cost P (s)",
        ylabel="Crossover size N_cross",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_cg_convergence(destination: Path) -> None:
    """Plot Chapter 31 CG required iterations vs residual tolerance across kappa."""
    figure, axes = plot_style.new_figure(figsize=(6.2, 3.6))
    tolerances = [10 ** (-k) for k in range(1, 10)]
    csv_tolerances = [1e-2, 1e-5, 1e-8]
    styles = [
        (1, plot_style.SLATE, "o-"),
        (10, plot_style.TEAL, "s--"),
        (100, plot_style.AMBER, "^-"),
        (1000, plot_style.NAVY, "d-"),
    ]
    for condition, color, fmt in styles:
        diagonal = [condition ** (i / 31) for i in range(32)]
        iters = [cg_iterations(diagonal, tol)[0] for tol in tolerances]
        axes.semilogx(tolerances, iters, fmt[1:], color=color, label=rf"$\kappa = {condition}$")
        csv_iters = [cg_iterations(diagonal, tol)[0] for tol in csv_tolerances]
        axes.semilogx(csv_tolerances, csv_iters, fmt[0], color=color, markersize=6.5)

    axes.invert_xaxis()
    axes.set_xticks([1e-1, 1e-2, 1e-4, 1e-5, 1e-6, 1e-8, 1e-9])
    plot_style.style_axes(
        axes,
        title="Conjugate gradient iterations vs tolerance (dim = 32)",
        xlabel=r"Relative residual tolerance $\varepsilon$ (tighter $\rightarrow$)",
        ylabel="CG iterations",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def run(
    out: Path,
    seed: int,
    size: int,
    repeat: int,
    query_counts: list[int] | None = None,
) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    model_tables(out)

    counts = list(DEFAULT_QUERY_COUNTS if query_counts is None else query_counts)
    if not counts or any(count < 1 for count in counts):
        raise ValueError("query_counts must be non-empty positive integers")

    rng = random.Random(seed)
    values = list(range(size))
    rng.shuffle(values)
    base_keys = [rng.randrange(2 * size) for _ in range(1024)]
    if max(counts) <= 1024:
        keys = base_keys
    else:
        extra_rng = random.Random(f"{seed}:selection-extra")
        keys = base_keys + [
            extra_rng.randrange(2 * size) for _ in range(max(counts) - 1024)
        ]
    rows = []
    for count in counts:
        queries = keys[:count]
        times = {False: [], True: []}
        for trial in range(repeat):
            results = []
            for indexed in (bool(trial % 2), not bool(trial % 2)):
                result, durations = selection(values, queries, indexed)
                times[indexed].append(durations)
                results.append(result)
            assert results[0] == results[1]
        for indexed in (False, True):
            rows.append(
                summarize_selection_row(
                    count, "sorted" if indexed else "scan", times[indexed]
                )
            )
    write_rows(
        out / "selection.csv",
        ("queries", "method", "prepare_ns", "query_ns", "output_ns", "total_ns"),
        rows,
    )
    plot_selection(rows, counts, out / "selection.pdf")

    price = 4
    costs = [(d, ski(d, price), min(d, price)) for d in range(1, 13)]
    write_rows(out / "ski.csv", ("days", "online", "offline"), costs)
    plot_ski(costs, out / "ski.pdf")

    distribution = []
    for trial in range(1000):
        for name, idx in (
            ("early", rng.randrange(2)),
            ("uniform", rng.randrange(8)),
            ("mostly_absent", 8 if rng.random() < 0.75 else rng.randrange(8)),
        ):
            distribution.append((trial, name, min(idx + 1, 8)))
    write_rows(
        out / "search_distribution.csv", ("trial", "distribution", "comparisons"), distribution
    )
    plot_search_dist(distribution, out / "search_dist.pdf")

    learning = []
    for count in (1, 4, 16, 64):
        for trial in range(100):
            sample = [rng.randrange(8) for _ in range(count)]
            threshold = max((x for x in sample if x < 5), default=-1) + 1
            learning.append((count, trial, threshold, abs(threshold - 5) / 8))
    write_rows(
        out / "learning.csv", ("samples", "trial", "threshold", "population_error"), learning
    )
    plot_learning_curve(learning, out / "learning_curve.pdf")

    dp_rows = measure_subset_dp_vs_enum(out, repeat=min(repeat, 3))
    plot_subset_dp_vs_enum(dp_rows, out / "subset_dp_vs_enum.pdf")

    mitm_rows = measure_mitm_tradeoff(out, repeat=min(repeat, 3))
    plot_mitm_tradeoff(mitm_rows, out / "mitm_tradeoff.pdf")

    plot_crossover_sensitivity(out / "crossover_sensitivity.pdf")
    plot_cg_convergence(out / "cg_convergence.pdf")
    return {
        "selection_rows": rows,
        "query_counts": counts,
        "ski_costs": costs,
        "dp_rows": dp_rows,
        "mitm_rows": mitm_rows,
    }


def print_summary(summary: dict, out: Path, size: int, repeat: int, seed: int) -> None:
    print(f"=== Part VI-VII & Lab 5: Structure (n={size}, repeat={repeat}, seed={seed}) ===")
    print("Lab 5 selection (total median us: scan vs sorted):")
    print(f"  {'queries':>7} {'scan_us':>10} {'sorted_us':>10}  faster")
    by_q: dict[int, dict[str, float]] = {}
    for q, method, *_mid, total_ns in summary["selection_rows"]:
        by_q.setdefault(q, {})[method] = total_ns / 1000
    crossover_pair = None
    prev_q = None
    for q in summary["query_counts"]:
        scan_us = by_q[q]["scan"]
        sorted_us = by_q[q]["sorted"]
        faster = "sorted" if sorted_us < scan_us else "scan"
        if crossover_pair is None and faster == "sorted":
            crossover_pair = (prev_q, q)
        prev_q = q
        print(f"  {q:>7d} {scan_us:>10.2f} {sorted_us:>10.2f}  {faster}")
    if crossover_pair is not None and crossover_pair[0] is not None:
        print(f"  Crossover interval: ({crossover_pair[0]}, {crossover_pair[1]}] queries")
    elif crossover_pair is not None:
        print(f"  Crossover: sorted already faster at queries={crossover_pair[1]}")
    else:
        print("  Crossover: scan remained faster across tested query counts")

    worst_ratio = max(online / offline for _d, online, offline in summary["ski_costs"])
    print(f"Ch.26 ski rental (B=4): max competitive ratio = {worst_ratio:.2f}")
    dp_first, dp_last = summary["dp_rows"][0], summary["dp_rows"][-1]
    print(
        f"Ch.23 subset_dp vs enum (n={dp_first[0]}): "
        f"{dp_first[1]}-bit dp={dp_first[4]*1000:.2f}ms vs "
        f"{dp_last[1]}-bit dp={dp_last[4]*1000:.2f}ms (enum={dp_last[3]*1000:.2f}ms)"
    )
    mitm_last = summary["mitm_rows"][-1]
    print(
        f"Ch.24 MITM (n={mitm_last[0]}): "
        f"enum={mitm_last[3]*1000:.2f}ms (table={mitm_last[1]}) vs "
        f"halves={mitm_last[4]*1000:.2f}ms (table={mitm_last[2]})"
    )
    cg_summary = ", ".join(
        f"k={cond}:{cg_iterations([cond ** (i / 31) for i in range(32)], 1e-5)[0]}"
        for cond in (1, 10, 100, 1000)
    )
    print(f"Ch.31 CG iterations (tol=1e-5, dim=32): {cg_summary}")
    print("Saved 8 CSVs + 8 PDFs (search_dist, subset_dp_vs_enum, mitm_tradeoff, ski, learning_curve, crossover_sensitivity, cg_convergence, selection)")
    print(f"Output directory: {out.resolve()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        "--out",
        dest="out",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="destination for CSV and PDF outputs",
    )
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--size", type=int, default=2048)
    parser.add_argument("--repeat", type=int, default=7)
    parser.add_argument(
        "--query-counts",
        type=int,
        nargs="+",
        default=list(DEFAULT_QUERY_COUNTS),
        help="positive query counts for Lab 5 selection benchmark",
    )
    args = parser.parse_args()
    if min(args.size, args.repeat) < 1:
        parser.error("--size and --repeat must be positive")
    if any(count < 1 for count in args.query_counts):
        parser.error("--query-counts values must be positive")
    examples()
    summary = run(args.out, args.seed, args.size, args.repeat, args.query_counts)
    print_summary(summary, args.out, args.size, args.repeat, args.seed)

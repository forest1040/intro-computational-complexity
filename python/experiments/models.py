"""Reproduce the randomized, parallel, communication, and quantum experiments."""

import argparse
import csv
import math
import random
import sys
import time
import tracemalloc
from pathlib import Path
from typing import TextIO

if __package__:
    from . import plot_style
else:
    import plot_style

DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output" / "models"


def write_csv_rows(stream: TextIO, headers: list[str] | tuple[str, ...], rows: list[list]) -> None:
    """Write CSV rows to a stream using LF line endings."""
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)


def save_csv_file(path: Path, headers: list[str] | tuple[str, ...], rows: list[list]) -> None:
    """Write CSV rows to a file using UTF-8 and LF line endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        write_csv_rows(handle, headers, rows)


def scan(bits, budget, rng):
    hits = 0
    for bit in bits:
        hits += bit
    return bool(hits), len(bits)


def stream(bits, budget, rng):
    for count, bit in enumerate(bits, 1):
        if bit:
            return True, count
    return False, len(bits)


def sample(bits, budget, rng):
    for count in range(1, budget + 1):
        if bits[rng.randrange(len(bits))]:
            return True, count
    return False, budget


def collect_sampling_rows(trials: int, seed: int) -> list[list]:
    """Run the Lab 3 sampling experiment and return measurement rows."""
    rows: list[list] = []
    for marked in (0, 32, 8, 1):
        bits = bytes(64 - marked) + bytes([1]) * marked
        for budget in (1, 3, 8):
            for method in (scan, stream, sample):
                rng = random.Random(seed)
                queries = errors = 0
                start = time.perf_counter_ns()
                for _ in range(trials):
                    answer, count = method(bits, budget, rng)
                    errors += answer != bool(marked)
                    queries += count
                elapsed = time.perf_counter_ns() - start
                tracemalloc.start()
                method(bits, budget, rng)
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                rows.append(
                    [
                        method.__name__,
                        len(bits),
                        marked,
                        budget,
                        queries / trials,
                        errors / trials,
                        elapsed // trials,
                        peak,
                    ]
                )
    return rows


def sampling_lab(trials: int, seed: int, output_path: Path | None = None) -> list[list]:
    headers = [
        "method",
        "N",
        "M",
        "budget",
        "mean_queries",
        "error_rate",
        "ns_per_trial",
        "peak_workspace_bytes",
    ]
    rows = collect_sampling_rows(trials, seed)
    if output_path is not None:
        save_csv_file(output_path, headers, rows)
    else:
        write_csv_rows(sys.stdout, headers, rows)
    return rows


def grover_curve(marked, steps):
    """Return exact-model marked probabilities from a real state vector."""
    size = len(marked)
    state = [1 / math.sqrt(size)] * size
    probabilities = []
    for step in range(steps + 1):
        probabilities.append(min(1.0, sum(a * a for a, hit in zip(state, marked) if hit)))
        if step < steps:
            for index, hit in enumerate(marked):
                if hit:
                    state[index] = -state[index]
            twice_mean = 2 * sum(state) / size
            state = [twice_mean - a for a in state]
    return probabilities


def unknown_schedule(size):
    """Fresh uniform choice of iteration count per attempt, with a fixed cap."""
    return [2**j for j in range(math.ceil(math.log2(math.sqrt(size))) + 2)] * 3


def collect_quantum_rows() -> list[list]:
    """Run the Lab 4 classical-vs-Grover query budget comparison across n=3..10."""
    rows: list[list] = []
    for n in range(3, 11):
        weights = [1, 1] + [2**j for j in range(2, n)]
        size = 2**n
        sums = [sum(w for j, w in enumerate(weights) if mask >> j & 1) for mask in range(size)]
        for target in (0, 1, 3):
            marked = [value == target for value in sums]
            m = sum(marked)
            # A common classical budget covers every nonempty marked set.
            q = math.ceil(2 * size / 3)
            miss = math.comb(size - m, q) / math.comb(size, q) if q <= size - m else 0
            rows.append([n, target, m, "scan", size, 0, 1])
            rows.append([n, target, m, "random_distinct", q, 0, 1 - miss if m else 1])
            schedule = unknown_schedule(size)
            curve = grover_curve(marked, max(schedule) - 1)
            failure = math.prod(1 - sum(curve[:bound]) / bound for bound in schedule)
            iterations = sum(bound - 1 for bound in schedule)
            rows.append(
                [
                    n,
                    target,
                    m,
                    "grover_unknown",
                    iterations + len(schedule),
                    iterations,
                    1 - failure if m else 1,
                ]
            )
    return rows


def quantum_lab(output_path: Path | None = None) -> list[list]:
    headers = [
        "n",
        "target",
        "M",
        "method",
        "query_budget",
        "iteration_budget",
        "decision_success",
    ]
    rows = collect_quantum_rows()
    if output_path is not None:
        save_csv_file(output_path, headers, rows)
    else:
        write_csv_rows(sys.stdout, headers, rows)
    return rows


def simon_equations(secret, width, rng):
    """Simulate measurement of a two-element coset followed by Hadamards."""
    size = 1 << width
    x = rng.randrange(size)
    partner = x ^ secret

    def phase(value, z):
        return (-1) ** ((value & z).bit_count() % 2)

    return [z for z in range(size) if phase(x, z) + phase(partner, z)]


def recover_period(rows, width):
    """Reduce the sampled homogeneous equations over F2 with XOR operations."""
    matrix = rows.copy()
    pivots = []
    for bit in range(width):
        rank = len(pivots)
        pivot = next((j for j in range(rank, len(matrix)) if matrix[j] >> bit & 1), None)
        if pivot is None:
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        for j in range(len(matrix)):
            if j != rank and matrix[j] >> bit & 1:
                matrix[j] ^= matrix[rank]
        pivots.append(bit)
    if len(pivots) != width - 1:
        return None
    free = next(bit for bit in range(width) if bit not in pivots)
    period = 1 << free
    for row, bit in zip(matrix, pivots):
        if row >> free & 1:
            period |= 1 << bit
    return period


def collect_communication_rows(trials: int, seed: int) -> list[list]:
    """Run the Chapter 17 shared-randomness parity equality check."""
    rng = random.Random(seed)
    rows: list[list] = []
    alice = 0b101
    for bob in (0b001, 0b101):
        for bits_sent in (1, 2, 4, 8):
            errors = 0
            for _ in range(trials):
                same = True
                for _ in range(bits_sent):
                    mask = rng.getrandbits(3)
                    message = (alice & mask).bit_count() % 2
                    local = (bob & mask).bit_count() % 2
                    if message != local:
                        same = False
                errors += same != (alice == bob)
            expected = 2 ** (-bits_sent) if alice != bob else 0
            rows.append(
                [
                    format(alice, "03b"),
                    format(bob, "03b"),
                    bits_sent,
                    trials,
                    errors,
                    errors / trials,
                    expected,
                ]
            )
    return rows


def communication_lab(trials: int, seed: int, output_path: Path | None = None) -> list[list]:
    headers = [
        "alice",
        "bob",
        "bits_sent",
        "trials",
        "errors",
        "error_rate",
        "theoretical_error",
    ]
    rows = collect_communication_rows(trials, seed)
    if output_path is not None:
        save_csv_file(output_path, headers, rows)
    else:
        write_csv_rows(sys.stdout, headers, rows)
    return rows


def period_lab(seed):
    rng = random.Random(seed)
    secret, width = 0b101, 3
    rows = []
    period = None
    while period is None:
        outcomes = simon_equations(secret, width, rng)
        rows.append(rng.choice(outcomes))
        period = recover_period(rows, width)
    print("Simon (ideal classical simulation of quantum measurements)")
    print("observed equations:", " ".join(format(z, "03b") for z in rows))
    print("recovered XOR period:", format(period, "03b"))

    modulus, base = 15, 7
    residues = [1]
    while True:
        residues.append(residues[-1] * base % modulus)
        if residues[-1] == 1:
            break
    order = len(residues) - 1
    middle = pow(base, order // 2, modulus)
    factors = (math.gcd(middle - 1, modulus), math.gcd(middle + 1, modulus))
    print("Shor example (classical order enumeration and factor recovery)")
    print("residues:", residues, "order:", order, "factors:", factors)


def collect_amplification_rows(max_k: int = 31) -> list[list]:
    """Compute Chapter 13 RP one-sided and BPP majority-vote error decay."""
    rows: list[list] = []
    p_err = 1 / 3
    for k in range(1, max_k + 1, 2):
        rp_error = 0.5**k
        threshold = (k + 1) // 2
        bpp_majority = sum(
            math.comb(k, j) * (p_err**j) * ((1 - p_err) ** (k - j))
            for j in range(threshold, k + 1)
        )
        bpp_hoeffding = math.exp(-2 * k * (0.5 - p_err) ** 2)
        rows.append([k, rp_error, bpp_majority, bpp_hoeffding])
    return rows


def collect_parallel_speedup_rows() -> tuple[list[list], list[list]]:
    """Compute Chapter 15 Amdahl speedup and Brent work-depth speedup curves."""
    processors = [1, 2, 4, 8, 16, 32, 64, 128]
    amdahl_rows = []
    for serial in (0.02, 0.05, 0.10, 0.25):
        for p in processors:
            speedup = 1.0 / (serial + (1.0 - serial) / p)
            amdahl_rows.append([serial, p, speedup, 1.0 / serial])
    work = 1024
    brent_rows = []
    for depth in (16, 64, 256):
        for p in processors:
            brent_time = work / p + depth
            ideal_time = max(work / p, float(depth))
            brent_rows.append([work, depth, p, work / brent_time, work / ideal_time])
    return amdahl_rows, brent_rows


def plot_amplification(rows: list[list], destination: Path) -> None:
    """Plot Chapter 13 RP vs BPP error amplification on a semi-log scale."""
    figure, axes = plot_style.new_figure(figsize=(6.2, 3.6))
    ks = [row[0] for row in rows]
    axes.semilogy(
        ks, [row[1] for row in rows], "o-", color=plot_style.NAVY, label=r"RP one-sided $(1/2)^k$"
    )
    axes.semilogy(
        ks,
        [row[2] for row in rows],
        "s-",
        color=plot_style.TEAL,
        label=r"BPP majority (single-run err $= 1/3$)",
    )
    axes.semilogy(
        ks,
        [row[3] for row in rows],
        "^--",
        color=plot_style.AMBER,
        label=r"BPP Hoeffding bound $e^{-k/18}$",
    )
    axes.set_xticks(ks[::2])
    plot_style.style_axes(
        axes,
        title="Error amplification by independent repetitions",
        xlabel="Independent repetitions (k)",
        ylabel="Error probability (log scale)",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_parallel_speedup(
    amdahl_rows: list[list], brent_rows: list[list], destination: Path
) -> None:
    """Plot Chapter 15 Amdahl's wall and Brent's work-depth speedup bounds."""
    figure, (ax_amdahl, ax_brent) = plot_style.new_figure(1, 2, figsize=(9.0, 3.6))
    serial_styles = [
        (0.02, plot_style.NAVY, "o-"),
        (0.05, plot_style.TEAL, "s-"),
        (0.10, plot_style.AMBER, "^-"),
        (0.25, plot_style.CORAL, "d-"),
    ]
    for serial, color, fmt in serial_styles:
        series = [row for row in amdahl_rows if row[0] == serial]
        ps = [row[1] for row in series]
        ax_amdahl.plot(
            ps, [row[2] for row in series], fmt, color=color, label=f"s = {serial:.2f} (max {1/serial:.0f}x)"
        )
        ax_amdahl.axhline(1.0 / serial, color=color, linestyle=":", linewidth=1.0, alpha=0.7)
    ax_amdahl.set_xscale("log", base=2)
    ax_amdahl.set_xticks([1, 2, 4, 8, 16, 32, 64, 128])
    ax_amdahl.get_xaxis().set_major_formatter(lambda x, pos: str(int(x)))
    plot_style.style_axes(
        ax_amdahl,
        title="Amdahl's law & serial fraction wall",
        xlabel="Processors (p)",
        ylabel="Speedup",
        legend=True,
    )

    depth_styles = [
        (16, plot_style.NAVY, "o-"),
        (64, plot_style.TEAL, "s-"),
        (256, plot_style.AMBER, "^-"),
    ]
    for depth, color, fmt in depth_styles:
        series = [row for row in brent_rows if row[1] == depth]
        ps = [row[2] for row in series]
        ax_brent.plot(
            ps,
            [row[3] for row in series],
            fmt,
            color=color,
            label=f"Brent W/(W/p+D), D={depth}",
        )
        ax_brent.plot(
            ps,
            [row[4] for row in series],
            "--",
            color=color,
            linewidth=1.1,
            alpha=0.75,
        )
    ax_brent.set_xscale("log", base=2)
    ax_brent.set_xticks([1, 2, 4, 8, 16, 32, 64, 128])
    ax_brent.get_xaxis().set_major_formatter(lambda x, pos: str(int(x)))
    plot_style.style_axes(
        ax_brent,
        title="Brent bound vs depth limit (W = 1024)",
        xlabel="Processors (p)",
        ylabel="Speedup (dashed: min(p, W/D))",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_communication_error(rows: list[list], destination: Path) -> None:
    """Plot Chapter 17 empirical communication error vs theoretical 2^(-k)."""
    figure, axes = plot_style.new_figure(figsize=(6.0, 3.5))
    diff_rows = [row for row in rows if row[1] != row[0]]
    ks = [row[2] for row in diff_rows]
    theoretical = [row[6] for row in diff_rows]
    empirical = [row[5] for row in diff_rows]
    axes.semilogy(
        ks, theoretical, "s--", color=plot_style.NAVY, label=r"Theoretical $2^{-k}$ ($x \neq y$)"
    )
    nonzero_k = [k for k, err in zip(ks, empirical, strict=True) if err > 0]
    nonzero_err = [err for err in empirical if err > 0]
    if nonzero_k:
        axes.semilogy(
            nonzero_k,
            nonzero_err,
            "o-",
            color=plot_style.TEAL,
            label="Empirical error rate (x=101, y=001)",
        )
    axes.set_xticks(ks)
    axes.annotate(
        "Equal inputs (x=y=101): 0 errors across all k",
        xy=(0.04, 0.06),
        xycoords="axes fraction",
        fontsize=8.5,
        color=plot_style.SLATE,
    )
    plot_style.style_axes(
        axes,
        title="Randomized equality check error decay",
        xlabel="Parity bits sent (k)",
        ylabel="Error probability (log scale)",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_grover_prob(destination: Path, max_k: int = 20) -> None:
    """Plot Chapter 19 Grover success probability P_k and overcooking for N=16,64,256."""
    figure, axes = plot_style.new_figure(figsize=(6.4, 3.6))
    configs = [
        (16, 3, plot_style.CORAL, "^:"),
        (64, 6, plot_style.TEAL, "s--"),
        (256, 12, plot_style.NAVY, "o-"),
    ]
    ks = list(range(max_k + 1))
    for size, peak_k, color, fmt in configs:
        marked = [True] + [False] * (size - 1)
        probs = grover_curve(marked, max_k)
        axes.plot(ks, probs, fmt, color=color, label=f"N = {size} (peak k* = {peak_k})")
        axes.plot(
            peak_k,
            probs[peak_k],
            "o",
            color=color,
            markersize=8.0,
            markeredgecolor="white",
            markeredgewidth=1.0,
            zorder=5,
        )
    axes.set_ylim(-0.04, 1.08)
    axes.set_xticks(range(0, max_k + 1, 2))
    plot_style.style_axes(
        axes,
        title="Grover success probability and overcooking (M = 1)",
        xlabel="Grover iterations (k)",
        ylabel="Success probability P_k",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def plot_lab4_queries(rows: list[list], destination: Path) -> None:
    """Plot Lab 4 query budget and decision success across n=3..10 (M=1, target=0)."""
    figure, (ax_budget, ax_success) = plot_style.new_figure(1, 2, figsize=(9.0, 3.6))
    one_solution = [row for row in rows if row[2] == 1]
    ns = sorted({row[0] for row in one_solution})
    method_styles = [
        ("scan", "Classical scan", "^:", plot_style.CORAL),
        ("random_distinct", "Random distinct", "s--", plot_style.AMBER),
        ("grover_unknown", "Grover unknown-M", "o-", plot_style.NAVY),
    ]
    for method, label, fmt, color in method_styles:
        series = [row for row in one_solution if row[3] == method]
        ax_budget.semilogy(ns, [row[4] for row in series], fmt, color=color, label=label)
        ax_success.plot(ns, [row[6] for row in series], fmt, color=color, label=label)
    grover_rows = [row for row in one_solution if row[3] == "grover_unknown"]
    ax_budget.semilogy(
        ns,
        [row[5] for row in grover_rows],
        "d--",
        color=plot_style.TEAL,
        label="Grover iterations only",
    )
    ax_success.axhline(2 / 3, color=plot_style.SLATE, linestyle="--", linewidth=1.1, label="2/3 target")
    ax_success.set_ylim(0.6, 1.04)
    ax_budget.set_xticks(ns)
    ax_success.set_xticks(ns)
    plot_style.style_axes(
        ax_budget,
        title="Query budget (M = 1)",
        xlabel="Problem bits (n)",
        ylabel="Queries (log scale)",
        legend=True,
    )
    plot_style.style_axes(
        ax_success,
        title="Decision success probability (M = 1)",
        xlabel="Problem bits (n)",
        ylabel="Success probability",
        legend=True,
    )
    plot_style.save_figure(figure, destination)


def run_all(output_dir: Path, trials: int, seed: int) -> tuple[list[list], list[list], list[list]]:
    """Generate all CSV tables and all five PDF figures in output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sampling_rows = sampling_lab(trials, seed, output_path=output_dir / "sampling.csv")
    grover_rows = quantum_lab(output_path=output_dir / "grover.csv")
    comm_rows = communication_lab(trials, seed, output_path=output_dir / "communication.csv")

    amp_rows = collect_amplification_rows()
    save_csv_file(
        output_dir / "amplification.csv",
        ["repetitions", "rp_error", "bpp_majority_error", "bpp_hoeffding_bound"],
        amp_rows,
    )
    amdahl_rows, brent_rows = collect_parallel_speedup_rows()
    save_csv_file(
        output_dir / "parallel_speedup.csv",
        ["serial_fraction", "processors", "amdahl_speedup", "amdahl_ceiling"],
        amdahl_rows,
    )

    plot_amplification(amp_rows, output_dir / "amplification.pdf")
    plot_parallel_speedup(amdahl_rows, brent_rows, output_dir / "parallel_speedup.pdf")
    plot_communication_error(comm_rows, output_dir / "communication_error.pdf")
    plot_grover_prob(output_dir / "grover_prob.pdf")
    plot_lab4_queries(grover_rows, output_dir / "lab4_queries.pdf")
    return sampling_rows, grover_rows, comm_rows


def print_all_summary(
    output_dir: Path,
    trials: int,
    seed: int,
    sampling_rows: list[list],
    grover_rows: list[list],
    comm_rows: list[list],
) -> None:
    print(f"=== Part IV-V Models & Labs 3-4 (trials={trials}, seed={seed}) ===")
    print("Lab 3 (sampling, N=64, method=sample):")
    for row in sampling_rows:
        if row[0] == "sample" and row[2] in (32, 8, 1):
            print(
                f"  M={row[2]:>2}, budget={row[3]}: mean_queries={row[4]:.3f}, error_rate={row[5]:.4f}"
            )
    print("Lab 4 (grover, M=1):")
    for row in grover_rows:
        if row[2] == 1 and row[0] in (3, 6, 10) and row[3] in ("random_distinct", "grover_unknown"):
            print(
                f"  n={row[0]:>2} {row[3]:<16} budget={row[4]:>4} success={row[6]:.4f}"
            )
    print("Ch.17 communication (bob=001):")
    for row in comm_rows:
        if row[1] == "001" and row[2] in (1, 4, 8):
            print(f"  bits={row[2]}: error_rate={row[5]:.4f} (theory={row[6]:.4f})")
    print(
        "Saved 5 CSVs + 5 PDFs (amplification, parallel_speedup, communication_error, grover_prob, lab4_queries)"
    )
    print(f"Output directory: {output_dir.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "lab", choices=("all", "sampling", "grover", "period", "communication")
    )
    parser.add_argument("--trials", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    if args.trials <= 0:
        parser.error("--trials must be positive")
    if args.lab == "all":
        sampling_rows, grover_rows, comm_rows = run_all(args.output_dir, args.trials, args.seed)
        print_all_summary(args.output_dir, args.trials, args.seed, sampling_rows, grover_rows, comm_rows)
    elif args.lab == "sampling":
        sampling_lab(args.trials, args.seed)
    elif args.lab == "grover":
        quantum_lab()
    elif args.lab == "period":
        period_lab(args.seed)
    else:
        communication_lab(args.trials, args.seed)


if __name__ == "__main__":
    main()

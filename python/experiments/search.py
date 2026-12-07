"""Measure linear and binary search on sorted lists with a missing key."""

import argparse
import csv
import json
import os
import platform
import subprocess
from pathlib import Path
from statistics import median
from timeit import Timer

if __package__:
    from . import plot_style
else:
    import plot_style


DEFAULT_SIZES = [2**power for power in range(3, 17)]
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output" / "search"


def missing_key(size: int) -> int:
    """Return an interior missing odd key near the tail (2*size - 3 for size >= 2; 1 for size == 1)."""
    return 2 * size - 3 if size >= 2 else 1


def linear_search(values: list[int], key: int) -> bool:
    for value in values:
        if value == key:
            return True
    return False


def binary_search(values: list[int], key: int) -> bool:
    left, right = 0, len(values) - 1
    while left <= right:
        middle = (left + right) // 2
        value = values[middle]
        if value == key:
            return True
        if value < key:
            left = middle + 1
        else:
            right = middle - 1
    return False


def count_linear_comparisons(values: list[int], key: int) -> tuple[bool, int]:
    comparisons = 0
    for value in values:
        comparisons += 1
        if value == key:
            return True, comparisons
    return False, comparisons


def count_binary_comparisons(values: list[int], key: int) -> tuple[bool, int]:
    comparisons = 0
    left, right = 0, len(values) - 1
    while left <= right:
        middle = (left + right) // 2
        value = values[middle]
        comparisons += 1
        if value == key:
            return True, comparisons
        comparisons += 1
        if value < key:
            left = middle + 1
        else:
            right = middle - 1
    return False, comparisons


def measure(size: int, repeat: int, number: int) -> dict[str, int | float]:
    values = list(range(0, 2 * size, 2))
    key = missing_key(size)
    linear_found, linear_comparisons = count_linear_comparisons(values, key)
    binary_found, binary_comparisons = count_binary_comparisons(values, key)
    if (
        linear_found
        or binary_found
        or linear_search(values, key)
        or binary_search(values, key)
    ):
        raise RuntimeError("Every search should report the key as absent")

    linear_samples = Timer(lambda: linear_search(values, key)).repeat(repeat, number)
    binary_samples = Timer(lambda: binary_search(values, key)).repeat(repeat, number)
    return {
        "size": size,
        "linear_comparisons": linear_comparisons,
        "binary_comparisons": binary_comparisons,
        "linear_median_ns": median(linear_samples) * 1_000_000_000 / number,
        "binary_median_ns": median(binary_samples) * 1_000_000_000 / number,
    }


def cpu_model() -> str:
    system = platform.system()
    if system == "Darwin":
        try:
            result = subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            if result.strip():
                return result.strip()
        except (OSError, subprocess.CalledProcessError):
            pass
    if system == "Linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
                field, _, value = line.partition(":")
                if field.strip() == "model name" and value.strip():
                    return value.strip()
        except OSError:
            pass
    return os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor() or platform.machine()


def save_plot(
    rows: list[dict[str, int | float]], metric: str, ylabel: str, destination: Path
) -> None:
    figure, axes = plot_style.new_figure(figsize=(6.0, 3.4))
    sizes = [row["size"] for row in rows]
    axes.loglog(
        sizes,
        [row[f"linear_{metric}"] for row in rows],
        "o-",
        color=plot_style.NAVY,
        label="Linear search",
    )
    axes.loglog(
        sizes,
        [row[f"binary_{metric}"] for row in rows],
        "s--",
        color=plot_style.TEAL,
        label="Binary search",
    )
    plot_style.style_axes(axes, xlabel="List length", ylabel=ylabel, legend=True)
    plot_style.save_figure(figure, destination)


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("enter a positive integer")
    return number


def print_summary(
    rows: list[dict[str, int | float]], output_dir: Path, repeat: int, number: int
) -> None:
    print(f"=== Chapter 1: Search Benchmark (key = 2n - 3, repeat={repeat}, number={number}) ===")
    print(f"{'size':>6} {'lin_cmp':>8} {'bin_cmp':>8} {'lin_ns':>11} {'bin_ns':>11}  faster")
    crossover = None
    for row in rows:
        faster = "binary" if row["binary_median_ns"] < row["linear_median_ns"] else "linear"
        if crossover is None and faster == "binary":
            crossover = int(row["size"])
        print(
            f"{int(row['size']):>6d} {int(row['linear_comparisons']):>8d} "
            f"{int(row['binary_comparisons']):>8d} {row['linear_median_ns']:>11.2f} "
            f"{row['binary_median_ns']:>11.2f}  {faster}"
        )
    if crossover is not None:
        print(f"Wall-clock crossover: binary becomes faster at size >= {crossover}")
    else:
        print("Wall-clock crossover: none within tested sizes")
    print("Saved: measurements.csv, environment.json, comparisons.pdf, timings.pdf")
    print(f"Output directory: {output_dir.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sizes", type=positive_int, nargs="+", default=DEFAULT_SIZES, help="list lengths"
    )
    parser.add_argument(
        "--repeat", type=positive_int, default=7, help="timing batches per size and algorithm"
    )
    parser.add_argument(
        "--number", type=positive_int, default=100, help="searches per timing batch"
    )
    parser.add_argument(
        "--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="destination for CSV, metadata and plots"
    )
    args = parser.parse_args()
    sizes = sorted(set(args.sizes))
    rows = [measure(size, args.repeat, args.number) for size in sizes]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "measurements.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    environment = {
        "input": "list(range(0, 2 * size, 2))",
        "sizes": sizes,
        "key": "2 * size - 3 (1 if size == 1)",
        "repeat": args.repeat,
        "number": args.number,
        "cpu": cpu_model(),
        "os": platform.platform(),
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
    }
    (args.output_dir / "environment.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    save_plot(rows, "comparisons", "Key comparisons", args.output_dir / "comparisons.pdf")
    save_plot(rows, "median_ns", "Median time per search (ns)", args.output_dir / "timings.pdf")
    print_summary(rows, args.output_dir, args.repeat, args.number)


if __name__ == "__main__":
    main()

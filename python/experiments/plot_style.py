"""Shared Matplotlib styling and figure helpers for book experiments."""

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

NAVY = "#1B365D"
TEAL = "#145A68"
AMBER = "#B45309"
CORAL = "#9B2C2C"
SLATE = "#475569"

PALETTE = (NAVY, TEAL, AMBER, CORAL, SLATE)


def apply_style() -> None:
    """Configure Matplotlib defaults for Type 42 PDF fonts and clean book plots."""
    matplotlib.rcParams.update(
        {
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "axes.edgecolor": SLATE,
            "axes.linewidth": 0.8,
            "axes.prop_cycle": matplotlib.cycler(color=list(PALETTE)),
            "grid.color": "#CBD5E1",
            "grid.alpha": 0.6,
            "grid.linewidth": 0.6,
            "legend.frameon": True,
            "legend.framealpha": 0.92,
            "legend.edgecolor": "#E2E8F0",
            "legend.facecolor": "white",
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "legend.fontsize": 8.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "lines.linewidth": 1.8,
            "lines.markersize": 5.0,
        }
    )


apply_style()


def new_figure(
    nrows: int = 1,
    ncols: int = 1,
    figsize: tuple[float, float] | None = None,
    **subplot_kw: Any,
) -> tuple[Figure, Any]:
    """Create a constrained Figure and its subplot Axes with the shared style."""
    apply_style()
    if figsize is None:
        figsize = (6.0, 3.4) if ncols == 1 and nrows == 1 else (3.6 * ncols + 1.2, 3.4 * nrows)
    figure = Figure(figsize=figsize, layout="constrained")
    axes = figure.subplots(nrows=nrows, ncols=ncols, subplot_kw=subplot_kw or None)
    return figure, axes


def style_axes(
    axes: Axes,
    *,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    legend: bool = False,
    grid: bool = True,
    grid_axis: str = "both",
) -> Axes:
    """Apply consistent spines, labels, grid, and legend styling to an Axes."""
    axes.spines["top"].set_visible(False)
    axes.spines["right"].set_visible(False)
    if title is not None:
        axes.set_title(title)
    if xlabel is not None:
        axes.set_xlabel(xlabel)
    if ylabel is not None:
        axes.set_ylabel(ylabel)
    axes.grid(grid, axis=grid_axis, which="major", color="#CBD5E1", alpha=0.6, linewidth=0.6)
    if legend:
        handles, labels = axes.get_legend_handles_labels()
        if handles and labels:
            axes.legend()
    return axes


def save_figure(figure: Figure, destination: Path) -> Path:
    """Ensure parent directories exist and save the figure to destination."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(destination)
    return destination

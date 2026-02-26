"""
heatmap.py — Generates a grid-style PNG heatmap of SERP rankings.

Color coding:
  Green  (#22c55e) — positions 1-3  (strong ranking)
  Yellow (#eab308) — positions 4-10 (mid ranking)
  Red    (#ef4444) — positions >10  (weak ranking)
  Gray   (#6b7280) — not ranking / no data
"""

import os
import matplotlib
matplotlib.use("Agg")  # non-interactive backend for server use
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from dotenv import load_dotenv

load_dotenv()

HEATMAP_DIR = os.getenv("HEATMAP_DIR", "./data/heatmaps")


def _rank_to_color(rank):
    """Map a ranking position to an RGBA color tuple."""
    if rank is None:
        return (0.42, 0.45, 0.44, 1.0)  # gray — not ranking
    if rank <= 3:
        return (0.13, 0.77, 0.37, 1.0)  # green
    if rank <= 10:
        return (0.92, 0.70, 0.03, 1.0)  # yellow
    return (0.94, 0.27, 0.27, 1.0)      # red


def generate_heatmap(keyword: str, locations: list, ranks: list) -> str:
    """
    Generate a heatmap PNG for a single keyword across multiple locations.

    Args:
        keyword:   The search keyword (used as title and filename)
        locations: List of location label strings (y-axis)
        ranks:     List of organic rank values matching each location

    Returns:
        Path to the saved PNG file
    """
    os.makedirs(HEATMAP_DIR, exist_ok=True)

    n = len(locations)
    if n == 0:
        raise ValueError("No locations provided for heatmap generation")

    fig_height = max(4, n * 0.6)
    fig, ax = plt.subplots(figsize=(8, fig_height))

    # Build color grid: 1 column (this keyword), n rows (locations)
    colors = np.zeros((n, 1, 4))
    for i, rank in enumerate(ranks):
        colors[i, 0] = _rank_to_color(rank)

    ax.imshow(colors, aspect="auto")

    # Y-axis: location labels
    ax.set_yticks(range(n))
    ax.set_yticklabels(locations, fontsize=9)

    # X-axis: just the keyword
    ax.set_xticks([0])
    ax.set_xticklabels([keyword], fontsize=10, fontweight="bold")
    ax.xaxis.set_label_position("top")
    ax.xaxis.tick_top()

    # Annotate each cell with rank value
    for i, rank in enumerate(ranks):
        label = str(rank) if rank is not None else "-"
        ax.text(0, i, label, ha="center", va="center",
                fontsize=11, fontweight="bold", color="white")

    # Legend
    legend_handles = [
        mpatches.Patch(color=(0.13, 0.77, 0.37), label="Rank 1-3"),
        mpatches.Patch(color=(0.92, 0.70, 0.03), label="Rank 4-10"),
        mpatches.Patch(color=(0.94, 0.27, 0.27), label="Rank >10"),
        mpatches.Patch(color=(0.42, 0.45, 0.44), label="Not ranking"),
    ]
    ax.legend(handles=legend_handles, loc="lower right",
              bbox_to_anchor=(1.35, 0), fontsize=8)

    ax.set_title(f"SERP Rankings: {keyword}", fontsize=12, pad=12)
    plt.tight_layout()

    # Safe filename: replace spaces and special chars
    safe_name = keyword.replace(" ", "_").replace("/", "-")
    output_path = os.path.join(HEATMAP_DIR, f"{safe_name}.png")
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    return output_path

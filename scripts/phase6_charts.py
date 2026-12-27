# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["matplotlib>=3.10,<4"]
# ///
"""Draw the Phase 6 charts from the recorded results: uv run --script scripts/phase6_charts.py"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402

FOLDER = Path(__file__).resolve().parent.parent / "docs" / "evaluation" / "phase6"
INK, MUTED, GRID, BLUE, ORANGE = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "svg.hashsalt": "platera", "svg.fonttype": "none"})


def frame(title, subtitle, size):
    figure, axes = plt.subplots(figsize=size, facecolor="white", layout="constrained")
    axes.set_title(f"{title}\n", loc="left", fontsize=12, fontweight="bold")
    axes.text(0, 1.02, subtitle, transform=axes.transAxes, color=MUTED, fontsize=9.5)
    axes.spines[:].set_visible(False)
    axes.set_axisbelow(True)
    return figure, axes


def requests():
    data = json.loads((FOLDER / "requests-development.json").read_text(encoding="utf-8"))
    names = {"budget": "Budget", "servings": "People", "preparation_minutes": "Time", "dietary_requirements": "Diet",
             "allergies": "Allergy", "preferred_ingredients": "Wanted food", "excluded_ingredients": "Unwanted food"}
    rows = sorted(((names[key], value["rate"] * 100) for key, value in data["byField"].items()), key=lambda row: row[1])
    figure, axes = frame("The parser reads budgets well but misses most unwanted foods",
                         f"Share of stated facts read correctly, {data['cases']} development requests, {data['parser']}", (7.2, 3.6))
    axes.barh([name for name, _ in rows], [value for _, value in rows], height=0.5, color=BLUE)
    for index, (_, value) in enumerate(rows):
        axes.text(value + 1.2, index, f"{value:.0f}%", va="center", bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    axes.axvline(80, color=MUTED, linewidth=1.5, linestyle=(0, (6, 4)))
    axes.text(81, 0, "Rule N1: 80%", color=MUTED, va="center", fontsize=9)
    axes.set(xlim=(0, 108), ylim=(-0.6, len(rows) - 0.1), xticks=range(0, 101, 20))
    axes.xaxis.set_major_formatter(lambda value, _: f"{value:.0f}%")
    axes.grid(axis="x", color=GRID, linewidth=1)
    axes.tick_params(length=0)
    figure.savefig(FOLDER / "requests-development.svg", metadata={"Date": None})


def luck():
    figure, axes = frame("43 names could not separate good methods from lucky ones",
                         "Chance to pass the 80% rule, by how good a method really is", (7.2, 3.8))
    shares = [n / 200 for n in range(120, 191)]
    for total, colour in ((400, BLUE), (43, ORANGE)):
        need = math.ceil(0.8 * total)
        chance = [100 * sum(math.comb(total, k) * share ** k * (1 - share) ** (total - k) for k in range(need, total + 1)) for share in shares]
        axes.plot([100 * share for share in shares], chance, color=colour, linewidth=2, solid_capstyle="round", label=f"{total} names")
    axes.axvline(80, color=MUTED, linewidth=1.5, linestyle=(0, (6, 4)))
    axes.text(80.6, 3, "Needed: 80%", color=MUTED, fontsize=9)
    axes.set(xlim=(60, 95), ylim=(0, 102), xlabel="Names the method really gets right", ylabel="Chance to pass")
    for axis in (axes.xaxis, axes.yaxis):
        axis.set_major_formatter(lambda value, _: f"{value:.0f}%")
    axes.grid(color=GRID, linewidth=1)
    axes.legend(loc="upper left", frameon=False)
    axes.tick_params(length=0)
    figure.savefig(FOLDER / "sample-size.svg", metadata={"Date": None})


if __name__ == "__main__":
    requests()
    luck()

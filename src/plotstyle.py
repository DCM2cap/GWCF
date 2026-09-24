"""plotstyle.py — one place for chart chrome so every figure looks the same."""
import matplotlib
import matplotlib.pyplot as plt

import config as C


def apply_style():
    plt.rcParams.update({
        "figure.facecolor": C.SURFACE, "axes.facecolor": C.SURFACE, "axes.edgecolor": C.AXIS,
        "axes.labelcolor": C.MUTED, "xtick.color": C.MUTED, "ytick.color": C.MUTED, "text.color": C.INK,
        "axes.grid": True, "grid.color": C.GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "font.family": "sans-serif", "font.size": 10, "axes.titlesize": 11,
        "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
    })


def pct_axis(ax, axis="y"):
    fmt = matplotlib.ticker.PercentFormatter(1.0, decimals=0)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)

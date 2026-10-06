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


def wilson(k, n, z=1.96):
    """95% Wilson interval for k successes in n trials. Better than p ± 1.96·se for
    small n or rates near 0, both common here. Returns (lo, hi) arrays."""
    import numpy as np
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = k / n
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return centre - half, centre + half


def ci_yerr(k, n):
    """Asymmetric yerr for ax.errorbar from Wilson bounds."""
    import numpy as np
    lo, hi = wilson(k, n); p = np.asarray(k, float) / np.asarray(n, float)
    return np.vstack([p - lo, hi - p])


def income_bins(agi, edges):
    """Bin income with left-closed edges that sit halfway between round numbers, so the
    heaps at exact $25K multiples ($150,000 = 45 students, $200,000 = 44) fall mid-bin
    instead of on an edge. Returns the bin codes and each bin's median income (plot x)."""
    import pandas as pd
    b = pd.cut(agi, edges, right=False)
    return b, agi.groupby(b, observed=True).median()


def pct_axis(ax, axis="y"):
    fmt = matplotlib.ticker.PercentFormatter(1.0, decimals=0)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)

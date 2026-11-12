"""
testing_rules.py — the one significance rule for every script in this folder.

Set 2026-11-11, replacing alpha = 0.05 with Holm (used 11-05 to 11-10).

  ALPHA  = 0.003, two-sided, family-wise.
           Roughly |t| > 3 (two-sided p = 0.0027), the hurdle Harvey, Liu & Zhu (2016, Review of
           Financial Studies 29(1), 5-68) argue a new finding should clear when many things were tested.
  METHOD = Bonferroni within each family of tests: adjusted p = min(1, m x p) for a family of m
           tests; significant when adjusted p < ALPHA (the same as raw p < ALPHA / m).
           Valid under any dependence between the tests (union bound). Holm would never reject
           fewer; Bonferroni was chosen because it is the simplest rule to explain and check by hand.
  FAMILY = one table of tests answering one question (the 20 towns; the drop-one tests; ...).
           Every table reports the raw p, the family size m, and the adjusted p, so a reader can
           apply a different rule.

The threshold was tightened AFTER the first analysis had been seen at 0.05. That is disclosed in
every write-up. Confidence intervals in the folder stay at 95% and are descriptive; significance
calls use only the adjusted p against ALPHA.
"""
import numpy as np

ALPHA = 0.003
METHOD = "Bonferroni"


def adjust(p):
    """Bonferroni-adjusted p-values for one family: min(1, m * p), m = number of tests in the family."""
    p = np.asarray(p, float)
    return np.minimum(1.0, p * np.sum(~np.isnan(p)))


def is_sig(p_adj):
    return np.asarray(p_adj, float) < ALPHA

# Random Forest folder

Prediction of award yes/no for 2025–26 general applicants. Everything here is the logistic-regression side of the comparison; the random forest itself comes next.

**Significance rule for every script** (`testing_rules.py`): α = 0.003, two-sided, family-wise, Bonferroni within each family of tests. Tables carry the raw p, the family size m and the adjusted p. Set on 2026-11-11, replacing α = 0.05 with Holm; it was tightened after results had been seen at 0.05.

| read | script | what it is |
|---|---|---|
| `model_03_improved.md` | `model_03_improved.py` | **Start here.** The current best simple model: AGI spline + expected awards + GPA. Brier skill 0.265, AUC 0.84 on 2026. The bar for the forest. |
| `model_01_methods.md` | `model_01_award.py` | The original four-predictor model: math, diagnostics, twelve assumption checks. Superseded as the bar, kept for the methods. |
| `eda_01_regression.md` | `eda_01_regression.py` | Bivariate EDA and EDA on the original model (where it is wrong, influence, AGI shape). |
| `model_02_bootstrap.md` | `model_02_bootstrap.py` | The person-level bootstrap with refitting, used for every out-of-sample comparison. |

Run order, from the repo root (needs `statsmodels`, `scikit-learn`, `patsy`, `matplotlib`):

```
python "Random Forest/model_01_award.py"        # 1 min
python "Random Forest/eda_01_regression.py"     # 1 min
python "Random Forest/model_02_bootstrap.py"    # 15 min
python "Random Forest/model_03_improved.py"     # 12 min
```

`eda_01` and `model_03` read tables or functions from the earlier scripts, so run in this order. Outputs go to `tables/` and `figures/` in this folder.

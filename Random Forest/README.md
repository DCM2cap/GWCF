# Random Forest folder

Prediction of award yes/no for 2025–26 general applicants: logistic regressions, then a random forest compared against the best of them. Result: the forest does not beat the logistic model.

**Significance rule for every script** (`testing_rules.py`): α = 0.003, two-sided, family-wise, Bonferroni within each family of tests. Tables carry the raw p, the family size m and the adjusted p. Set on 2026-11-11, replacing α = 0.05 with Holm; it was tightened after results had been seen at 0.05.

| read | script | what it is |
|---|---|---|
| `model_03_improved.md` | `model_03_improved.py` | **Start here.** The final model: AGI spline + expected awards + GPA. Brier skill 0.265, AUC 0.84 on 2026. |
| `model_04_forest.md` | `model_04_forest.py` | The random forest (ISLP ch. 8), tuned inside 2025 and scored on 2026 once. Skill 0.237, AUC 0.83: no better than the logistic model, and it finds no structure the logistic model missed. |
| `model_01_methods.md` | `model_01_award.py` | The original four-predictor model: math, diagnostics, twelve assumption checks. Superseded as the bar, kept for the methods. |
| `eda_01_regression.md` | `eda_01_regression.py` | Bivariate EDA and EDA on the original model (where it is wrong, influence, AGI shape). |
| `model_02_bootstrap.md` | `model_02_bootstrap.py` | The person-level bootstrap with refitting, used for every out-of-sample comparison. |

Run order, from the repo root (needs `statsmodels`, `scikit-learn`, `patsy`, `matplotlib`):

```
python "Random Forest/model_01_award.py"        # 1 min
python "Random Forest/eda_01_regression.py"     # 1 min
python "Random Forest/model_02_bootstrap.py"    # 15 min
python "Random Forest/model_03_improved.py"     # 12 min
python "Random Forest/model_04_forest.py"       # about 2 hours on 2 cores (the bootstrap)
```

`eda_01`, `model_03` and `model_04` read tables or functions from the earlier scripts, so run in this order. Outputs go to `tables/` and `figures/` in this folder.

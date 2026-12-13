"""
model_04_forest.py — the random forest, compared against the final logistic model.

Built 2026-11-19. Follows ISLP (James, Witten, Hastie, Tibshirani & Taylor, An Introduction to
Statistical Learning with Applications in Python, 2023), chapter 8, with four departures that the
write-up (model_04_forest.md) justifies: probabilities scored by Brier instead of majority votes,
leaf size tuned for calibration, permutation importance alongside Gini importance, and an
out-of-time test (train 2025, test 2026) instead of a random split.

Two input sets:
  A  the final logistic model's inputs: AGI, expected awards, GPA percentile, GPA-missing flag.
     The clean test: any gain over the logistic model is nonlinearity and interactions.
  B  everything known at application time: A + match count, Worcester, woman, HS senior,
     prior award. Does the forest find something the logistic tests threw out?
Trees split on thresholds, so AGI and expected awards enter raw: log, square root and spline
transforms give the same trees.

Order of work (2026 is touched once, in step 6):
  1. sample and features (model_03's add_features, so both models see identical data)
  2. tuning inside 2025: repeated grouped 5-fold CV over min_samples_leaf x max_features, scored
     by Brier. max_features = all predictors is bagging (ISLP p. 346), so the grid compares
     bagging with random forests. Choice by the one-standard-error rule (ISLP p. 240): the
     simplest setting (largest leaf, then fewest predictors per split) within one SE of the best.
  3. calibration on 2025 from out-of-bag predictions (ISLP p. 345: OOB error approximates
     leave-one-out CV). Platt scaling is used only if it lowers the cross-validated OOB Brier.
  4. a single depth-3 tree, for a picture of the first splits (ISLP 8.1.2, lab 8.3.1)
  5. settings frozen and saved (tables/m04_frozen_settings.csv) BEFORE 2026 is scored
  6. one score on 2026: Brier, Brier skill, AUC, calibration; all students and 1+ match.
     Declared sensitivity (point estimate only, chooses nothing): forest A at the best-CV setting
     instead of the one-SE rule's simpler one.
  7. paired person bootstrap against the logistic model (model_02's machinery), B = 2,000,
     settings held fixed, Bonferroni at alpha = 0.003 (testing_rules.py)
  8. interpretation: permutation importance on 2026 (Brier increase when a predictor is
     shuffled) and Gini importance; partial dependence for AGI and expected awards against the
     logistic model's curves

Bootstrap note: the forests are refit with 500 trees in each replicate (1,000 in the main fit).
ISLP p. 344-347: test error settles well before 500 trees. Fewer trees add a little Monte Carlo
noise to the forest's predictions, which if anything works against the forest.

Tables -> tables/m04_*.csv; figures -> figures/m04_*.png.
Run from the repo root: python "Random Forest/model_04_forest.py"
(about 2 hours on 2 cores, almost all of it the bootstrap; set B_RUN below to try it quickly)
"""
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "src"))

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

import model_03_improved as M3
from model_01_award import load_sample
from model_02_bootstrap import bootstrap, logit_model, one_run, summarize_diffs, summarize_models
from testing_rules import ALPHA

warnings.filterwarnings("ignore")
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
TABLE_DIR, FIG_DIR = HERE / "tables", HERE / "figures"
T = lambda name, df: df.to_csv(TABLE_DIR / f"m04_{name}.csv")
SEED = 20261119
B_RUN = 2000                      # bootstrap replicates; the smallest p is 1/B, x3 for the family < 0.003
N_TREES, N_TREES_TUNE, N_TREES_BOOT = 1000, 300, 500
CV_SEEDS, CV_FOLDS = 4, 5

FEATS = {
    "A": ["agi", "exp_awards", "gpa_p", "gpa_missing"],
    "B": ["agi", "exp_awards", "gpa_p", "gpa_missing", "n_matched", "worc", "woman", "senior", "prior_award"],
}
GRID = {
    "A": {"min_samples_leaf": [5, 10, 20, 40, 80], "max_features": [1, 2, 3, 4]},   # 4 = all = bagging
    "B": {"min_samples_leaf": [5, 10, 20, 40, 80], "max_features": [1, 3, 5, 9]},   # 9 = all = bagging
}
LOGIT = "logistic final (AGI spline, expected awards, GPA)"
FA, FB, TREE = "forest A (same inputs as logistic)", "forest B (all inputs)", "single tree (depth 3)"
COMPARISONS = {"forest vs logistic": [(LOGIT, FA), (LOGIT, FB), (FA, FB)]}


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


# ---- models as fit(train) -> predict(test) functions, for the bootstrap --------------------
def forest_model(feats, leaf, mf, platt, n_trees):
    def run(tr, te):
        X, y = tr[feats].to_numpy(float), tr.y.to_numpy(int)
        if platt:
            # collapse bootstrap duplicates into weights so a row's twin can't be in-bag while the
            # row itself is out-of-bag (that would make the OOB probabilities optimistic)
            key = tr.index.to_numpy()
            uniq, first, counts = np.unique(key, return_index=True, return_counts=True)
            Xu, yu = X[first], y[first]
            rf = RandomForestClassifier(n_estimators=n_trees, min_samples_leaf=leaf, max_features=mf,
                                        oob_score=True, random_state=SEED, n_jobs=-1).fit(Xu, yu, sample_weight=counts)
            cal = LogisticRegression().fit(logit(rf.oob_decision_function_[:, 1]).reshape(-1, 1), yu, sample_weight=counts)
            return cal.predict_proba(logit(rf.predict_proba(te[feats].to_numpy(float))[:, 1]).reshape(-1, 1))[:, 1]
        rf = RandomForestClassifier(n_estimators=n_trees, min_samples_leaf=leaf, max_features=mf,
                                    random_state=SEED, n_jobs=-1).fit(X, y)
        return rf.predict_proba(te[feats].to_numpy(float))[:, 1]
    return run


def tree_model(feats):
    def run(tr, te):
        t = DecisionTreeClassifier(max_depth=3, min_samples_leaf=40, random_state=SEED)
        return t.fit(tr[feats].to_numpy(float), tr.y.to_numpy(int)).predict_proba(te[feats].to_numpy(float))[:, 1]
    return run


def main():
    TABLE_DIR.mkdir(exist_ok=True); FIG_DIR.mkdir(exist_ok=True)

    # ---- 1. sample and features --------------------------------------------------------------
    a, _ = load_sample()
    a, _, spline_info = M3.add_features(a.reset_index(drop=True))
    a["prior_award"] = a.prior_award.fillna(False).astype(int)
    tr25 = a[a.year == 2025].reset_index(drop=True)
    print(f"=== 1. sample: {len(a)} students (2025: {len(tr25)}, 2026: {(a.year == 2026).sum()}); "
          f"significance rule alpha = {ALPHA}, Bonferroni per family ===")
    for k, v in FEATS.items():
        print(f"input set {k}: {', '.join(v)}")

    # ---- 2. tuning inside 2025 ---------------------------------------------------------------
    print(f"\n=== 2. tuning inside 2025: {CV_SEEDS} x {CV_FOLDS}-fold CV grouped by person, Brier, "
          f"{N_TREES_TUNE} trees (2026 not used) ===")
    y25, g25 = tr25.y.to_numpy(int), tr25.person.to_numpy()
    chosen, best_cv, cv_tables = {}, {}, {}
    for k, feats in FEATS.items():
        X25 = tr25[feats].to_numpy(float)
        folds = [list(StratifiedGroupKFold(CV_FOLDS, shuffle=True, random_state=SEED + s).split(X25, y25, g25))
                 for s in range(CV_SEEDS)]
        rows = []
        for leaf in GRID[k]["min_samples_leaf"]:
            for mf in GRID[k]["max_features"]:
                sc = []
                for split in folds:
                    for itr, ite in split:
                        rf = RandomForestClassifier(n_estimators=N_TREES_TUNE, min_samples_leaf=leaf, max_features=mf,
                                                    random_state=SEED, n_jobs=-1).fit(X25[itr], y25[itr])
                        sc.append(brier(y25[ite], rf.predict_proba(X25[ite])[:, 1]))
                rows.append({"min_samples_leaf": leaf, "max_features": mf,
                             "bagging": mf == len(feats), "cv_brier": np.mean(sc),
                             "se": np.std(sc, ddof=1) / np.sqrt(len(sc))})
        cv = pd.DataFrame(rows)
        best = cv.loc[cv.cv_brier.idxmin()]
        ok = cv[cv.cv_brier <= best.cv_brier + best.se]            # one-standard-error rule
        pick = ok.sort_values(["min_samples_leaf", "max_features"], ascending=[False, True]).iloc[0]
        chosen[k] = {"min_samples_leaf": int(pick.min_samples_leaf), "max_features": int(pick.max_features)}
        best_cv[k] = {"min_samples_leaf": int(best.min_samples_leaf), "max_features": int(best.max_features)}
        cv["chosen"] = (cv.min_samples_leaf == pick.min_samples_leaf) & (cv.max_features == pick.max_features)
        base = np.mean([brier(y25[ite], np.full(len(ite), y25[itr].mean())) for split in folds for itr, ite in split])
        cv["cv_skill"] = 1 - cv.cv_brier / base
        cv_tables[k] = cv
        piv = cv.pivot(index="min_samples_leaf", columns="max_features", values="cv_brier")
        print(f"\n--- set {k}: CV Brier by leaf size (rows) and predictors per split (columns; "
              f"{len(feats)} = bagging); base rate {base:.4f} ---")
        print(piv.round(4).to_string())
        bag = cv[cv.bagging].cv_brier.min(); rfb = cv[~cv.bagging].cv_brier.min()
        print(f"best setting: leaf {int(best.min_samples_leaf)}, {int(best.max_features)} per split, "
              f"Brier {best.cv_brier:.4f} (SE {best.se:.4f}); best bagging {bag:.4f}, best random forest {rfb:.4f}")
        print(f"one-SE rule picks: leaf {chosen[k]['min_samples_leaf']}, {chosen[k]['max_features']} per split, "
              f"Brier {pick.cv_brier:.4f}")
        T(f"tuning_{k}", cv)

    # ---- 3. calibration on 2025, out-of-bag --------------------------------------------------
    print(f"\n=== 3. calibration on 2025 from out-of-bag predictions ({N_TREES} trees) ===")
    platt = {}; oob_rows = []
    for k, feats in FEATS.items():
        X25 = tr25[feats].to_numpy(float)
        rf = RandomForestClassifier(n_estimators=N_TREES, oob_score=True, random_state=SEED, n_jobs=-1,
                                    **chosen[k]).fit(X25, y25)
        p = rf.oob_decision_function_[:, 1]
        cvf = StratifiedGroupKFold(CV_FOLDS, shuffle=True, random_state=SEED)
        p_pl = cross_val_predict(LogisticRegression(), logit(p).reshape(-1, 1), y25, groups=g25, cv=cvf,
                                 method="predict_proba")[:, 1]
        b_raw, b_pl = brier(y25, p), brier(y25, p_pl)
        platt[k] = bool(b_pl < b_raw)
        q = pd.qcut(p, 5, labels=[f"Q{i}" for i in range(1, 6)], duplicates="drop")
        cal = pd.DataFrame({"p": p, "y": y25}).groupby(q, observed=True).agg(n=("y", "size"), mean_pred=("p", "mean"),
                                                                               actual=("y", "mean"))
        print(f"\n--- set {k}: OOB calibration by fifths ---\n{cal.round(3).to_string()}")
        print(f"OOB Brier raw {b_raw:.4f}; with Platt scaling (cross-validated) {b_pl:.4f} -> "
              f"{'use Platt' if platt[k] else 'no recalibration'}")
        cal.insert(0, "set", k); oob_rows.append(cal)
        oob_rows.append(pd.DataFrame({"set": [k], "n": [np.nan], "mean_pred": [b_raw], "actual": [b_pl]},
                                     index=["(Brier raw | Platt)"]))
    T("oob_calibration_2025", pd.concat(oob_rows))

    # ---- 4. a single depth-3 tree ------------------------------------------------------------
    print("\n=== 4. a single depth-3 tree on 2025, input set A (min 40 students per leaf) ===")
    tree = DecisionTreeClassifier(max_depth=3, min_samples_leaf=40, random_state=SEED).fit(
        tr25[FEATS["A"]].to_numpy(float), y25)
    names = ["AGI", "expected awards", "GPA percentile", "GPA missing"]
    print(export_text(tree, feature_names=names, show_weights=False, decimals=3))
    _tree_figure(tree, names)

    # ---- 5. freeze the settings --------------------------------------------------------------
    frozen = pd.DataFrame([{"set": k, "inputs": ", ".join(FEATS[k]), **chosen[k], "platt": platt[k],
                            "n_trees": N_TREES, "random_state": SEED, "frozen_at": pd.Timestamp.now().isoformat(timespec="seconds")}
                           for k in FEATS]).set_index("set")
    print("\n=== 5. frozen settings (saved before 2026 is scored) ===\n" + frozen.to_string())
    T("frozen_settings", frozen)

    # ---- 6. one score on 2026 ----------------------------------------------------------------
    models_full = {"base rate": logit_model([]),
                   LOGIT: logit_model(M3.SPECS[M3.CHOSEN]),
                   FA: forest_model(FEATS["A"], chosen["A"]["min_samples_leaf"], chosen["A"]["max_features"], platt["A"], N_TREES),
                   FB: forest_model(FEATS["B"], chosen["B"]["min_samples_leaf"], chosen["B"]["max_features"], platt["B"], N_TREES),
                   TREE: tree_model(FEATS["A"])}
    models_boot = dict(models_full)
    models_boot[FA] = forest_model(FEATS["A"], chosen["A"]["min_samples_leaf"], chosen["A"]["max_features"], platt["A"], N_TREES_BOOT)
    models_boot[FB] = forest_model(FEATS["B"], chosen["B"]["min_samples_leaf"], chosen["B"]["max_features"], platt["B"], N_TREES_BOOT)
    results = {}
    for sample, d in [("all students", a), ("1+ match", a[a.n_matched > 0].reset_index(drop=True))]:
        tr, te = d[d.year == 2025], d[d.year == 2026]
        point, preds = one_run(tr, te, models_full)
        print(f"\n=== 6. train 2025 -> test 2026, {sample} (test n = {len(te)}) ===")
        for m in models_full:
            print(f"{m:52s} Brier {point[f'brier|{m}']:.4f}  skill {point[f'bss|{m}']:.3f}  AUC {point[f'auc|{m}']:.3f}")
        # declared sensitivity, not used for any choice: forest A at the setting with the best CV Brier,
        # instead of the one-SE rule's simpler setting, so the forest is not judged only in its simpler form
        sens = forest_model(FEATS["A"], best_cv["A"]["min_samples_leaf"], best_cv["A"]["max_features"], platt["A"], N_TREES)(tr, te)
        y = te.y.to_numpy(float)
        point["sens_brier"] = brier(y, sens); point["sens_bss"] = 1 - point["sens_brier"] / point["brier|base rate"]
        point["sens_auc"] = roc_auc_score(y, sens)
        print(f"{'sensitivity: forest A at best-CV setting ' + str(best_cv['A']):52s} Brier {point['sens_brier']:.4f}  "
              f"skill {point['sens_bss']:.3f}  AUC {point['sens_auc']:.3f}   (point estimate only)")
        results[sample] = dict(point=point, preds=preds, tr=tr, te=te)
        T(f"sensitivity_bestcv_{'all' if sample == 'all students' else '1plus'}",
          pd.Series({"setting": str(best_cv["A"]), "brier": point["sens_brier"], "bss": point["sens_bss"], "auc": point["sens_auc"]}).to_frame("value"))

    # ---- 7. paired bootstrap -----------------------------------------------------------------
    for sample, d in [("all students", a), ("1+ match", a[a.n_matched > 0].reset_index(drop=True))]:
        r = results[sample]
        t0 = time.time()
        boot, fails = bootstrap(d, "person", B_RUN, SEED, models=models_boot)
        print(f"\n=== 7. person bootstrap, {sample}: {len(boot)} replicates ({fails} failed) in {time.time() - t0:.0f}s ===")
        ms = summarize_models(r["point"], boot, models_full)
        print(ms[["brier", "bss", "bss_lo", "bss_hi", "auc", "auc_lo", "auc_hi"]].round(4).to_string())
        df = summarize_diffs(r["point"], boot, "person (refit)", COMPARISONS)
        print("--- paired differences in 2026 Brier (positive = the second model is better) ---")
        print(df.drop(columns="bootstrap").to_string(index=False, float_format=lambda v: f"{v:.5f}"))
        tag = "all" if sample == "all students" else "1plus"
        T(f"models_{tag}", ms); T(f"diffs_{tag}", df.set_index("comparison"))
        r.update(ms=ms, diffs=df)

    # ---- calibration on 2026 -----------------------------------------------------------------
    r = results["all students"]; te = r["te"]
    rows = []
    for m in (LOGIT, FA, FB):
        p = r["preds"][m]
        q = pd.qcut(p, 5, labels=[f"Q{i}" for i in range(1, 6)], duplicates="drop")
        c = pd.DataFrame({"p": p, "y": te.y.to_numpy()}).groupby(q, observed=True).agg(
            n=("y", "size"), mean_pred=("p", "mean"), actual=("y", "mean"))
        c.insert(0, "model", m); rows.append(c)
    cal26 = pd.concat(rows)
    print("\n=== calibration on 2026 by fifths of predicted probability ===\n" + cal26.round(3).to_string())
    T("calibration_2026", cal26)

    # ---- 8. interpretation -------------------------------------------------------------------
    print("\n=== 8. interpretation (models fitted on 2025) ===")
    tr, te = r["tr"], r["te"]
    fitted = {}
    for k in FEATS:
        fitted[k] = RandomForestClassifier(n_estimators=N_TREES, random_state=SEED, n_jobs=-1, **chosen[k]).fit(
            tr[FEATS[k]].to_numpy(float), tr.y.to_numpy(int))
    imp_rows = []
    rng = np.random.default_rng(SEED)
    for k in FEATS:
        fm = models_full[FA if k == "A" else FB]
        cal = None
        if platt[k]:
            rfk = RandomForestClassifier(n_estimators=N_TREES, oob_score=True, random_state=SEED, n_jobs=-1, **chosen[k]).fit(
                tr[FEATS[k]].to_numpy(float), tr.y.to_numpy(int))
            cal = LogisticRegression().fit(logit(rfk.oob_decision_function_[:, 1]).reshape(-1, 1), tr.y.to_numpy(int))
        def predict(frame, k=k, cal=cal):
            p = fitted[k].predict_proba(frame[FEATS[k]].to_numpy(float))[:, 1]
            return cal.predict_proba(logit(p).reshape(-1, 1))[:, 1] if cal is not None else p
        base_b = brier(te.y, predict(te))
        for j, f in enumerate(FEATS[k]):
            inc = []
            for _ in range(50):
                d = te.copy(); d[f] = rng.permutation(d[f].to_numpy())
                inc.append(brier(te.y, predict(d)) - base_b)
            imp_rows.append({"set": k, "predictor": f, "perm_brier_increase": np.mean(inc),
                             "perm_sd": np.std(inc, ddof=1), "gini_importance": fitted[k].feature_importances_[j]})
        fitted[f"predict_{k}"] = predict
    imp = pd.DataFrame(imp_rows).sort_values(["set", "perm_brier_increase"], ascending=[True, False]).set_index(["set", "predictor"])
    print("--- permutation importance on 2026 (increase in Brier when shuffled, 50 shuffles) vs Gini importance ---")
    print(imp.round(5).to_string()); T("importance", imp)

    # partial dependence: average prediction over all 1,602 students with one input set to v
    log_run = logit_model(M3.SPECS[M3.CHOSEN])

    def set_col(frame, col, v):
        d = frame.copy(); d[col] = v
        if col == "agi":
            d["l2agi"] = np.log2(v)
            from patsy import build_design_matrices
            S = np.asarray(build_design_matrices([spline_info], d)[0])
            for j, c in enumerate(M3.SPL):
                d[c] = S[:, j]
        if col == "exp_awards":
            d["sqrt_ea"] = np.sqrt(v)
        return d

    grids = {"agi": np.exp(np.linspace(np.log(15e3), np.log(6e5), 40)),
             "exp_awards": np.linspace(0, a.exp_awards.quantile(0.98), 40)}
    pd_rows = []
    for col, grid in grids.items():
        for v in grid:
            d = set_col(a, col, v)
            pd_rows.append({"input": col, "value": v, "logistic": log_run(tr, d).mean(),
                            "forest_A": fitted["predict_A"](d).mean(), "forest_B": fitted["predict_B"](d).mean()})
    pdp = pd.DataFrame(pd_rows)
    show = pdp.groupby("input", group_keys=False).apply(lambda d: d.iloc[[0, 8, 16, 24, 32, 39]])
    print("\n--- partial dependence (average predicted award chance), selected points ---")
    print(show.round(3).to_string(index=False)); T("partial_dependence", pdp.set_index("input"))

    _figures()


def _tree_figure(tree, names):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(16, 7))
    plot_tree(tree, feature_names=names, class_names=["no award", "award"], filled=True, rounded=True,
              impurity=False, proportion=True, precision=2, fontsize=9, ax=ax)
    ax.set_title("A single depth-3 classification tree, 2025, input set A (min 40 students per leaf). "
                 "'value' = share without / with an award.", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "m04_tree.png", dpi=150); plt.close(fig)


def _figures():
    """Draws the two summary figures from the saved tables, so they can be redrawn without refitting:
    python -c "import sys; sys.path.insert(0, 'Random Forest'); import model_04_forest as M; M._figures()" """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import NullFormatter
    BLUE, ORANGE, GREEN, GREY = "#1f77b4", "#ff7f0e", "#2ca02c", "0.5"
    cols = {LOGIT: BLUE, FA: ORANGE, FB: GREEN}
    ms_all = pd.read_csv(TABLE_DIR / "m04_models_all.csv", index_col=0)
    ms_1 = pd.read_csv(TABLE_DIR / "m04_models_1plus.csv", index_col=0)
    cal26 = pd.read_csv(TABLE_DIR / "m04_calibration_2026.csv", index_col=0)
    imp = pd.read_csv(TABLE_DIR / "m04_importance.csv", index_col=[0, 1])
    pdp = pd.read_csv(TABLE_DIR / "m04_partial_dependence.csv")
    a, _ = load_sample()
    a, _, _ = M3.add_features(a.reset_index(drop=True))

    fig, ax = plt.subplots(1, 3, figsize=(17, 4.8), gridspec_kw={"width_ratios": [1.3, 1, 1]})
    names = [TREE, LOGIT, FA, FB]
    for k, (ms, mk, lab) in enumerate([(ms_all, "o", "all students"), (ms_1, "s", "1+ match")]):
        y = np.arange(len(names))[::-1] + (0.5 - k) * 0.3
        ax[0].errorbar(ms.loc[names, "bss"], y, xerr=[ms.loc[names, "bss"] - ms.loc[names, "bss_lo"],
                                                       ms.loc[names, "bss_hi"] - ms.loc[names, "bss"]],
                       fmt=mk, color=BLUE if k == 0 else ORANGE, capsize=3, ms=5, label=lab)
    ax[0].set_yticks(np.arange(len(names))[::-1]); ax[0].set_yticklabels(names, fontsize=8)
    ax[0].axvline(0, color=GREY, lw=0.8, ls="--"); ax[0].legend(fontsize=7, frameon=False)
    ax[0].set_xlabel("Brier skill score on 2026 (95% person-bootstrap interval)")
    ax[0].set_title(f"(a) out-of-sample skill, trained on 2025 (B = {B_RUN})", fontsize=9)

    ax[1].plot([0, 0.75], [0, 0.75], color=GREY, lw=0.8, ls="--")
    for m in (LOGIT, FA, FB):
        c = cal26[cal26.model == m]
        ax[1].plot(c.mean_pred, c.actual, "o-", color=cols[m], label=m.split(" (")[0], ms=4)
    ax[1].set_xlabel("mean predicted probability (fifths)"); ax[1].set_ylabel("actual award rate")
    ax[1].legend(fontsize=7, frameon=False); ax[1].set_title("(b) calibration on 2026", fontsize=9)

    ia = imp.loc["B"].sort_values("perm_brier_increase")
    ax[2].barh(range(len(ia)), ia.perm_brier_increase, xerr=ia.perm_sd, color=GREEN, alpha=0.8)
    ax[2].set_yticks(range(len(ia))); ax[2].set_yticklabels(ia.index, fontsize=8)
    ax[2].axvline(0, color="0.2", lw=0.8)
    ax[2].set_xlabel("increase in 2026 Brier when shuffled")
    ax[2].set_title("(c) permutation importance, forest B (all inputs)", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG_DIR / "m04_forest.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    for axi, col, lab in [(ax[0], "agi", "AGI"), (ax[1], "exp_awards", "expected awards")]:
        d = pdp[pdp.input == col]
        axi.plot(d.value, d.logistic, color=BLUE, label="logistic (final)")
        axi.plot(d.value, d.forest_A, color=ORANGE, label="forest A")
        axi.plot(d.value, d.forest_B, color=GREEN, ls="--", label="forest B")
        rug = a[col][(a[col] >= d.value.min()) & (a[col] <= d.value.max())]
        axi.plot(rug, np.full(len(rug), 0.004), "|", color="0.6", ms=6, alpha=0.3)
        axi.set_xlabel(lab); axi.set_ylim(0, max(d[["logistic", "forest_A", "forest_B"]].max()) * 1.05)
        axi.set_ylabel("average predicted award chance")
        if col == "agi":
            axi.set_xscale("log"); axi.set_xticks([20e3, 50e3, 100e3, 200e3, 500e3])
            axi.set_xticklabels(["$20K", "$50K", "$100K", "$200K", "$500K"])
            axi.xaxis.set_minor_formatter(NullFormatter())
    ax[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Partial dependence: each input varied with the others as they are (models fitted on 2025; "
                 "ticks = where students are)", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "m04_partial_dependence.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()

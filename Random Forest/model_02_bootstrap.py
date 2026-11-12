"""
model_02_bootstrap.py — the proper bootstrap for the out-of-sample comparison.

Built 2026-11-10. Replaces the test-set-only bootstrap in model_01_award.py §7, whose intervals
were too narrow: it held the 2025 fit fixed and resampled only the 2026 test students, so it
ignored the uncertainty in the fitted coefficients.

Design (one replicate):
  1. Draw people with replacement from everyone in the sample (1,575 people). A person brings
     ALL their rows: the 27 who applied in both years bring a 2025 row and a 2026 row. Keeping
     each person whole keeps the link between their training row and their test row.
  2. The drawn 2025 rows are the training set; the drawn 2026 rows are the test set.
  3. Refit every model on the training set, score it on the test set (Brier, Brier skill score
     against the training-set award rate, AUC).
  4. Record every model's scores, and the differences between models scored on the SAME
     resampled students (paired), which is what "does model A beat model B" needs.
B = 10,000 replicates. 95% percentile intervals (descriptive). Two-sided bootstrap p-value for a
difference = 2 x min(share of replicates above 0, share below 0), floored at 1/B. Bonferroni within
each family of differences at alpha = 0.003 (testing_rules.py). B is 10,000 because the smallest
p a bootstrap can report is 1/B: with a family of 4, significance at 0.003 needs p < 0.00075.

Also run, for comparison:
  - the OLD bootstrap (fixed 2025 fit, resample 2026 students only), to show how much it understated
  - a TOWN-level cluster bootstrap, as a sensitivity check for geographic dependence (town-restricted
    funds; the Dudley/Douglas result). Stratified: Worcester (one town, 23% of the sample) is its own
    stratum, resampled by person; the other 125 towns are resampled as whole clusters. Without the
    stratum, about 37% of resamples ((125/126)^126) draw no Worcester at all, the Worcester column
    is all zeros, and the models cannot be fit; dropping those replicates would bias the result.
  - every model again on students with 1+ match (the 75 zero-match students are free points).

The resampling engine (bootstrap()) takes models as fit-and-predict functions, so the random
forest can be dropped into the same comparison later.

What this still does NOT capture: students competing for the same fund's fixed awards (they are
in many funds' pools at once, so funds cannot be resampled as clusters), and year-to-year change
(it treats 2026 students as a sample of "2026-like" applicants; 2027 may differ).

Reads data/processed via model_01_award.load_sample(). Tables -> tables/m02_*.csv;
figure -> figures/m02_bootstrap.png. Run from the repo root: python "Random Forest/model_02_bootstrap.py"
"""
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "src"))

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.metrics import roc_auc_score
from testing_rules import ALPHA, adjust

from model_01_award import load_sample

warnings.filterwarnings("ignore")
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
TABLE_DIR, FIG_DIR = HERE / "tables", HERE / "figures"
T = lambda name, df: df.to_csv(TABLE_DIR / f"m02_{name}.csv")
SEED = 20261110
B = 10000
B_TOWN = 4000

FEATS = {"AGI": "l2agi", "matches": "n_matched", "Worcester": "worc", "woman": "woman"}
ALL4 = list(FEATS.values())


# ---- models: each is fit(train) -> predict(test) ----------------------------------------
def logit_model(cols):
    """Unpenalized logistic regression on the given columns (no year term: one training year)."""
    def run(tr, te):
        if not cols:                                            # base rate
            return np.full(len(te), tr.y.mean())
        X = sm.add_constant(tr[cols].to_numpy(float), has_constant="add")
        res = sm.Logit(tr.y.to_numpy(float), X).fit(disp=0, method="newton", maxiter=100)
        return res.predict(sm.add_constant(te[cols].to_numpy(float), has_constant="add"))
    return run


MODELS = {"base rate": logit_model([]),
          "only AGI": logit_model(["l2agi"]),
          "only matches": logit_model(["n_matched"]),
          "only Worcester": logit_model(["worc"]),
          "all four": logit_model(ALL4)}
for lab, col in FEATS.items():
    MODELS[f"all four minus {lab}"] = logit_model([c for c in ALL4 if c != col])

# differences to test (A minus B in Brier: positive = B is better, i.e. lower Brier)
COMPARISONS = {
    "vs base rate": [("base rate", "all four"), ("base rate", "only matches"), ("base rate", "only AGI")],
    "drop one": [(f"all four minus {lab}", "all four") for lab in FEATS],
    "all four vs only matches": [("only matches", "all four")],
}


def scores(y, preds, base_brier):
    out = {}
    for name, p in preds.items():
        bs = np.mean((p - y) ** 2)
        out[f"brier|{name}"] = bs
        out[f"bss|{name}"] = 1 - bs / base_brier
        out[f"auc|{name}"] = roc_auc_score(y, p) if np.std(p) > 0 and 0 < y.mean() < 1 else np.nan
    return out


def one_run(tr, te, models=None):
    preds = {name: f(tr, te) for name, f in (models or MODELS).items()}
    y = te.y.to_numpy(float)
    return scores(y, preds, np.mean((preds["base rate"] - y) ** 2)), preds


def bootstrap(a, cluster_col, n_rep, seed, strata_col=None, models=None):
    """Cluster bootstrap: draw clusters with replacement; each brings all its rows (both years).
    With strata_col, clusters are drawn separately within each stratum, keeping each stratum's
    number of clusters fixed."""
    rng = np.random.default_rng(seed)
    strata = a[strata_col] if strata_col else pd.Series(0, index=a.index)
    pools = []                                                  # per stratum: list of row-position arrays
    for _, d in a.groupby(strata):
        g = d.groupby(cluster_col).indices
        pools.append([d.index.to_numpy()[v] for v in g.values()])
    rows, fails = [], 0
    for _ in range(n_rep):
        idx = np.concatenate([arrs[i] for arrs in pools for i in rng.integers(0, len(arrs), len(arrs))])
        d = a.iloc[idx]
        tr, te = d[d.year == 2025], d[d.year == 2026]
        try:
            s, _ = one_run(tr, te, models)
            s["n_train"], s["n_test"] = len(tr), len(te)
            rows.append(s)
        except Exception:                                       # e.g. separation in a tiny resample
            fails += 1
    return pd.DataFrame(rows), fails


def old_bootstrap(preds_orig, y, n_rep, seed):
    """The model_01 version: fits held fixed, resample test students only."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(y), size=(n_rep, len(y)))
    rows = []
    for i in idx:
        p = {k: v[i] for k, v in preds_orig.items()}
        rows.append(scores(y[i], p, np.mean((p["base rate"] - y[i]) ** 2)))
    return pd.DataFrame(rows)


def summarize_models(point, boot, models=None):
    rows = []
    for name in (models or MODELS):
        r = {"model": name}
        for m in ("brier", "bss", "auc"):
            v = boot[f"{m}|{name}"].dropna()
            r[m] = point[f"{m}|{name}"]
            r[f"{m}_lo"], r[f"{m}_hi"] = np.percentile(v, [2.5, 97.5])
            r[f"{m}_se"] = v.std(ddof=1)
        rows.append(r)
    return pd.DataFrame(rows).set_index("model")


def summarize_diffs(point, boot, label, comparisons=None):
    rows = []
    for fam, pairs in (comparisons or COMPARISONS).items():
        for a_, b_ in pairs:
            d = boot[f"brier|{a_}"] - boot[f"brier|{b_}"]
            p = 2 * min((d > 0).mean(), (d < 0).mean())
            rows.append({"family": fam, "comparison": f"Brier({a_}) − Brier({b_})",
                         "delta": point[f"brier|{a_}"] - point[f"brier|{b_}"],
                         "lo": np.percentile(d, 2.5), "hi": np.percentile(d, 97.5),
                         "share_positive": (d > 0).mean(), "p_boot": max(p, 1 / len(d))})
    out = pd.DataFrame(rows)
    out["m"] = out.groupby("family").p_boot.transform("size")
    out["p_adj"] = out.groupby("family").p_boot.transform(lambda s: adjust(s.to_numpy()))
    out["significant"] = out.p_adj < ALPHA
    out.insert(0, "bootstrap", label)
    return out


def main():
    TABLE_DIR.mkdir(exist_ok=True); FIG_DIR.mkdir(exist_ok=True)
    a, _ = load_sample()
    a = a.reset_index(drop=True)
    a["town_c"] = np.where(a.worc == 1, "W|" + a.person, a.town.fillna("(no town)"))   # Worcester: by person

    results = {}
    for sample_name, d in [("all students", a), ("1+ match", a[a.n_matched > 0].reset_index(drop=True))]:
        print(f"\n######## {sample_name} (n = {len(d)}) ########")
        tr, te = d[d.year == 2025], d[d.year == 2026]
        point, preds = one_run(tr, te)
        y = te.y.to_numpy(float)

        t0 = time.time()
        boot_p, fails_p = bootstrap(d, "person", B, SEED)
        print(f"person bootstrap: {len(boot_p)} replicates ({fails_p} failed) in {time.time() - t0:.0f}s; "
              f"train n {boot_p.n_train.min()}–{boot_p.n_train.max()}, test n {boot_p.n_test.min()}–{boot_p.n_test.max()}")
        t0 = time.time()
        boot_t, fails_t = bootstrap(d, "town_c", B_TOWN, SEED + 1, strata_col="worc")
        print(f"town bootstrap: {len(boot_t)} replicates ({fails_t} failed) in {time.time() - t0:.0f}s")
        boot_o = old_bootstrap(preds, y, B, SEED + 2)

        ms = summarize_models(point, boot_p)
        print("\n--- each model on 2026 (trained on 2025), 95% person-bootstrap intervals ---")
        print(ms[["brier", "brier_lo", "brier_hi", "bss", "bss_lo", "bss_hi", "auc", "auc_lo", "auc_hi"]].round(4).to_string())
        diffs = pd.concat([summarize_diffs(point, boot_p, "person (refit)"),
                           summarize_diffs(point, boot_t, "town (refit)"),
                           summarize_diffs(point, boot_o, "old: test only, fit fixed")])
        print("\n--- paired differences in 2026 Brier (positive = the second model is better) ---")
        show = diffs.pivot_table(index=["family", "comparison"], columns="bootstrap",
                                 values=["lo", "hi"], aggfunc="first")
        print(diffs[diffs.bootstrap == "person (refit)"].drop(columns="bootstrap").round(5).to_string(index=False))
        width = diffs.assign(width=diffs.hi - diffs.lo).pivot_table(index="comparison", columns="bootstrap", values="width")
        width["person ÷ old"] = width["person (refit)"] / width["old: test only, fit fixed"]
        width["town ÷ person"] = width["town (refit)"] / width["person (refit)"]
        print("\n--- interval widths: how much the old bootstrap understated ---")
        print(width.round(5).to_string())

        tag = "all" if sample_name == "all students" else "1plus"
        T(f"models_{tag}", ms); T(f"diffs_{tag}", diffs); T(f"widths_{tag}", width)
        boot_p.to_csv(TABLE_DIR / f"m02_replicates_person_{tag}.csv.gz", index=False, compression="gzip", float_format="%.5f")
        results[sample_name] = dict(point=point, boot_p=boot_p, boot_t=boot_t, boot_o=boot_o, ms=ms, diffs=diffs)

    # coefficient check: bootstrap the 2025 fit alone, compare with the model's Wald intervals
    tr = a[a.year == 2025]
    X = sm.add_constant(tr[ALL4].to_numpy(float)); res = sm.Logit(tr.y.to_numpy(float), X).fit(disp=0)
    rng = np.random.default_rng(SEED + 3); grp = tr.reset_index(drop=True).groupby("person").indices
    arrs = list(grp.values()); co = []
    for _ in range(B):
        idx = np.concatenate([arrs[i] for i in rng.integers(0, len(arrs), len(arrs))])
        d = tr.iloc[idx]
        co.append(sm.Logit(d.y.to_numpy(float), sm.add_constant(d[ALL4].to_numpy(float))).fit(disp=0).params)
    co = np.exp(np.array(co)[:, 1:])
    wald = np.exp(res.conf_int()[1:])
    cc = pd.DataFrame({"odds_ratio": np.exp(res.params[1:]), "wald_lo": wald[:, 0], "wald_hi": wald[:, 1],
                       "boot_lo": np.percentile(co, 2.5, axis=0), "boot_hi": np.percentile(co, 97.5, axis=0)},
                      index=list(FEATS))
    print("\n--- 2025 fit: odds ratios, Wald vs person-bootstrap 95% intervals ---\n" + cc.round(3).to_string())
    T("coef_2025", cc)

    _figure(results)


def _figure(results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    BLUE, ORANGE, GREY = "#1f77b4", "#ff7f0e", "0.5"
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.6), gridspec_kw={"width_ratios": [1.1, 1.3, 1]})
    r = results["all students"]

    # (a) Brier skill score distributions
    names = ["only AGI", "only Worcester", "only matches", "all four"]
    data = [r["boot_p"][f"bss|{n}"] for n in names]
    parts = ax[0].violinplot(data, vert=False, showextrema=False)
    for b in parts["bodies"]: b.set_facecolor(BLUE); b.set_alpha(0.35)
    for i, n in enumerate(names, 1):
        lo, hi = np.percentile(r["boot_p"][f"bss|{n}"], [2.5, 97.5])
        ax[0].plot([lo, hi], [i, i], color=BLUE, lw=2); ax[0].plot(r["point"][f"bss|{n}"], i, "o", color="0.1", ms=4)
    ax[0].axvline(0, color=GREY, lw=0.8, ls="--")
    ax[0].set_yticks(range(1, len(names) + 1)); ax[0].set_yticklabels(names)
    ax[0].set_xlabel("Brier skill score on 2026 (0 = base rate)")
    ax[0].set_title("(a) skill of each model, person bootstrap", fontsize=9)

    # (b) drop-one deltas: three bootstraps
    d = r["diffs"]; d = d[d.family == "drop one"].copy()
    d["lab"] = d.comparison.str.extract(r"minus (\w+)")[0]
    styles = [("old: test only, fit fixed", GREY, -0.22), ("person (refit)", BLUE, 0), ("town (refit)", ORANGE, 0.22)]
    labs = list(FEATS)
    for b, c, off in styles:
        s = d[d.bootstrap == b].set_index("lab").loc[labs]
        y = np.arange(len(labs)) + off
        ax[1].errorbar(s.delta, y, xerr=[s.delta - s.lo, s.hi - s.delta], fmt="o", color=c, ms=4, capsize=2, label=b)
    ax[1].axvline(0, color="0.2", lw=0.8)
    ax[1].set_yticks(range(len(labs))); ax[1].set_yticklabels([f"drop {l}" for l in labs])
    ax[1].set_xlabel("increase in 2026 Brier when dropped (right of 0 = it helps)")
    ax[1].legend(fontsize=7, frameon=False, loc="lower right")
    ax[1].set_title("(b) does each predictor help out of sample? three bootstraps", fontsize=9)

    # (c) all students vs 1+ match: skill of all four and only matches
    for k, (sample, c) in enumerate([("all students", BLUE), ("1+ match", ORANGE)]):
        rr = results[sample]
        for j, n in enumerate(["only matches", "all four"]):
            v = rr["boot_p"][f"bss|{n}"]; lo, hi = np.percentile(v, [2.5, 97.5])
            y = j + (k - 0.5) * 0.3
            ax[2].errorbar(rr["point"][f"bss|{n}"], y, xerr=[[rr["point"][f"bss|{n}"] - lo], [hi - rr["point"][f"bss|{n}"]]],
                           fmt="o", color=c, capsize=3, label=sample if j == 0 else None)
    ax[2].set_yticks([0, 1]); ax[2].set_yticklabels(["only matches", "all four"])
    ax[2].set_ylim(-0.7, 1.7)
    ax[2].axvline(0, color=GREY, lw=0.8, ls="--"); ax[2].legend(fontsize=7, frameon=False)
    ax[2].set_xlabel("Brier skill score on 2026"); ax[2].set_title("(c) all students vs 1+ match", fontsize=9)
    fig.suptitle(f"Out-of-sample uncertainty, refit in every replicate (B = {B}; town bootstrap B = {B_TOWN})", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "m02_bootstrap.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()

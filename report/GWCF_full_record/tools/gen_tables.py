"""Render every result CSV as a LaTeX longtable, one file per appendix.

usage: python gen_tables.py <csv_dir> <out.tex> <title-prefix>
Numbers are rounded for display only: 4 significant figures, scientific notation below 1e-4.
"""
import glob
import math
import os
import re
import sys

import pandas as pd

ESC = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
       "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
       "<": r"\textless{}", ">": r"\textgreater{}"}


def esc(s):
    s = str(s)
    if s.startswith("["):
        s = "\x00" + s
    out = "".join(ESC.get(ch, ch) for ch in s).replace("\x00", "{}")
    # allow line breaks after | ; , / in long tokens
    out = re.sub(r"([|;/])", r"\1\\allowbreak{}", out)
    out = re.sub(r",(?!\d)", r",\\allowbreak{}", out)
    out = out.replace(r"\_", r"\_\allowbreak{}")
    return out


def fmt(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int,)) or (isinstance(v, float) and v.is_integer() and abs(v) < 1e7):
        return f"{int(v):,}" if abs(v) >= 10000 else str(int(v))
    if isinstance(v, float):
        a = abs(v)
        if a != 0 and a < 1e-4:
            return f"{v:.2e}"
        if a >= 1000:
            return f"{v:,.0f}"
        return f"{v:.4g}"
    s = str(v)
    # numeric strings
    try:
        return fmt(float(s)) if re.fullmatch(r"-?\d*\.\d+([eE][-+]?\d+)?|-?\d+[eE][-+]?\d+", s) else s
    except ValueError:
        return s


def table_tex(path):
    name = os.path.basename(path)
    df = pd.read_csv(path, dtype=object, keep_default_na=False)
    cols = [str(c) if not str(c).startswith("Unnamed") else "" for c in df.columns]
    body = [[fmt(v) for v in row] for row in df.itertuples(index=False)]
    ncol = len(cols)
    lens = []
    for j in range(ncol):
        L = max([len(cols[j])] + [len(r[j]) for r in body]) if body else len(cols[j])
        lens.append(min(max(L, 3), 38))
    tot = sum(lens)
    usable = 0.98 - 0.012 * ncol
    widths = [usable * l / tot for l in lens]
    numeric = []
    for j in range(ncol):
        vals = [r[j] for r in body if r[j] != ""]
        numeric.append(bool(vals) and all(re.fullmatch(r"[-+]?[\d,]*\.?\d+(e[-+]?\d+)?%?", v) for v in vals))
    spec = "".join(
        (r">{\raggedleft\arraybackslash}" if numeric[j] else r">{\raggedright\arraybackslash}") + f"p{{{w:.3f}\\linewidth}}"
        for j, w in enumerate(widths))
    size = r"\scriptsize" if ncol <= 7 else (r"\tiny" if ncol > 10 else r"\scriptsize")
    head = " & ".join(r"\textbf{" + esc(c) + "}" for c in cols) + r" \\"
    lines = [rf"\subsection*{{\texttt{{{esc(name)}}}}}", r"\addcontentsline{toc}{subsection}{\texttt{" + esc(name) + "}}",
             rf"{{{size}\setlength{{\tabcolsep}}{{3pt}}", rf"\begin{{longtable}}{{{spec}}}", r"\toprule", head, r"\midrule",
             r"\endfirsthead", r"\toprule", head, r"\midrule", r"\endhead", r"\bottomrule", r"\endlastfoot"]
    for r in body:
        lines.append(" & ".join(esc(v) for v in r) + r" \\")
    lines += [r"\end{longtable}}", f"{{\\footnotesize\\color{{gray}}{len(body)} rows $\\times$ {ncol} columns.}}", ""]
    return "\n".join(lines)


def main():
    src, out, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    files = sorted(glob.glob(os.path.join(src, "*.csv")))
    groups = {}
    for f in files:
        groups.setdefault(os.path.basename(f).split("_")[0], []).append(f)
    parts = []
    e01 = ("eda_01: EDA around the award model" if "Random" in src else "explore_01: income, non-recipients, funds")
    labels = {"e01": e01, "m01": "model 01: four-predictor logistic model",
              "m02": "model 02: person bootstrap", "m03": "model 03: improved logistic model",
              "m04": "model 04: random forest", "checks": "pipeline checks", "e02": "explore 02: geography",
              "e03": "explore 03: income channel", "e04": "explore 04: cleaning sensitivity",
              "e05": "explore 05: income correlates"}
    for g, fs in groups.items():
        parts.append(rf"\section{{{prefix}: {esc(labels.get(g, g))} ({len(fs)} tables)}}")
        for f in fs:
            parts.append(table_tex(f))
    open(out, "w", encoding="utf8").write("\n".join(parts))
    print(out, len(files), "tables")


if __name__ == "__main__":
    main()

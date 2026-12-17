"""Draw grouped examples from public CSVs. Full-score manuscript plots are in paper_plots/."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
PLOTS = ROOT / "paper_plots"
COHORTS = ("internal", "external_combined", "prospective", "real_world")
NAMES = {
    "internal": "Internal validation", "external_combined": "Pooled external",
    "prospective": "Prospective", "real_world": "Real-world",
    "external1": "External center 1", "external2": "External center 2",
}
TEAL, ORANGE, PURPLE = "#268c80", "#c86f27", "#776b9b"
CAC = [("non_gated", "Non-gated CAC", "#9aaeb6"), ("gated", "Gated CAC", "#536b80"),
       ("ai", "AI model", TEAL)]
PANELS = [(f"Figure2_{letter}", cohort, kind) for letter, cohort, kind in [
    ("A", "internal", "single_roc"), ("B", "external_combined", "single_roc"),
    ("C", None, "centers"), ("D", "prospective", "single_roc"),
    ("E", "real_world", "single_roc"), ("F", None, "cohorts")]]
for cohort, pair in zip(COHORTS[1:], ("AB", "CD", "EF")):
    PANELS.extend([(f"Figure3_{pair[0]}", cohort, "multiple_roc"),
                   (f"Figure3_{pair[1]}", cohort, "cac_bars")])
PANELS.extend((f"ExtendedDataFigure2_{letter}", cohort, "distribution")
              for letter, cohort in zip("ABCD", COHORTS))


def read(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def keyed(table, keys):
    return {tuple(row[k] for k in keys): row for row in read(PLOTS / "tables" / table)}


def interval(row):
    return [float(row[k]) * 100 for k in ("value", "lower_95", "upper_95")]


def label_interval(row):
    point, low, high = interval(row)
    return f"{point:.1f} ({low:.1f}–{high:.1f})"


def coarse_roc(rows):
    # No sample-level thresholds or coordinates are needed for this display.
    counts = np.array([[int(r["negative"]), int(r["positive"])] for r in rows[::-1]])
    return np.vstack(([0, 0], counts.cumsum(axis=0))) / counts.sum(axis=0)


def bars(ax, x, records, width, color, name):
    values, lo, hi = np.transpose([interval(r) for r in records])
    ax.bar(x, values, width * 0.91, color=color, alpha=.8, label=name)
    ax.errorbar(x, values, yerr=(values - lo, hi - values), fmt="none",
                ecolor=color, capsize=2, linewidth=.8)
    for pos, value, upper in zip(x, values, hi):
        ax.text(pos, upper + 1.5, f"{value:.1f}", ha="center", va="bottom", fontsize=7)


def draw_panel(kind, cohort, data):
    pri, auc, fixed, paired, bins = data
    figure, ax = plt.subplots(figsize=(5.0, 3.85))
    if cohort:
        n = int(pri[cohort, "auc"]["n"])
        title = f"{NAMES[cohort]} (n = {n:,})"
    else:
        title = "Performance across external centers" if kind == "centers" else "Performance across cohorts"
    ax.set_title(title, pad=10, fontsize=11)
    ax.spines[["right", "top"]].set_visible(False)
    if kind.endswith("_roc"):
        ax.plot([0, 1], [0, 1], color="#aeb5b8", linewidth=.8, linestyle="--")
        methods = CAC if kind == "multiple_roc" else [CAC[-1]]
        for method, name, color in methods:
            points = coarse_roc(bins[cohort, method])
            summary = auc[cohort, method, "auc"] if kind == "multiple_roc" else pri[cohort, "auc"]
            ax.plot(*points.T, color=color, linewidth=1.7, marker=".", markersize=3.4,
                    label=f"{name}   {label_interval(summary)}")
        if kind == "single_roc":
            ax.plot(1 - float(pri[cohort, "specificity"]["value"]), float(pri[cohort, "sensitivity"]["value"]),
                    "o", color=ORANGE, markersize=5, label="Threshold 0.5")
        ax.set(xlabel="1 − specificity", ylabel="Sensitivity", xlim=(0, 1), ylim=(0, 1.02))
        ax.legend(loc="lower right", fontsize=8, title="Full-score AUC (%), 95% CI", title_fontsize=8)
    elif kind in ("centers", "cohorts"):
        groups = ["external1", "external2"] if kind == "centers" else COHORTS
        x = np.arange(len(groups))
        for i, (key, col) in enumerate([("sensitivity", TEAL), ("specificity", ORANGE), ("auc", PURPLE)]):
            name = "AUC" if key == "auc" else key.title()
            bars(ax, x + (i - 1) * .26, [pri[c, key] for c in groups], .26, col, name)
        labels = [NAMES[c].replace(" validation", "").replace("Pooled external", "External") for c in groups]
        ax.set_xticks(x, labels)
        ax.set(ylabel="Performance (%)", ylim=(0, 115))
        ax.legend(fontsize=8, ncols=3, loc="lower center", bbox_to_anchor=(.5, -.31))
    elif kind == "cac_bars":
        x = np.array([0, 1.18])
        width = .29
        metrics = ["sensitivity", "npv"]
        for i, (method, label, color) in enumerate(CAC):
            key = method if method == "ai" else method + "_100"
            bars(ax, x + (i - 1) * width, [fixed[cohort, key, metric] for metric in metrics],
                 width, color, label)
        for j, metric in enumerate(metrics):
            upper = max(interval(fixed[cohort, k, metric])[2] for k in ("ai", "non_gated_100", "gated_100"))
            for pos, key in enumerate(("gated_100", "non_gated_100")):
                p = float(paired[cohort, key, metric + "_p"]["value"])
                y = upper + 9 + 7.8 * pos
                left, right = x[j] - pos * width, x[j] + width
                ax.plot([left, left, right, right], [y - 1, y, y, y - 1], color="#555555", linewidth=.7)
                ax.text((left + right) / 2, y + .5, "P < 0.001" if p < .001 else f"P = {p:.3f}",
                        fontsize=7, ha="center")
        ax.set_xticks(x, ["Sensitivity", "NPV"])
        ax.set(ylabel="Performance (%)", ylim=(0, 120))
        ax.set_yticks([0, 20, 40, 60, 80, 100])
        ax.legend(fontsize=8, ncols=3, loc="lower center", bbox_to_anchor=(.5, -.31))
    else:
        rows = bins[cohort, "ai"]
        x = np.arange(len(rows))
        for i, (key, label, color) in enumerate([("negative", "Disease absent", TEAL),
                                                 ("positive", "Disease present", ORANGE)]):
            counts = np.array([int(r[key]) for r in rows])
            ax.bar(x + (i - .5) * .4, 100 * counts / counts.sum(), width=.38, label=label, color=color)
        threshold = next(i for i, r in enumerate(rows) if float(r["lower"]) == .5)
        ax.axvline(threshold - .5, linewidth=.8, linestyle="--", color="#666666")
        ax.set_xticks(x, [f'{float(r["lower"]):.1f}–{float(r["upper"]):.1f}' for r in rows],
                      fontsize=7, rotation=30, ha="right")
        ax.set(xlabel="Predicted probability interval", ylabel="Fraction of outcome group (%)")
        ax.legend(fontsize=8)
    figure.tight_layout()
    return figure


def render(output):
    if output.resolve().is_relative_to(PLOTS.resolve()):
        raise ValueError("Choose an output directory outside paper_plots to protect the manuscript panels.")
    output.mkdir(parents=True, exist_ok=True)
    bins = {}
    for r in read(PLOTS / "source_data" / "score_bins.csv"):
        bins.setdefault((r["cohort"], r["method"]), []).append(r)
    data = (keyed("primary.csv", ["cohort", "metric"]), keyed("cac_auc.csv", ["cohort", "method", "metric"]),
            keyed("cac_fixed.csv", ["cohort", "method", "metric"]),
            keyed("cac_paired.csv", ["cohort", "method", "metric"]), bins)
    plt.rcParams.update({"svg.hashsalt": "osocad-v2", "svg.fonttype": "none", "pdf.fonttype": 42,
                         "font.family": "DejaVu Sans", "font.size": 9, "axes.linewidth": .8})
    for name, cohort, kind in PANELS:
        fig = draw_panel(kind, cohort, data)
        for extension, metadata in [("png", {"Software": "OSOCAD public aggregate figures"}),
                                    ("svg", {"Date": None, "Creator": "OSOCAD public aggregate figures"}),
                                    ("pdf", {"CreationDate": None, "ModDate": None,
                                             "Creator": "OSOCAD public aggregate figures"})]:
            fig.savefig(output / f"{name}.{extension}", dpi=220, metadata=metadata)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Directory for grouped examples")
    render(parser.parse_args().output)

"""Check the v2 aggregate release without access to clinical records or third-party libraries."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
COHORT_N = dict(train=2056, internal=513, external1=470, external2=277,
                external_combined=747, prospective=410, real_world=2388)
DISPLAY_GROUPS = ("internal", "external_combined", "prospective", "real_world")
FIXED = ("sensitivity", "specificity", "accuracy", "balanced_accuracy", "ppv", "npv",
         "positive_fraction", "fp_per_1000_evaluated", "fp_per_1000_disease_free")
CAC_COHORTS = {"external1", "external2", "external_combined", "prospective", "real_world"}
THRESHOLDS = ("non_gated_100", "non_gated_300", "gated_100", "gated_300")
MAIN_PANELS = [f"Figure{number}_{letter}" for number in (2, 3) for letter in "ABCDEF"]
STATIC_PANELS = [f"ExtendedDataFigure2_{letter}" for letter in "ABCD"]
TABLES = ["primary", "counts", "cac_auc", "cac_fixed", "cac_paired", "cac_matched", "table3",
          "s1", "s1_paired_auc", "s2", "s3", "s4"]
EXPECTED = {"README.md", "source_data/score_bins.csv"} | {f"tables/{name}.csv" for name in TABLES} | {
    f"{panel}.{ext}" for panel in MAIN_PANELS for ext in ["png", "svg", "pdf"]}
EXPECTED.update(f"{panel}.png" for panel in STATIC_PANELS)
MANIFEST = "submission_manifest.json"


def require(value, message):
    if not value:
        raise ValueError(message)


def near(a, b, label):
    require(math.isclose(float(a), float(b), rel_tol=1e-11, abs_tol=1e-11), label)


def csv_rows(path, fields):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == fields, f"Unexpected fields in {path.name}")
        rows = list(reader)
        require(all(None not in r and None not in r.values() for r in rows),
                f"Wrong number of fields in {path.name}")
        return rows


def unique(rows, keys):
    lookup = {tuple(row[k] for k in keys): row for row in rows}
    require(len(lookup) == len(rows), "Non-unique aggregate keys")
    return lookup


def count_metrics(tn, fp, fn, tp):
    n = tn + fp + fn + tp
    sens, spec = tp / (tp + fn), tn / (tn + fp)
    return dict(sensitivity=sens, specificity=spec, accuracy=(tp + tn) / n,
                balanced_accuracy=(sens + spec) / 2, ppv=tp / (tp + fp), npv=tn / (tn + fn),
                positive_fraction=(fp + tp) / n, fp_per_1000_evaluated=1000 * fp / n,
                fp_per_1000_disease_free=1000 * fp / (tn + fp))


def check_clinical(tables):
    interval = ["value", "lower_95", "upper_95"]
    primary_rows = csv_rows(tables / "primary.csv", ["cohort", "n", "positive", "metric", *interval])
    primary = unique(primary_rows, ["cohort", "metric"])
    require(set(primary) == {(c, m) for c in COHORT_N for m in (*FIXED, "auc")}, "Incomplete primary grid")
    for row in primary_rows:
        c = row["cohort"]
        require(int(row["n"]) == COHORT_N[c], f"Unexpected N in {c}")
    auc = {}
    for key, methods, metrics in (
            ("auc", ("ai", "gated", "non_gated"), ("auc",)),
            ("fixed", ("ai", *THRESHOLDS), FIXED),
            ("paired", THRESHOLDS, ("auc_p", "sensitivity_p", "specificity_p", "accuracy_p", "npv_diff",
                                    "npv_p", "additional_fp_per_1000")),
            ("matched", THRESHOLDS, ("target_specificity", "ai_sensitivity", "cac_sensitivity", "sensitivity_difference"))):
        rows = csv_rows(tables / f"cac_{key}.csv", ["cohort", "method", "metric", *interval])
        lookup = unique(rows, ["cohort", "method", "metric"])
        require(set(lookup) == {(c, a, m) for c in CAC_COHORTS for a in methods for m in metrics},
                f"Incomplete CAC {key} grid")
        for r in rows:
            m, v = r["metric"], float(r["value"])
            if m.endswith("_p"):
                require(0 <= v <= 1 and r["lower_95"] == r["upper_95"] == "", "Invalid p-value")
            else:
                # Percentile intervals need not contain the unresampled estimate.
                lo, hi = float(r["lower_95"]), float(r["upper_95"])
                low = -1000 if m == "additional_fp_per_1000" else -1 if "diff" in m else 0
                high = 1000 if "per_1000" in m else 1
                require(low <= lo <= hi <= high and low <= v <= high, "Invalid clinical interval")
        auc[key] = lookup
    count_fields = ["tn", "fp", "fn", "tp"]
    counts = unique(csv_rows(tables / "counts.csv", ["cohort", "method", *count_fields]), ["cohort", "method"])
    require(set(counts) == ({(c, "ai") for c in COHORT_N} |
                            {(c, a) for c in CAC_COHORTS for a in THRESHOLDS}), "Incomplete count grid")
    for (c, a), r in counts.items():
        ns = [int(r[k]) for k in count_fields]
        require(min(ns) >= 0 and sum(ns) == COHORT_N[c], f"Invalid confusion counts for {c} {a}")
        expected = count_metrics(*ns)
        for m, v in expected.items():
            if a == "ai":
                near(primary[c, m]["value"], v, f"Count mismatch in {c} {m}")
            if c in CAC_COHORTS:
                near(auc["fixed"][c, a, m]["value"], v, f"Count mismatch in {c} {a} {m}")
        if a == "ai":
            for m in (*FIXED, "auc"):
                p = primary[c, m]
                require(int(p["positive"]) == ns[2] + ns[3], "Positive denominator differs")
                require(float(p["lower_95"]) <= float(p["upper_95"]), "Reversed primary CI")
                if c in CAC_COHORTS:
                    for k in interval:
                        near(p[k], auc["auc" if m == "auc" else "fixed"][c, a, m][k], "Primary / CAC mismatch")
        else:
            matched = auc["matched"]
            paired = auc["paired"]
            near(matched[c, a, "target_specificity"]["value"], expected["specificity"], "Matched specificity")
            near(matched[c, a, "cac_sensitivity"]["value"], expected["sensitivity"], "Matched CAC sensitivity")
            near(matched[c, a, "sensitivity_difference"]["value"],
                 float(matched[c, a, "ai_sensitivity"]["value"]) - expected["sensitivity"], "Matched delta")
            near(paired[c, a, "npv_diff"]["value"], float(primary[c, "npv"]["value"]) - expected["npv"], "NPV delta")
            near(paired[c, a, "additional_fp_per_1000"]["value"],
                 float(primary[c, "fp_per_1000_evaluated"]["value"]) - expected["fp_per_1000_evaluated"], "FP excess")
    for c, point in zip(DISPLAY_GROUPS, (.8827812284334022, .8371993314439358, .8911270542065245, .856881631282696)):
        near(primary[c, "auc"]["value"], point, f"Release AUC mismatch in {c}")
    for method in ("ai", *THRESHOLDS):
        for k in count_fields:
            require(int(counts["external_combined", method][k]) == sum(int(counts[c, method][k])
                    for c in ("external1", "external2")), "Pooled external confusion counts")
    return counts, primary


def check_bins(root, counts):
    bins = csv_rows(root / "source_data" / "score_bins.csv", ["cohort", "method", "lower", "upper", "negative", "positive"])
    groups = defaultdict(list)
    for r in bins:
        groups[r["cohort"], r["method"]].append(r)
    expected = {(c, "ai") for c in DISPLAY_GROUPS} | {(c, a) for c in DISPLAY_GROUPS[1:] for a in ("gated", "non_gated")}
    require(set(groups) == expected, "Unexpected histogram groups")
    for (cohort, method), rows in groups.items():
        lo, pos, neg = 0., 0, 0
        edges = ({i / 10 for i in range(11)} if method == "ai" else
                 {0, 1, 10, 25, 50, 100, 200, 300, 500, 1000, 2000, math.inf})
        require(1 < len(rows) < len(edges), "Excess histogram resolution")
        for r in rows:
            start, stop = float(r["lower"]), float(r["upper"])
            require(start == lo and stop in edges and start < stop, "Invalid histogram bin")
            lo = stop
            p, n = int(r["positive"]), int(r["negative"])
            require(min(p, n) >= 5, "Public histogram cells must each contain at least five examinations")
            pos += p
            neg += n
        require(lo == (1 if method == "ai" else math.inf), "Missing terminal bin")
        truth = counts[cohort, "ai"]
        require(pos == int(truth["tp"]) + int(truth["fn"]) and neg == int(truth["tn"]) + int(truth["fp"]),
                "Histogram counts differ from the outcome totals")
        if method == "ai":
            require(any(float(r["lower"]) == .5 for r in rows), "AI threshold missing")
        thresholds = [.5] if method == "ai" else [100, 300]
        for value in thresholds:
            if any(float(r["lower"]) == value for r in rows):
                positive_bins = [r for r in rows if float(r["lower"]) >= value]
                condition = counts[cohort, "ai" if method == "ai" else f"{method}_{value}"]
                require(sum(int(r["positive"]) for r in positive_bins) == int(condition["tp"]) and
                        sum(int(r["negative"]) for r in positive_bins) == int(condition["fp"]), "Threshold bin totals")


def check_benchmarks(tables, primary):
    shared = ["external_combined_auc_pct", "prospective_auc_pct", "real_world_auc_pct"]
    all_shared = ["external1_auc_pct", "external2_auc_pct", *shared]
    params = ["parameters_m", "training_hours"]
    formats = {
        "table3": (shared, 6), "s1": (all_shared + params, 6), "s2": (all_shared, 6),
        "s3": (["internal_validation_auc_pct", *all_shared, *params], 11),
        "s4": (["internal_test_auc_pct", *all_shared, *params], 12)}
    data = {}
    for file, (columns, count) in formats.items():
        rows = csv_rows(tables / f"{file}.csv", ["model", *columns])
        require(len(rows) == count, f"Unexpected {file} row count")
        for row in rows:
            for k in columns:
                v = float(row[k])
                require(0 < v <= 100 if k.endswith("_pct") else 0 < v < math.inf, "Invalid benchmark value")
        data[file] = unique(rows, ["model"])
    for key, r in data["table3"].items():
        require(all(data["s3"][key][k] == r[k] for k in shared), "Table 3 and S3 differ")
    proposed = data["s3"]["Proposed method",]
    for c in ("external1", "external2", "external_combined", "prospective", "real_world"):
        require(proposed[f"{c}_auc_pct"] == f'{float(primary[c, "auc"]["value"]) * 100:.1f}',
                f"Proposed benchmark score differs for {c}")
    require((proposed["parameters_m"], proposed["training_hours"]) == ("88.8", "0.84"), "Proposed cost")
    delta = csv_rows(tables / "s1_paired_auc.csv",
                     ["cohort", "n", "seeds", "bootstrap_replicates", "value", "lower_95", "upper_95"])
    require({r["cohort"] for r in delta} == set(COHORT_N) - {"internal", "train"} and len(delta) == 5, "S1 cohorts")
    for r in delta:
        c = r["cohort"]
        m = f"{c}_auc_pct"
        require((int(r["n"]), int(r["seeds"]), int(r["bootstrap_replicates"])) == (COHORT_N[c], 3, 1000), "S1 design")
        rounded_gain = (float(data["s1"]["Extended training, medical",][m]) -
                        float(data["s1"]["Extended training, random",][m]))
        require(abs(100 * float(r["value"]) - rounded_gain) <= .101, "S1 delta differs from rounded AUCs")
        require(-1 <= float(r["lower_95"]) <= float(r["value"]) <= float(r["upper_95"]) <= 1, "S1 interval")


def check_files(root):
    paths = sorted(p for p in root.rglob("*") if p.is_file() and p != root / MANIFEST)
    require(not any(p.is_symlink() for p in root.rglob("*")), "Aggregate package contains symlink")
    require({p.relative_to(root).as_posix() for p in paths} == EXPECTED, "Aggregate file inventory differs from allowlist")
    for panel in MAIN_PANELS + STATIC_PANELS:
        require((root / (panel + ".png")).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Invalid PNG")
    for panel in MAIN_PANELS:
        pdf = (root / (panel + ".pdf")).read_bytes()
        require(pdf.startswith(b"%PDF-") and b"/EmbeddedFile" not in pdf and b"/Subtype /Image" not in pdf, "Unexpected PDF image or attachment")
        svg = ElementTree.parse(root / (panel + ".svg")).getroot()
        require(not any(n.tag.rsplit("}", 1)[-1] in ("image", "script", "foreignObject") for n in svg.iter()),
                "Unexpected embedded content in SVG")
    return {"version": "v2.0.0", "assets": [
        {"path": "paper_plots/" + p.relative_to(root).as_posix(), "sha256": sha256(p.read_bytes()).hexdigest(),
         "bytes": p.stat().st_size} for p in paths]}


def verify(root, write_manifest=False):
    counts, primary = check_clinical(root / "tables")
    check_bins(root, counts)
    check_benchmarks(root / "tables", primary)
    manifest = check_files(root)
    path = root / MANIFEST
    if write_manifest:
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    else:
        require(json.loads(path.read_text(encoding="utf-8")) == manifest, "Aggregate manifest content or hashes differ")
    return len(manifest["assets"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plots", type=Path, default=ROOT / "paper_plots")
    parser.add_argument("--write-manifest", action="store_true", help="Refresh after independently reviewing newly generated files")
    args = parser.parse_args()
    print(f"Verified {verify(args.plots, args.write_manifest)} assets, 16 panels, 12 clinical/comparison tables.")

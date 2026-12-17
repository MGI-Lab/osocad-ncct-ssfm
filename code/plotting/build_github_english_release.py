#!/usr/bin/env python3
"""Build the public results from the manuscript's aggregate CSVs. Check by default."""

from __future__ import annotations

import argparse
import csv
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
START = "<!-- BEGIN APPROVED RESULTS -->"
END = "<!-- END APPROVED RESULTS -->"
COHORTS = {
    "train": "Training cohort",
    "internal": "Internal validation",
    "external1": "External center 1",
    "external2": "External center 2",
    "external_combined": "Combined external validation",
    "prospective": "Prospective validation",
    "real_world": "Real-world validation",
}
TABLES = {
    "primary.csv": "Diagnostic performance",
    "cac_auc.csv": "Comparison with coronary artery calcium scoring",
    "table3.csv": "Comparison with existing pretrained models",
}
NOTES = {
    "primary.csv": "AUC is shown with its 95% confidence interval. Binary metrics use a fixed probability threshold of 0.5. The combined external cohort pools the two centers listed above it.",
    "cac_auc.csv": "AUCs use continuous scores. ECG-gated scoring used a dedicated calcium-scoring acquisition. Non-gated scoring and the proposed model used routine chest NCCT.",
    "table3.csv": "AUCs are percentages. The proposed method is the reported single checkpoint. Each comparator is the mean of three training seeds. The external cohort informed earlier model development and selection of the reported model, so external comparisons are exploratory.",
}
FIGURE_NOTE = (
    "All 16 PNGs are the original manuscript panels. Figures 2 and 3 use full scores "
    "for the ROC curves, AUCs and 95% confidence intervals. Extended Data Figure 2 "
    "shows predicted probabilities by patient index, colored by CCTA status."
)
PANEL_TITLES = {
    "Figure2": (
        "Internal validation ROC",
        "Pooled external ROC",
        "External validation by center",
        "Prospective ROC",
        "Real-world ROC",
        "Performance across cohorts",
    ),
    "Figure3": (
        "Pooled external ROC and calcium scores",
        "Pooled external sensitivity and NPV",
        "Prospective ROC and calcium scores",
        "Prospective sensitivity and NPV",
        "Real-world ROC and calcium scores",
        "Real-world sensitivity and NPV",
    ),
    "ExtendedDataFigure2": (
        "Internal validation probabilities by patient index",
        "Pooled external probabilities by patient index",
        "Prospective probabilities by patient index",
        "Real-world probabilities by patient index",
    ),
}
PANEL_NAMES = {
    "Figure2": "Figure 2",
    "Figure3": "Figure 3",
    "ExtendedDataFigure2": "Extended Data Figure 2",
}
MANUSCRIPT_PANEL_GROUPS = tuple(
    (
        PANEL_NAMES[key],
        tuple(
            (letter.lower(), f"{key}_{letter}") for letter, _ in zip("ABCDEF", titles)
        ),
    )
    for key, titles in PANEL_TITLES.items()
)
REPO = "https://github.com/MGI-Lab/osocad-ncct-ssfm"
PRIMARY = [
    "Cohort",
    "Participants",
    "Obstructive CAD",
    "AUC (95% CI)",
    "Sensitivity (%)",
    "Specificity (%)",
    "NPV (%)",
]
CAC = ["Cohort", "Proposed method", "Non-gated Agatston", "ECG-gated Agatston"]
COMPARE = ["Model", "Combined external (%)", "Prospective (%)", "Real-world (%)"]


def read_rows(folder: Path, name: str, fields: tuple[str, ...]) -> list[dict[str, str]]:
    with (folder / name).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not set(fields).issubset(reader.fieldnames):
            raise ValueError(f"Missing aggregate columns in {name}")
        rows = list(reader)
    if not rows or any(
        None in row or any(row[k] is None for k in fields) for row in rows
    ):
        raise ValueError(f"Empty or nonrectangular aggregate table: {name}")
    return rows


def read_tables(root: Path) -> dict[str, list[list[str]]]:
    folder = root / "paper_plots" / "tables"
    clinical = read_rows(
        folder,
        "primary.csv",
        ("cohort", "metric", "n", "positive", "value", "lower_95", "upper_95"),
    )
    by_metric = {(r["cohort"], r["metric"]): r for r in clinical}
    if len(by_metric) != len(clinical):
        raise ValueError("Duplicate cohort/metric in primary.csv")
    primary = [PRIMARY]
    for cohort, label in COHORTS.items():
        auc = by_metric[cohort, "auc"]
        interval = f"{float(auc['value']):.4f} ({float(auc['lower_95']):.3f}–{float(auc['upper_95']):.3f})"
        row = [label, f"{int(auc['n']):,}", f"{int(auc['positive']):,}", interval]
        row.extend(
            f"{100 * float(by_metric[cohort, metric]['value']):.1f}"
            for metric in ("sensitivity", "specificity", "npv")
        )
        primary.append(row)
    cac_rows = read_rows(folder, "cac_auc.csv", ("cohort", "method", "metric", "value"))
    by_method = {
        (r["cohort"], r["method"]): r for r in cac_rows if r["metric"] == "auc"
    }
    cac = [CAC]
    for cohort in ("external_combined", "prospective", "real_world"):
        cac.append(
            [COHORTS[cohort]]
            + [
                f"{float(by_method[cohort, method]['value']):.3f}"
                for method in ("ai", "non_gated", "gated")
            ]
        )
    keys = (
        "model",
        "external_combined_auc_pct",
        "prospective_auc_pct",
        "real_world_auc_pct",
    )
    comparison = [COMPARE]
    for row in read_rows(folder, "table3.csv", keys):
        comparison.append([row["model"]] + [f"{float(row[k]):.1f}" for k in keys[1:]])
    return {"primary.csv": primary, "cac_auc.csv": cac, "table3.csv": comparison}


def markdown_table(rows: list[list[str]]) -> str:
    def row(values):
        return (
            "| "
            + " | ".join(v.replace("|", r"\|").replace("\n", " ") for v in values)
            + " |"
        )

    return "\n".join(
        [row(rows[0]), row(["---"] * len(rows[0]))] + [row(r) for r in rows[1:]]
    )


def generated_section(tables: dict[str, list[list[str]]]) -> str:
    content = [START, "## Manuscript results"]
    for name, title in TABLES.items():
        content.extend(
            [
                f"### {title}",
                markdown_table(tables[name]),
                NOTES[name] + f" [Source CSV](paper_plots/tables/{name})",
            ]
        )
    content += [
        "Supplementary comparisons cover [matched medical and random initialization](paper_plots/tables/s1.csv), [frozen encoders](paper_plots/tables/s2.csv), [general-purpose encoders](paper_plots/tables/s3.csv) and [CT-specific models on the common training subset](paper_plots/tables/s4.csv).",
        "### Figures",
        FIGURE_NOTE + " [Grouped score counts](paper_plots/source_data/score_bins.csv)",
    ]
    for group, panels in MANUSCRIPT_PANEL_GROUPS:
        content.append(f"#### {group}")
        formats = ["PNG"] if group == PANEL_NAMES["ExtendedDataFigure2"] else ["PNG", "PDF", "SVG"]
        rows = [["Panel", *formats]]
        for letter, source in panels:
            stem = f"paper_plots/{source}"
            links = [f"[{fmt}]({stem}.{fmt.lower()})" for fmt in formats]
            rows.append([letter, *links])
        content.append(markdown_table(rows))
    return "\n\n".join([*content, END])


def replace_section(readme: str, section: str) -> str:
    if (
        readme.count(START) != 1
        or readme.count(END) != 1
        or readme.index(END) < readme.index(START)
    ):
        raise ValueError("README must contain exactly one ordered result-marker pair")
    return (
        readme[: readme.index(START)] + section + readme[readme.index(END) + len(END) :]
    )


def table_html(rows: list[list[str]]) -> str:
    header = "".join(f'<th scope="col">{html.escape(v)}</th>' for v in rows[0])
    body = []
    for r in rows[1:]:
        cells = f'<th scope="row">{html.escape(r[0])}</th>' + "".join(
            f"<td>{html.escape(v)}</td>" for v in r[1:]
        )
        body.append("<tr>" + cells + "</tr>")
    return (
        "<table><thead><tr>"
        + header
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table>"
    )


def render_index(tables: dict[str, list[list[str]]]) -> str:
    blocks = []
    for name, title in TABLES.items():
        blocks.append(
            f'<section><h2>{html.escape(title)}</h2><div class="scroll">{table_html(tables[name])}</div>'
            f'<p class="note">{html.escape(NOTES[name])} <a href="paper_plots/tables/{name}">Source CSV</a></p></section>'
        )
    gallery = []
    for key, titles in PANEL_TITLES.items():
        items = []
        for letter, title in zip("ABCDEF", titles):
            name = f"{PANEL_NAMES[key]}{letter.lower()}. {title}"
            stem = f"paper_plots/{key}_{letter}"
            links = f'<a href="{stem}.png">PNG</a>'
            if key != "ExtendedDataFigure2":
                links += f' · <a href="{stem}.pdf">PDF</a> · <a href="{stem}.svg">SVG</a>'
            items.append(
                f'<figure><a href="{stem}.png"><img loading="lazy" src="{stem}.png" alt="{html.escape(name)}"></a>'
                f'<figcaption><strong>{html.escape(name)}</strong> {links}</figcaption></figure>'
            )
        gallery.append(
            f'<section><h2>{PANEL_NAMES[key]}</h2><div class="gallery">'
            + "".join(items)
            + "</div></section>"
        )
    return (
        """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OSOCAD | Medical ViT-Base study results</title>
<style>
:root{color-scheme:light;--ink:#1b3032;--muted:#496368;--teal:#086568;--line:#c9d8d6}
*{box-sizing:border-box}body{margin:0;background:#fafcfb;color:var(--ink);font:16px/1.55 "Source Sans 3",Arial,sans-serif}
main{max-width:1080px;margin:auto;padding:42px clamp(16px,4vw,56px) 64px}header{border-top:4px solid var(--teal);padding-top:24px}
h1,h2,p{margin:0 0 12px}h1{font:normal clamp(32px,5.5vw,60px)/1.08 Georgia,serif;letter-spacing:-.035em;max-width:870px}
h2{font-size:22px;line-height:1.25}header p{max-width:74ch;margin:18px 0}.note{color:var(--muted);font-size:14px;margin-top:10px}
a{color:var(--teal);text-underline-offset:3px}a:focus-visible{outline:2px solid var(--teal);outline-offset:3px}
nav{display:flex;flex-wrap:wrap;gap:8px 20px}section{margin-top:38px}.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:15px;font-variant-numeric:tabular-nums;background:#fff}
th,td{padding:9px 12px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line)}
th:first-child{text-align:left}thead th{background:#eaf2ef;color:#354d50}tbody th{font-weight:500}
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:18px}
figure{margin:0;padding:12px 0;border-top:1px solid var(--line)}figure img{display:block;width:100%;height:auto;background:white}
figcaption{font-size:14px;color:var(--muted)}figcaption strong{display:block;color:var(--ink)}footer{margin-top:42px;border-top:1px solid var(--line);padding-top:18px}
</style></head><body><main><header><h1>Obstructive coronary artery disease on routine chest CT</h1>
<p>The OSOCAD classifier uses a self-supervised iMedImage ViT-Base/16 slice encoder and a patient-level transformer. The reference standard was obstructive coronary artery disease on coronary CT angiography.</p>
"""
        + f'<nav aria-label="Project"><a href="{REPO}">Code and training guide</a><a href="{REPO}/blob/v2.0.0/docs/VIT_BASE.md">Model weights and inference</a><a href="#figures">Figures</a><a href="{REPO}/tree/v2.0.0/paper_plots/tables">All aggregate tables</a></nav></header>\n'
        + "\n".join(blocks)
        + '\n<div id="figures"><h2>Figures</h2><p class="note">'
        + html.escape(FIGURE_NOTE)
        + ' <a href="paper_plots/source_data/score_bins.csv">Grouped score counts</a></p>'
        + "\n".join(gallery)
        + f'</div><footer><a href="{REPO}/releases/tag/v2.0.0">v2.0.0 release</a> · <a href="{REPO}/releases/tag/v1.0.1">Previous manuscript release</a></footer></main></body></html>\n'
    )


def expected_pages(root: Path) -> dict[Path, str]:
    tables = read_tables(root)
    readme = root / "README.md"
    return {
        readme: replace_section(
            readme.read_text(encoding="utf-8"), generated_section(tables)
        ),
        root / "index.html": render_index(tables),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--write",
        action="store_true",
        help="Refresh README result tables and index.html",
    )
    group.add_argument(
        "--check",
        action="store_true",
        help="Check both pages against their aggregate inputs (default)",
    )
    args = parser.parse_args(argv)
    expected = expected_pages(ROOT)
    drift = [
        p
        for p, value in expected.items()
        if not p.exists() or p.read_text(encoding="utf-8") != value
    ]
    if args.write:
        for path in drift:
            path.write_text(expected[path], encoding="utf-8")
        print(f"Updated {len(drift)} public display files.")
        return 0
    if drift:
        print(
            "Display drift in "
            + ", ".join(p.name for p in drift)
            + ". Review aggregate inputs, then run with --write."
        )
        return 1
    print("PASS: README and index.html agree with the public aggregate tables.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

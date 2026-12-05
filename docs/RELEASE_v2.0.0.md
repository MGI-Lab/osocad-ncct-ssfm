# v2.0.0 manuscript release

The revised study evaluates a medical ViT-Base/16 classifier on routine non-contrast chest CT. This release pairs the [inference and training code](VIT_BASE.md) with the [final classifier and self-supervised medical encoder](../models/MODEL_INDEX.tsv).

The [clinical results](../paper_plots/tables/primary.csv), [main model comparisons](../paper_plots/tables/table3.csv) and supplementary encoder comparisons accompany the 16 statistical panels in [paper_plots](../paper_plots). The public ROC and score-distribution panels use grouped score counts. The README and project page render their numerical tables from the versioned results of the original participant-level analysis. The proposed method is one selected checkpoint. Comparison models in Table 3 are three-seed means, and the CT-specific comparison in S4 uses a common training subset.

The [v1.0.1 release](https://github.com/MGI-Lab/osocad-ncct-ssfm/releases/tag/v1.0.1) provides the historical code and results. Patient-level inputs and individual prediction files are covered by the [availability statement](AVAILABILITY.md).

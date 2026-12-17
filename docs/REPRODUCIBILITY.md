# Reproducing the manuscript results

## Reported classifier

The study allocated 2,056 examinations to training and 513 to internal validation. In the reported run (seed 17), internal validation AUC peaked at epoch 6 of 11.

The ViT-Base/16 classifier learned from CCTA labels and training-only soft targets. Inference uses the final classifier alone. See the [model guide](VIT_BASE.md) for input preparation, training and inference.

## Clinical and benchmark tables

The [clinical tables](../paper_plots/README.md#clinical-tables) report AUCs as fractions. The [model comparisons](../paper_plots/README.md#model-comparisons) report AUCs as percentages.

Table 3 and Supplementary Table S3 compare one primary checkpoint with the mean of three runs per comparator. Model comparisons in the pooled external cohort were exploratory.

Use the reference rows in S4 for CT-specific comparisons on the common subset.

## Figures and verification

The [16 manuscript panels](../paper_plots/README.md#public-statistical-panels) include full-score ROC curves and static scatterplots. The [grouped plotting example](../paper_plots/README.md#plots-from-grouped-counts) cannot reconstruct either from binned counts.

Run the [validation checks](VALIDATION.md) to verify the published files and displays. Recomputing patient-level predictions and clinical statistics requires [authorized study data](AVAILABILITY.md).

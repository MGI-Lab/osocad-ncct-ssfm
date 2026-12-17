# Reproducing the revised manuscript results

The [v2 model guide](VIT_BASE.md) covers loading the classifier, preparing cardiac-region inputs, training with the medical encoder and evaluating an authorized local dataset.

## Reported classifier

The slice encoder was initialized with self-supervised iMedImage ViT-Base/16 weights. Downstream training combined cross-entropy on CCTA labels (weight 0.35) with a soft-target loss on the training records (weight 0.65, temperature 2). Single-view inference requires only the final classifier. A new hard-label-only run uses a different training objective.

The reported checkpoint was trained with seed 17. Within this run, epoch 6 of 11 had the highest AUC on the 513-participant internal validation cohort. The training cohort comprised 2,056 participants for reporting and scoring, with 2,055 records used for fitting. The external cohort had informed earlier model development and selection of the reported model. External comparisons are exploratory.

## Clinical and benchmark tables

| Files under [paper_plots/tables](../paper_plots/tables) | Contents |
| --- | --- |
| [primary.csv](../paper_plots/tables/primary.csv) | Seven cohort summaries with denominators, point estimates and confidence intervals |
| [cac_auc.csv](../paper_plots/tables/cac_auc.csv), [cac_fixed.csv](../paper_plots/tables/cac_fixed.csv), [cac_paired.csv](../paper_plots/tables/cac_paired.csv) | Discrimination, threshold metrics and paired comparisons with gated and non-gated Agatston scores |
| [cac_matched.csv](../paper_plots/tables/cac_matched.csv) | Sensitivity at matched specificity |
| [table3.csv](../paper_plots/tables/table3.csv) | Main comparisons with supervised and self-supervised encoders |
| [s1.csv](../paper_plots/tables/s1.csv), [s1_paired_auc.csv](../paper_plots/tables/s1_paired_auc.csv), [s2.csv](../paper_plots/tables/s2.csv) | Matched medical versus random initialization, paired AUC differences, and frozen-encoder comparisons |
| [s3.csv](../paper_plots/tables/s3.csv), [s4.csv](../paper_plots/tables/s4.csv) | Architecture and pretraining comparisons, including the separate CT-specific comparison and downstream training costs |

AUCs in the primary clinical table are fractions. Table 3 and S1–S4 report AUCs as percentages. The two external sites are also reported as one pooled cohort. AUC intervals and paired AUC comparisons used DeLong's method. Binary-metric intervals used 1,000 percentile-bootstrap resamples. Sensitivity and specificity comparisons used exact McNemar tests. Paired NPV differences used 10,000 bootstrap resamples. Pooled external resampling was stratified by center.

Table 3 and S3 report one primary checkpoint and comparator means over three seeds. S4 compares CT models on their common subset, including 1,730 training records, 747 pooled external participants, 402 prospective participants and 2,387 real-world participants. The reference row for this comparison is in S4. Training time is the duration of downstream training and validation for the stated run or runs.

## Public figures and local reanalysis

The [figure directory](../paper_plots) contains the manuscript panels for Figure 2a–f (diagnostic performance) and Figure 3a–f (comparisons with calcium scoring). The PNGs come directly from the manuscript. PDF and SVG versions show the same plots. The ROC curves and reported AUCs use the full continuous scores.

Extended Data Figure 2a–d shows the original scatterplots of predicted probability by patient index and CCTA status as static PNGs. The [aggregate plotting example](../paper_plots#plots-from-grouped-counts) uses [grouped score counts](../paper_plots/source_data/score_bins.csv) to draw interval summaries and selected ROC operating points. The bins alone cannot reproduce the scatterplots or the full ROC curves.

Run these commands from the repository root to verify the release files and the two public result displays.

```bash
python code/validation/verify_submission.py
python code/plotting/build_github_english_release.py --check
```

After changing the approved aggregate inputs, refresh the displays with `python code/plotting/build_github_english_release.py --write`. The display generator reads aggregate CSV files. Independent reproduction of individual predictions or clinical statistics requires the authorized study inputs. See [availability](AVAILABILITY.md).

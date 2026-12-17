# Clinical results and published comparisons

The clinical tables describe the selected medical ViT-Base/16 checkpoint. Its AUC was 0.8372 in pooled external validation (747 examinations), 0.8911 prospectively (410), and 0.8569 in the real-world cohort (2,388). Internal validation comprised 513 examinations and informed epoch selection. Earlier model development and the choice of the reported model drew on external results, making comparisons on that cohort exploratory. The training cohort contained 2,056 scored examinations, of which 2,055 were used to fit this checkpoint.

## Clinical tables

| File | Scope and units |
| --- | --- |
| [Primary performance](tables/primary.csv) | Seven cohorts. Full-score AUC, thresholded diagnostic performance, positive prediction fraction and false positives per 1,000. |
| [Confusion counts](tables/counts.csv) | TN, FP, FN and TP for the AI and calcium-score thresholds. |
| [CAC AUC](tables/cac_auc.csv) | Continuous AI, ECG-gated and non-gated calcium-score AUCs with 95% intervals. |
| [CAC threshold performance](tables/cac_fixed.csv) | AI at probability ≥0.5 and CAC at ≥100 and ≥300 (Agatston units). |
| [Paired CAC comparisons](tables/cac_paired.csv) | Two-sided p-values for AUC, sensitivity, specificity, accuracy and NPV. The NPV difference and excess false positives per 1,000 examinations use AI minus CAC. |
| [Sensitivity at matched specificity](tables/cac_matched.csv) | Observed CAC specificity, sensitivity of each method, and AI minus CAC sensitivity. AI sensitivity is interpolated on the cohort ROC at the comparator specificity. |

Values and interval bounds in the clinical tables are fractions, except the explicitly named rates per 1,000. Pooled external resampling preserves the two center sizes. AUC intervals and comparisons use DeLong's method. The diagnostic measures, excess false positives and matched-specificity analysis use 1,000 paired case-bootstrap replicates. Threshold comparisons for sensitivity, specificity and accuracy use exact two-sided McNemar tests. The NPV difference uses 10,000 paired bootstrap replicates and a two-sided, centered bootstrap test with an add-one correction. AUC p-values compare continuous scores, so their values repeat across the two thresholds. The primary AI and CAC use the same CCTA-defined obstructive CAD reference.

## Model comparisons

| Manuscript table | Source and interpretation |
| --- | --- |
| [Table 3](tables/table3.csv) | Proposed method and five representative pretrained comparators on the full external, prospective and real-world cohorts. |
| [S1](tables/s1.csv) and [paired AUC differences](tables/s1_paired_auc.csv) | Three matched training experiments comparing medical vs. random initialization with a 16-layer patient Transformer, mean pooling, or full-network optimization from the first epoch. The paired differences cover the full-network experiment with equal learning-rate search budgets. |
| [S2](tables/s2.csv) | Frozen encoders with a trained linear classifier. Each probe used 2,055 training examinations and selected one of seven regularization values on 513 internal validation examinations. The proposed-method row describes the frozen medical encoder. |
| [S3](tables/s3.csv) | Primary checkpoint plus ten general-purpose comparators. The latter used three seeds (17, 43, 91) and a shared fixed downstream learning-rate schedule. Under the primary training regimen a second run obtained 80.9%, 88.5% and 85.7% AUC on pooled external, prospective and real-world examinations. |
| [S4](tables/s4.csv) | CT-specific models and three separately trained ViT-B/16 references. All used the common CT subset with 1,730 training, 110 validation, 328 internal testing, 747 external, 402 prospective and 2,387 real-world examinations. SuPreM used supervised CT pretraining. |

Benchmark AUC columns are percentages rounded to one decimal place. AUC differences in the separate S1 paired analysis are fractions with 95% intervals over 1,000 paired bootstrap replicates. Table 3 and S3 show a single selected proposed model and three-seed mean comparator AUCs under different training regimens. S1 compares each initialization within its stated regimen. In S4, fixed and validation-selected learning rates that gave the same selected runs are combined. CT models and slice-based references differed in input representation and optimization budget. AUC differences between Table 3 and S4 also reflect different training/test cohorts and protocols.

Parameter counts include the encoder and classifier in millions. Hours measure logged downstream training and validation for a selected run (mean per seed when applicable). They exclude pretraining and unselected searches. For the proposed model, 88.8 million parameters and 0.84 hours refer to one downstream training run. These numbers do not measure total development cost or inference latency.

## Public statistical panels

| Manuscript panels | Data represented |
| --- | --- |
| Figure 2 [a](Figure2_A.pdf), [b](Figure2_B.pdf), [c](Figure2_C.pdf), [d](Figure2_D.pdf), [e](Figure2_E.pdf), [f](Figure2_F.pdf) | Full ROC curves with insets and orange markers at the prespecified 0.5 threshold, and sensitivity, specificity and AUC with intervals by cohort. |
| Figure 3 [a](Figure3_A.pdf), [b](Figure3_B.pdf), [c](Figure3_C.pdf), [d](Figure3_D.pdf), [e](Figure3_E.pdf), [f](Figure3_F.pdf) | Paired comparisons of AI against continuous gated/non-gated CAC, and sensitivity and NPV at CAC ≥100. |
| Extended Data Figure 2 [a](ExtendedDataFigure2_A.png), [b](ExtendedDataFigure2_B.png), [c](ExtendedDataFigure2_C.png), [d](ExtendedDataFigure2_D.png) | Predicted probabilities by patient index in the internal, pooled external, prospective and real-world cohorts. Orange and teal indicate positive and negative CCTA findings. The dashed line marks the 0.5 threshold. |

All 16 PNGs come directly from the manuscript. Figures 2 and 3 are also available as PDF and SVG. The ROC curves, AUCs and confidence intervals use the full continuous scores.

Extended Data Figure 2 is available as static PNGs only. Each point represents one examination. The underlying prediction files and the mapping between plot indices and study records remain with the participating institutions.

The confusion counts suffice to check the reported thresholded point estimates. Recomputing full ROC curves, resampling intervals and paired p-values from the original examinations requires restricted inputs.

From the repository root, verify the published assets using the Python standard library:

```sh
python code/validation/verify_v2_aggregates.py
```

## Plots from grouped counts

Each [score interval](source_data/score_bins.csv) contains at least five examinations from each reference-outcome group. Bins include their lower bound and exclude the upper bound, except the final AI bin includes 1.0.

The following command generates a separate set of 16 plots from the public CSVs using Matplotlib and NumPy. Its ROC lines connect the available bin boundaries. Their areas can differ from the full-score AUCs in the legends. Use the files linked above for the manuscript figures.

```sh
python code/plotting/render_public_panels.py --output outputs/grouped_panels
```

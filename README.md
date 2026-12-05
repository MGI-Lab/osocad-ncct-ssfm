# OSOCAD | Obstructive coronary artery disease on routine non-contrast chest CT

OSOCAD estimates the probability of obstructive coronary artery disease from a routine, non-ECG-gated chest CT. The reference standard was coronary CT angiography (CCTA), with obstruction defined as at least 50% luminal stenosis in a major epicardial artery.

**The revised manuscript uses a self-supervised iMedImage ViT-Base/16 slice encoder.** The classifier projects 768-dimensional slice features to 192 dimensions and aggregates 32 cardiac-region slices with a patient-level transformer. One forward pass produces the reported score. The prespecified positive threshold was 0.5.

[Study figures and results](#manuscript-results) · [Model inputs and training guide](docs/VIT_BASE.md) · [Model and data availability](docs/AVAILABILITY.md) · [v2.0.0 release](https://github.com/MGI-Lab/osocad-ncct-ssfm/releases/tag/v2.0.0)

## Use the model

| Weight | Purpose |
| --- | --- |
| [osocad_vitbase_classifier.safetensors](https://github.com/MGI-Lab/osocad-ncct-ssfm/releases/download/v2.0.0/osocad_vitbase_classifier.safetensors) | Final classifier for single-view inference on cardiac-region inputs |
| [imed_vitbase_encoder.safetensors](https://github.com/MGI-Lab/osocad-ncct-ssfm/releases/download/v2.0.0/imed_vitbase_encoder.safetensors) | Self-supervised medical encoder for starting a new training run |

The same filenames are available under `models/` through Git LFS. See the [weight index](models/MODEL_INDEX.tsv) for checksums and the [model guide](docs/VIT_BASE.md) for the environment, slice order and preprocessing.

For one prepared cardiac-region CT, supply the directory containing its ordered slices. The output is a NumPy array of probabilities.

```bash
python code/inference/predict_base.py \
  --weights models/osocad_vitbase_classifier.safetensors \
  --roi-dir /path/to/ordered_roi_slices \
  --output /path/to/new_probability.npy
```

The reported downstream training used CCTA labels and training-only soft targets. To train with that objective on an authorized dataset, use the medical encoder, the prepared image array and a manifest with training/validation roles. See the [model guide](docs/VIT_BASE.md) for generating soft targets and for the hard-label fine-tuning option.

```bash
python code/training/train_base.py \
  --images /path/to/prepared_images.npy \
  --manifest /path/to/train_validation_manifest.csv \
  --encoder models/imed_vitbase_encoder.safetensors \
  --teacher-probabilities \
  --output-dir /path/to/new_training_run
```

<!-- BEGIN APPROVED RESULTS -->

## Manuscript results

### Diagnostic performance

| Cohort | Participants | Obstructive CAD | AUC (95% CI) | Sensitivity (%) | Specificity (%) | NPV (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Training cohort | 2,056 | 676 | 0.9184 (0.906–0.931) | 84.3 | 84.6 | 91.7 |
| Internal validation | 513 | 168 | 0.8828 (0.853–0.912) | 77.4 | 79.4 | 87.8 |
| External center 1 | 470 | 244 | 0.8390 (0.803–0.875) | 79.1 | 73.5 | 76.5 |
| External center 2 | 277 | 86 | 0.8357 (0.784–0.888) | 70.9 | 80.1 | 86.0 |
| Combined external validation | 747 | 330 | 0.8372 (0.808–0.867) | 77.0 | 76.5 | 80.8 |
| Prospective validation | 410 | 108 | 0.8911 (0.852–0.930) | 86.1 | 75.8 | 93.9 |
| Real-world validation | 2,388 | 686 | 0.8569 (0.839–0.874) | 78.9 | 79.2 | 90.3 |

AUC is shown with its 95% confidence interval. Binary metrics use a fixed probability threshold of 0.5. The combined external cohort pools the two centers listed above it. [Source CSV](paper_plots/tables/primary.csv)

### Comparison with coronary artery calcium scoring

| Cohort | Proposed method | Non-gated Agatston | ECG-gated Agatston |
| --- | --- | --- | --- |
| Combined external validation | 0.837 | 0.824 | 0.868 |
| Prospective validation | 0.891 | 0.857 | 0.898 |
| Real-world validation | 0.857 | 0.813 | 0.866 |

AUCs use continuous scores. ECG-gated scoring used a dedicated calcium-scoring acquisition. Non-gated scoring and the proposed model used routine chest NCCT. [Source CSV](paper_plots/tables/cac_auc.csv)

### Comparison with existing pretrained models

| Model | Combined external (%) | Prospective (%) | Real-world (%) |
| --- | --- | --- | --- |
| Proposed method | 83.7 | 89.1 | 85.7 |
| ResNet-50, mean pooling | 77.2 | 87.1 | 82.4 |
| ConvNeXt-T | 80.0 | 87.0 | 83.8 |
| ImageNet ViT-B/16 | 76.7 | 87.1 | 83.1 |
| Swin-T | 81.6 | 88.0 | 84.1 |
| DINOv2 ViT-B/14 | 81.8 | 88.8 | 85.5 |

AUCs are percentages. The proposed method is the reported single checkpoint. Each comparator is the mean of three training seeds. The external cohort informed earlier model development and selection of the reported model, so external comparisons are exploratory. [Source CSV](paper_plots/tables/table3.csv)

Supplementary comparisons cover [matched medical and random initialization](paper_plots/tables/s1.csv), [frozen encoders](paper_plots/tables/s2.csv), [general-purpose encoders](paper_plots/tables/s3.csv) and [CT-specific models on the common training subset](paper_plots/tables/s4.csv).

### Figures

Public ROC curves and score distributions are drawn from grouped score counts, so their shapes can differ from plots of the individual study scores. AUC estimates and confidence intervals are reported from the original participant-level analysis. [Grouped score counts](paper_plots/source_data/score_bins.csv)

#### Figure 2

| Panel | Preview | PDF | SVG |
| --- | --- | --- | --- |
| a | [PNG](paper_plots/Figure2_A.png) | [PDF](paper_plots/Figure2_A.pdf) | [SVG](paper_plots/Figure2_A.svg) |
| b | [PNG](paper_plots/Figure2_B.png) | [PDF](paper_plots/Figure2_B.pdf) | [SVG](paper_plots/Figure2_B.svg) |
| c | [PNG](paper_plots/Figure2_C.png) | [PDF](paper_plots/Figure2_C.pdf) | [SVG](paper_plots/Figure2_C.svg) |
| d | [PNG](paper_plots/Figure2_D.png) | [PDF](paper_plots/Figure2_D.pdf) | [SVG](paper_plots/Figure2_D.svg) |
| e | [PNG](paper_plots/Figure2_E.png) | [PDF](paper_plots/Figure2_E.pdf) | [SVG](paper_plots/Figure2_E.svg) |
| f | [PNG](paper_plots/Figure2_F.png) | [PDF](paper_plots/Figure2_F.pdf) | [SVG](paper_plots/Figure2_F.svg) |

#### Figure 3

| Panel | Preview | PDF | SVG |
| --- | --- | --- | --- |
| a | [PNG](paper_plots/Figure3_A.png) | [PDF](paper_plots/Figure3_A.pdf) | [SVG](paper_plots/Figure3_A.svg) |
| b | [PNG](paper_plots/Figure3_B.png) | [PDF](paper_plots/Figure3_B.pdf) | [SVG](paper_plots/Figure3_B.svg) |
| c | [PNG](paper_plots/Figure3_C.png) | [PDF](paper_plots/Figure3_C.pdf) | [SVG](paper_plots/Figure3_C.svg) |
| d | [PNG](paper_plots/Figure3_D.png) | [PDF](paper_plots/Figure3_D.pdf) | [SVG](paper_plots/Figure3_D.svg) |
| e | [PNG](paper_plots/Figure3_E.png) | [PDF](paper_plots/Figure3_E.pdf) | [SVG](paper_plots/Figure3_E.svg) |
| f | [PNG](paper_plots/Figure3_F.png) | [PDF](paper_plots/Figure3_F.pdf) | [SVG](paper_plots/Figure3_F.svg) |

#### Extended Data Figure 2

| Panel | Preview | PDF | SVG |
| --- | --- | --- | --- |
| a | [PNG](paper_plots/ExtendedDataFigure2_A.png) | [PDF](paper_plots/ExtendedDataFigure2_A.pdf) | [SVG](paper_plots/ExtendedDataFigure2_A.svg) |
| b | [PNG](paper_plots/ExtendedDataFigure2_B.png) | [PDF](paper_plots/ExtendedDataFigure2_B.pdf) | [SVG](paper_plots/ExtendedDataFigure2_B.svg) |
| c | [PNG](paper_plots/ExtendedDataFigure2_C.png) | [PDF](paper_plots/ExtendedDataFigure2_C.pdf) | [SVG](paper_plots/ExtendedDataFigure2_C.svg) |
| d | [PNG](paper_plots/ExtendedDataFigure2_D.png) | [PDF](paper_plots/ExtendedDataFigure2_D.pdf) | [SVG](paper_plots/ExtendedDataFigure2_D.svg) |

<!-- END APPROVED RESULTS -->

## Reproduce the public display

```bash
python code/validation/verify_submission.py
python code/plotting/build_github_english_release.py --check
```

The published result files contain cohort-level statistics, plots and summary distributions. Study images, clinical records and individual predictions remain with the participating institutions. See [reproducibility](docs/REPRODUCIBILITY.md), [validation](docs/VALIDATION.md), and [privacy](PRIVACY.md).

The [v1.0.1 archive](https://github.com/MGI-Lab/osocad-ncct-ssfm/releases/tag/v1.0.1) preserves the earlier manuscript package.

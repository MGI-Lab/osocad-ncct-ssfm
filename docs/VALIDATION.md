# Validation guide

## Verify the versioned results

Run from the repository root:

```bash
python code/validation/verify_submission.py
python code/plotting/build_github_english_release.py --check
```

The [artifact manifest](../paper_plots/submission_manifest.json) identifies the versioned publication files. The display check rebuilds the expected README result section and project page in memory from the aggregate clinical and benchmark tables. A drift message names the affected file.

## Verify a model installation

Use the [model guide](VIT_BASE.md) and [weight index](../models/MODEL_INDEX.tsv) to select the correct tensors. With the model dependencies installed, inspect the two entry points:

```bash
python code/inference/predict_base.py --help
python code/training/train_base.py --help
```

For an end-to-end local check, run single-view inference with the final classifier on a prepared cardiac-region input and compare the saved positive-class probability with its internally archived prediction. Recalculate clinical AUCs on the corresponding cohort. Predictions and reference labels are restricted inputs. The public aggregate and file-integrity checks can be run separately from this patient-level analysis.

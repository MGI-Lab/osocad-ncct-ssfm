# iMedImage ViT-Base CAD classifier

The proposed method predicts obstructive coronary artery disease from cardiac regions of interest on routine non-contrast chest CT. Its 2D iMedImage ViT-Base/16 encoder processes 32 axial slices separately. A learned linear layer projects the 768-dimensional slice representations to 192 dimensions. A 16-layer, six-head patient transformer and a two-class head produce one probability per examination. The full network has 88,776,770 parameters, including 85,643,520 in the slice encoder.

## Weights and environment

Use the file names and SHA-256 digests in the [model index](../models/MODEL_INDEX.tsv). With Git LFS installed, use `git lfs pull` to obtain the two weight files in `models/`. Alternatively, download the release assets into that directory and verify them using `sha256sum -c models/SHA256SUMS` from the repository root. The classifier and the medical encoder are separate safetensors exports. Each contains only named model tensors, a schema identifier and a role. Use `osocad_vitbase_classifier.safetensors` for inference and `imed_vitbase_encoder.safetensors` for training. The public `models/best.pth` is the historical downstream classifier.

The encoder uses Meta's DINOv3 implementation with four storage tokens and rotary positional embeddings. The downstream classifier was initialized with the self-supervised iMedImage medical ViT-Base encoder. Pretraining projection heads are excluded from the encoder export. Refer to the [third-party notice and license](../code/training/vendor/NOTICE.md).

The following environment was tested on Python 3.11 with PyTorch 2.8.0. For a GPU, install the corresponding CUDA-enabled PyTorch build. CPU inference is also supported.

```bash
python -m pip install -r requirements-model.txt
```

## Single-view inference

The study used TotalSegmentator to locate the heart and extract its bounding box. Within this cardiac ROI, the linear soft-tissue window had a level of 40 HU and a width of 400 HU. Values were clipped to −160 through 240 HU and mapped to 8-bit PNG slices before inference.

Prepare heart ROIs in axial slice order. Supply one uint8 NumPy array of shape `(N,32,224,224)`, or use `--roi-dir` for one examination's folder of prewindowed cardiac ROI slices. For the folder input, the loader sorts files by the last numeric component of each stem, then by filename. It takes evenly spaced slice indices using the original sampling rule, repeats slices for shorter volumes, converts each slice to grayscale, and resizes it to 224 × 224 with bilinear interpolation. Each grayscale image is repeated across three channels and normalized using means (0.485, 0.456, 0.406) and standard deviations (0.229, 0.224, 0.225). The classifier accepts prepared cardiac ROIs. Acquisition, windowing and extraction of the heart must be handled before this entry point.

```bash
python code/inference/predict_base.py --weights models/osocad_vitbase_classifier.safetensors \
  --images local/heart_rois.npy --output local/probabilities.npy --device cuda
```

The output is a float64 vector of positive-class probabilities in input order. Single-view inference uses the original orientation, FP32 model evaluation and batch size four. The native encoder retains its bfloat16 rotary position calculations. CPU and GPU kernels can give slightly different probabilities. The class-1 probability is the sigmoid of the difference between the two logits. The paper uses a positive probability threshold of 0.5. Use a fresh output filename for each run.

## Downstream training

Provide a local `(N,32,224,224)` uint8 array and a CSV manifest with columns `index,patient,label,split`. The index is the zero-based row of the array, patient is a local grouping key, label is 0 or 1, and split is either `train` or `validation`. Use patient-disjoint partitions and retain the original order within each split when replaying an existing run. Both splits must contain both labels. The trainer accepts only these two splits.

The manuscript used 0.35 hard-label cross-entropy and 0.65 binary distillation loss with temperature two. The soft targets were archived class-1 probabilities from a frozen prior CAD classifier, used exclusively on training records. For this recipe, supply a fifth CSV column, `teacher_probability`, with the teacher's positive-class probability at temperature one on each training row. Leave it empty on validation rows. With these inputs, the trainer performs the same softening and temperature-squared loss scaling used in the study.

```bash
python code/training/train_base.py --encoder models/imed_vitbase_encoder.safetensors \
  --images local/heart_rois.npy --manifest local/train_validation.csv \
  --teacher-probabilities --output-dir local/run --device cuda
```

Two additional training modes support new datasets. With a four-column manifest, replace `--teacher-probabilities` with `--teacher-weights models/best.pth` to score only training images using the frozen public classifier, or with `--supervised-only` to train using only hard labels. Regenerated probabilities depend on input preparation and can differ from the archived training targets. The supervised-only run uses a different objective from the manuscript. Neither additional mode uses teacher outputs for validation or inference.

The training recipe uses seed 17 by default, AdamW with weight decay 0.07, peak learning rates of 0.00001 for the backbone and 0.0001 for the patient head, batch size four with four-way accumulation and gradient clipping at 10. The backbone is frozen for the first epoch. Shared affine, intensity, gamma and small translation augmentations preserve alignment across slices. The training horizon is 16 epochs with internal-validation AUC selection, a minimum of eight planned epochs and patience five. CUDA training uses bfloat16 autocast. The first epoch attaining the highest validation AUC is saved as `best.safetensors`. For the manuscript checkpoint, this was epoch 6 of 11, on 513 internal validation records. The historical soft-target classifier had previously been selected using pooled external AUC; the pooled external results should be interpreted with that prior exposure in mind.

The regression test can exercise the released weights on a fixed four-case synthetic array. It includes device-specific expected outputs for CPU and CUDA.

```bash
OSOCAD_CLASSIFIER=models/osocad_vitbase_classifier.safetensors python -m unittest discover -s tests -p 'test_vitbase.py' -v
```

Full study retraining requires the institution's original partitions, input ROIs and archived training targets. The public inference path uses only the downstream checkpoint and the input ROIs. Institutional case data and per-case probabilities are kept outside the release.

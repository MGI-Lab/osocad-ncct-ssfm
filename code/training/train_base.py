"""Train the iMedImage ViT-Base CAD classifier on an institutional cardiac ROI dataset."""

import argparse
import csv
import json
import math
import os
import random
from pathlib import Path

import numpy as np
import torch
from scipy.special import expit
from sklearn.metrics import roc_auc_score
from torch.nn import functional as F

from base_data import augment_training_batch, batch_images, predict, read_images
from vitbase import CADViTBase, load_weights, save_weights


def read_split(path, n_images, use_archived_targets):
    rows = {"train": [], "validation": []}
    seen_indices = set()
    patient_roles = {}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = {"index", "patient", "label", "split"}
        if use_archived_targets:
            columns.add("teacher_probability")
        if not columns <= set(reader.fieldnames or []):
            raise ValueError(f"Manifest requires columns {sorted(columns)}")
        for line, row in enumerate(reader, 2):
            split = row["split"]
            if split not in rows:
                raise ValueError(
                    f"Unexpected split on line {line}. Supply only train and validation rows"
                )
            index, label, patient = int(row["index"]), int(row["label"]), row["patient"].strip()
            if (
                index in seen_indices
                or not 0 <= index < n_images
                or label not in (0, 1)
                or not patient
            ):
                raise ValueError(f"Invalid or duplicate record on line {line}")
            if patient in patient_roles and patient_roles[patient] != split:
                raise ValueError(f"Patient appears in both splits on line {line}")
            seen_indices.add(index)
            patient_roles[patient] = split
            target = row.get("teacher_probability", "").strip()
            if split == "validation" and target:
                raise ValueError("Teacher targets belong only to training rows")
            if split == "train" and use_archived_targets:
                target = float(target)
                if not 0 <= target <= 1:
                    raise ValueError(f"Invalid positive-class teacher probability on line {line}")
            elif target:
                raise ValueError(
                    "Supplied teacher probabilities disagree with the selected objective"
                )
            rows[split].append((index, label, target))
    for split, records in rows.items():
        if {row[1] for row in records} != {0, 1}:
            raise ValueError(f"{split} must contain both classes")
    return rows["train"], rows["validation"]


@torch.inference_mode()
def score_training_teacher(weights, cache, indices, device):
    # The archived classifier takes unnormalized [0,1] RGB slices and 16 patient layers.
    from model import ThymomaTransformerClassifier

    teacher = ThymomaTransformerClassifier(num_layers=16, max_slices=32, backbone_checkpoint=None)
    state = torch.load(weights, map_location="cpu", weights_only=True, mmap=True)[
        "model_state_dict"
    ]
    teacher.load_state_dict(state, strict=True)
    teacher.to(device).eval()
    scores = []
    previous = torch.backends.cuda.matmul.allow_tf32
    try:
        torch.backends.cuda.matmul.allow_tf32 = False
        with torch.backends.cudnn.flags(allow_tf32=False):
            for start in range(0, len(indices), 4):
                grayscale = torch.from_numpy(
                    np.array(cache[indices[start : start + 4]], copy=True)
                ).to(device)
                x = grayscale.float().div_(255).unsqueeze(2).expand(-1, -1, 3, -1, -1).contiguous()
                logits = teacher(x)
                scores.extend((logits[:, 1].double() - logits[:, 0].double()).cpu().tolist())
    finally:
        torch.backends.cuda.matmul.allow_tf32 = previous
    return expit(scores)


def soften(probabilities, temperature):
    bounded = np.clip(np.asarray(probabilities, dtype=np.float64), 1e-7, 1 - 1e-7)
    return expit((np.log(bounded) - np.log1p(-bounded)) / temperature).astype(np.float32)


def seed_rng(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def run(args):
    cache = read_images(args.images)
    training, validation = read_split(args.manifest, len(cache), args.teacher_probabilities)
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise ValueError("Select a new or empty output directory")
    if not 1 <= args.epochs <= 16:
        raise ValueError("epochs must be between 1 and 16")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device(args.device)
    if device.type not in {"cpu", "cuda"}:
        raise ValueError("Expected a CPU or CUDA device")
    train_indices, train_labels, probabilities = zip(*training)
    valid_indices, valid_labels, _ = zip(*validation)
    valid_indices = list(valid_indices)
    if args.teacher_weights:
        probabilities = score_training_teacher(
            args.teacher_weights, cache, list(train_indices), device
        )
    targets = None if args.supervised_only else soften(probabilities, temperature=2.0)

    seed_rng(args.seed)
    model = CADViTBase(args.seed)
    load_weights(model, args.encoder, "encoder")
    model.to(device)
    head = [p for k, p in model.named_parameters() if not k.startswith("backbone.")]
    optimizer = torch.optim.AdamW(
        [{"params": list(model.backbone.parameters())}, {"params": head}], weight_decay=0.07
    )
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = True
    best_auc, best_epoch = -1, -1
    for epoch in range(args.epochs):
        if epoch >= 8 and epoch - 1 - best_epoch >= 5:
            break
        model.train()
        frozen = epoch == 0
        model.backbone.requires_grad_(not frozen)
        if frozen:
            model.backbone.eval()
        # The study's planned 16-epoch schedule is retained for shorter smoke runs.
        phase = max(0.0, (epoch - 3) / 13)
        scale = 0.2 + 0.8 * (1 + math.cos(math.pi * phase)) * 0.5
        optimizer.param_groups[0]["lr"] = 1e-5 * min(epoch / 3, 1) * scale
        optimizer.param_groups[1]["lr"] = 1e-4 * scale
        epoch_seed = args.seed * 100000 + epoch
        seed_rng(epoch_seed)
        generator = torch.Generator(device=device).manual_seed(epoch_seed + 50000)
        order = np.random.default_rng(epoch_seed).permutation(len(training))
        for start in range(0, len(order), 16):
            group = order[start : start + 16]
            optimizer.zero_grad(set_to_none=True)
            for offset in range(0, len(group), 4):
                part = group[offset : offset + 4]
                indices = [train_indices[i] for i in part]
                images = augment_training_batch(
                    batch_images(cache, indices, device, generator), generator
                )
                labels = torch.tensor([train_labels[i] for i in part], device=device)
                with torch.autocast(
                    device.type, dtype=torch.bfloat16, enabled=device.type == "cuda"
                ):
                    logits = model(images).float()
                loss = F.cross_entropy(logits, labels)
                if targets is not None:
                    margin = logits[:, 1] - logits[:, 0]
                    soft = (
                        F.binary_cross_entropy_with_logits(
                            margin / 2, torch.as_tensor(targets[part], device=device)
                        )
                        * 4
                    )
                    loss = 0.65 * soft + 0.35 * loss
                if not torch.isfinite(loss):
                    raise FloatingPointError("Nonfinite training loss")
                (loss * len(part) / len(group)).backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 10, error_if_nonfinite=True)
            optimizer.step()
        margins = predict(model, cache, valid_indices, device)
        auc = float(roc_auc_score(valid_labels, margins))
        if auc > best_auc:
            best_auc, best_epoch = auc, epoch
            temp = args.output_dir / "best.safetensors.tmp"
            save_weights(model.state_dict(), temp, "classifier")
            os.replace(temp, args.output_dir / "best.safetensors")
        event = {
            "epoch": epoch + 1,
            "validation_auc": auc,
            "best_epoch": best_epoch + 1,
            "best_auc": best_auc,
        }
        print(json.dumps(event), flush=True)
        with (args.output_dir / "training.jsonl").open("a") as handle:
            handle.write(json.dumps(event) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument(
        "--encoder", required=True, type=Path, help="iMedImage encoder-only .safetensors"
    )
    objective = parser.add_mutually_exclusive_group(required=True)
    objective.add_argument(
        "--teacher-probabilities",
        action="store_true",
        help="Use the manifest's training-only teacher_probability column",
    )
    objective.add_argument(
        "--teacher-weights",
        type=Path,
        help="Regenerate training probabilities with the historical classifier",
    )
    objective.add_argument(
        "--supervised-only",
        action="store_true",
        help="Use only hard labels for a separate supervised run",
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--epochs", default=16, type=int)
    parser.add_argument("--seed", default=17, type=int)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    run(parser.parse_args())


if __name__ == "__main__":
    main()

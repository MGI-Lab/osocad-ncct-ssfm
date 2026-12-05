"""Predict obstructive CAD from a single view of each preprocessed cardiac ROI."""

import argparse
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from base_data import predict, read_images, read_roi
from vitbase import CADViTBase, load_weights


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--images", type=Path, help="uint8 (N,32,224,224) .npy array")
    group.add_argument("--roi-dir", type=Path, help="One case's ordered cardiac ROI slices")
    parser.add_argument(
        "--output", type=Path, required=True, help="New .npy file containing probabilities"
    )
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output file already exists")
    device = torch.device(args.device)
    model = CADViTBase()
    load_weights(model, args.weights, "classifier")
    images = read_images(args.images) if args.images is not None else read_roi(args.roi_dir)[None]
    margins = predict(model.to(device), images, list(range(len(images))), device, args.batch_size)
    if not np.isfinite(margins).all():
        raise ValueError("Nonfinite classifier output")
    with args.output.open("xb") as handle:
        np.save(handle, expit(margins), allow_pickle=False)


if __name__ == "__main__":
    main()

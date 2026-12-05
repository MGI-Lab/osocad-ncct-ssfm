"""Read uint8 cardiac ROIs and apply the study's slice-consistent transformations."""

import math
import re
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.nn import functional as F

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


def read_images(path):
    array = np.load(path, mmap_mode="r", allow_pickle=False)
    if (
        array.ndim != 4
        or array.shape[1:] != (32, 224, 224)
        or array.dtype != np.uint8
        or not len(array)
    ):
        raise ValueError("Expected a nonempty uint8 .npy array of shape (N,32,224,224)")
    return array


def read_roi(directory):
    def slice_order(path):
        numbers = re.findall(r"\d+", path.stem)
        return int(numbers[-1]) if numbers else 0, path.name

    paths = sorted(
        (p for p in Path(directory).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}),
        key=slice_order,
    )
    if not paths:
        raise ValueError("The ROI directory contains no supported image files")
    n = len(paths)
    indices = [i * n // 32 for i in range(32)] if n >= 32 else np.linspace(0, n - 1, 32, dtype=int)
    slices = {}
    for i in set(indices):
        with Image.open(paths[i]) as image:
            slices[i] = np.asarray(image.convert("L").resize((224, 224), Image.Resampling.BILINEAR))
    return np.stack([slices[i] for i in indices])


def batch_images(cache, indices, device, generator=None):
    x = torch.from_numpy(np.array(cache[indices], copy=True)).to(device, non_blocking=True)
    b, n, h, w = x.shape
    x = x.float().div_(255).reshape(b * n, 1, h, w)
    if generator is not None:

        def draw(*shape):
            return torch.rand(*shape, device=device, generator=generator)

        angle = (draw(b) - 0.5) * math.pi / 18
        scale = 0.95 + 0.1 * draw(b)
        theta = torch.zeros(b, 2, 3, device=device)
        theta[:, 0, 0] = theta[:, 1, 1] = angle.cos() / scale
        theta[:, 0, 1] = -angle.sin() / scale
        theta[:, 1, 0] = angle.sin() / scale
        theta[:, :, 2] = (draw(b, 2) - 0.5) * 0.06
        grid = F.affine_grid(theta.repeat_interleave(n, 0), x.shape, align_corners=False)
        x = F.grid_sample(x, grid, align_corners=False, padding_mode="border")
        gain = (0.9 + 0.2 * draw(b)).repeat_interleave(n).view(-1, 1, 1, 1)
        shift = ((draw(b) - 0.5) * 0.05).repeat_interleave(n).view(-1, 1, 1, 1)
        x = (x * gain + shift).clamp_(0, 1)
    x = x.expand(-1, 3, -1, -1)
    mean = x.new_tensor(MEAN).view(1, 3, 1, 1)
    std = x.new_tensor(STD).view(1, 3, 1, 1)
    return ((x - mean) / std).reshape(b, n, 3, h, w)


def augment_training_batch(x, generator):
    mean = x.new_tensor(MEAN).view(1, 1, 3, 1, 1)
    std = x.new_tensor(STD).view(1, 1, 3, 1, 1)
    gray = (x[:, :, :1] * std[:, :, :1] + mean[:, :, :1]).clamp_(0, 1)
    gamma = (
        torch.rand((len(x), 1, 1, 1, 1), generator=generator, device=x.device) * 0.6 - 0.3
    ).exp()
    gray = gray.pow_(gamma)
    b, n, c, h, w = gray.shape
    offset_seed = int(torch.randint(0, 2**30, (1,), generator=generator, device=x.device).item())
    offset_rng = torch.Generator().manual_seed(offset_seed)
    offsets = torch.randint(-5, 6, (b, 2), generator=offset_rng).tolist()
    gray = F.pad(gray.reshape(b * n, c, h, w), (5, 5, 5, 5), mode="reflect").reshape(
        b, n, c, h + 10, w + 10
    )
    gray = torch.stack(
        [
            gray[i, :, :, 5 + dy : 5 + dy + h, 5 + dx : 5 + dx + w]
            for i, (dy, dx) in enumerate(offsets)
        ]
    )
    return (gray - mean) / std


@torch.inference_mode()
def predict(model, images, indices, device, batch_size=4):
    if batch_size < 1:
        raise ValueError("Batch size must be positive")
    model.eval()
    previous = torch.backends.cuda.matmul.allow_tf32
    try:
        torch.backends.cuda.matmul.allow_tf32 = False
        with torch.backends.cudnn.flags(allow_tf32=False):
            scores = []
            for start in range(0, len(indices), batch_size):
                x = batch_images(images, indices[start : start + batch_size], device)
                logits = model(x)
                scores.extend((logits[:, 1].double() - logits[:, 0].double()).cpu().tolist())
    finally:
        torch.backends.cuda.matmul.allow_tf32 = previous
    return np.asarray(scores, dtype=np.float64)

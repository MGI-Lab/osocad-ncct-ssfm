"""Base classifier regression tests. Set OSOCAD_CLASSIFIER to exercise the released weights."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code/training"))
try:
    import numpy as np
    import torch
    from PIL import Image
    from scipy.special import expit
    from base_data import batch_images, predict, read_images, read_roi
    from train_base import read_split, soften
    from vitbase import CADViTBase, load_weights, save_weights
except ModuleNotFoundError as exc:
    MODEL_DEPS = str(exc)
else:
    MODEL_DEPS = None


@unittest.skipIf(MODEL_DEPS is not None, f"Install requirements-model.txt ({MODEL_DEPS})")
class BaseTests(unittest.TestCase):
    def test_data_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, shade in [("slice-11", 100), ("slice-2", 10)]:
                Image.new("L", (16, 12), color=shade).save(root / (name + ".png"))
            roi = read_roi(root)
            self.assertEqual((32, 224, 224), roi.shape)
            self.assertEqual(10, roi[0, 0, 0])
            self.assertEqual(100, roi[-1, 0, 0])
            np.save(root / "images.npy", roi[None])
            imgs = read_images(root / "images.npy")
            x = batch_images(imgs, [0], torch.device("cpu"))
            self.assertEqual((1, 32, 3, 224, 224), tuple(x.shape))
            self.assertAlmostEqual(float(x[0, 0, 0, 0, 0]), (10 / 255 - 0.485) / 0.229, places=5)

    def test_split_and_target_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.csv"
            base = "index,patient,label,split,teacher_probability\n0,a,0,train,.2\n1,b,1,train,.8\n2,c,0,validation,\n3,d,1,validation,\n"
            path.write_text(base)
            tr, val = read_split(path, 4, True)
            self.assertEqual((2, 2), (len(tr), len(val)))
            np.testing.assert_allclose(soften([0.2, 0.8], 2), [1 / 3, 2 / 3])
            for unusual in (
                base.replace("3,d", "3,a"),
                base.replace("3,d", "2,d"),
                base.replace("3,d,1,validation,", "3,d,1,validation,.9"),
            ):
                path.write_text(unusual)
                with self.assertRaises(ValueError):
                    read_split(path, 4, True)

    def test_strict_roles_and_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "small.safetensors"
            example = torch.nn.Linear(2, 2)
            save_weights(example.state_dict(), path, "classifier")
            load_weights(torch.nn.Linear(2, 2), path, "classifier")
            with self.assertRaises(ValueError):
                load_weights(example, path, "encoder")
            with self.assertRaises(RuntimeError):
                load_weights(torch.nn.Linear(3, 2), path, "classifier")

    @unittest.skipUnless(
        os.getenv("OSOCAD_CLASSIFIER"), "Set OSOCAD_CLASSIFIER to run the released-weights check"
    )
    def test_classifier_synthetic_predictions(self):
        torch.set_num_threads(3)
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model = CADViTBase()
        load_weights(model, os.environ["OSOCAD_CLASSIFIER"], "classifier")
        images = np.random.default_rng(691).integers(0, 256, (4, 32, 224, 224), dtype=np.uint8)
        got = expit(predict(model.to(device), images, list(range(4)), device))
        # Native rotary positions use bfloat16; CPU and CUDA have distinct reference values.
        expected = (
            [0.49225459, 0.50070035, 0.50604575, 0.50851275]
            if device.type == "cuda"
            else [0.49224984, 0.50068583, 0.50600187, 0.50856559]
        )
        np.testing.assert_allclose(got, expected, atol=2e-5, rtol=0)


if __name__ == "__main__":
    unittest.main()

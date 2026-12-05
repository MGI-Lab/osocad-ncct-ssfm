"""iMedImage ViT-Base/16 encoder and patient-level obstructive CAD classifier."""

import sys
from pathlib import Path

import torch
from safetensors import safe_open
from safetensors.torch import load_file, save_file
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent / "vendor"))
from dinov3.models.vision_transformer import vit_base

FORMAT = "osocad-vitbase-v1"


def patient_layer():
    return nn.TransformerEncoderLayer(
        d_model=192,
        nhead=6,
        dim_feedforward=96,
        dropout=0.2,
        activation="gelu",
        batch_first=True,
        norm_first=False,
    )


class CADViTBase(nn.Module):
    def __init__(self, seed=17):
        super().__init__()
        torch.manual_seed(seed)
        self.backbone = vit_base(
            patch_size=16,
            qkv_bias=False,
            proj_bias=True,
            ffn_bias=True,
            layerscale_init=1e-5,
            norm_layer="layernorm",
            ffn_layer="mlp",
            n_storage_tokens=4,
            mask_k_bias=True,
            untie_cls_and_patch_norms=False,
            untie_global_and_local_cls_norm=True,
            pos_embed_rope_base=100,
            pos_embed_rope_normalize_coords="separate",
            pos_embed_rope_rescale_coords=None,
            pos_embed_rope_dtype="bf16",
            drop_path_rate=0.0,
        )
        self.backbone.init_weights()
        self.projection = nn.Linear(768, 192)
        self.cls_token = nn.Parameter(torch.zeros(1, 1, 192))
        self.pos_embedding = nn.Parameter(torch.zeros(1, 33, 192))
        nn.init.trunc_normal_(self.pos_embedding, std=0.02)
        nn.init.trunc_normal_(self.cls_token, std=0.02)
        self.transformer = nn.TransformerEncoder(patient_layer(), 16, enable_nested_tensor=False)
        self.classifier = nn.Sequential(nn.LayerNorm(192), nn.Dropout(0.2), nn.Linear(192, 2))
        # Each patient layer has independent initial parameters for downstream training.
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed + 100003)
            self.transformer.layers = nn.ModuleList(patient_layer() for _ in range(16))

    def forward(self, images):
        if images.ndim != 5 or tuple(images.shape[1:]) != (32, 3, 224, 224):
            raise ValueError("Expected normalized images of shape (N,32,3,224,224)")
        features = self.backbone(images.reshape(-1, 3, 224, 224))
        features = self.projection(features).reshape(len(images), 32, 192)
        tokens = torch.cat([self.cls_token.expand(len(images), -1, -1), features], dim=1)
        return self.classifier(self.transformer(tokens + self.pos_embedding)[:, 0])


def load_weights(model, path, role):
    if role not in {"classifier", "encoder"}:
        raise ValueError("Unknown weight role")
    with safe_open(path, framework="pt", device="cpu") as handle:
        metadata = handle.metadata() or {}
    if metadata.get("format") != FORMAT or metadata.get("role") != role:
        raise ValueError(f"Expected a {FORMAT} {role} weight file")
    module = model if role == "classifier" else model.backbone
    module.load_state_dict(load_file(path, device="cpu"), strict=True)


def save_weights(state, path, role):
    if role not in {"classifier", "encoder"}:
        raise ValueError("Unknown weight role")
    state = {key: value.detach().cpu().contiguous() for key, value in state.items()}
    save_file(state, path, metadata={"format": FORMAT, "role": role})

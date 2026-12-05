# DINOv3 attribution

The slice encoder uses the DINOv3 Vision Transformer implementation by Meta Platforms, Inc. and affiliates. This subset is distributed with the [DINOv3 License Agreement](DINOv3-LICENSE.md). It was taken from upstream commit [0e682ce](https://github.com/facebookresearch/dinov3/tree/0e682ce3a05555ea52642e43002afc1073874070). The models package initializer is reduced to its attribution header. All included model and layer implementations retain their upstream text and copyright notices.

The downstream classifier uses iMedImage medical pretraining and a patient-level prediction head. The weights distributed for this project contain project-trained tensors. The original DINOv3 pretrained weight files are obtained separately from their provider.

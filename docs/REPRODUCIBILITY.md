# Reproducibility notes

This document records how the released PVT-PraNet and SCOPE checkpoints were produced,
how this package was verified against the original experiment code, and which sources
of variation remain when the models are retrained.

## 1. Protocol

| Item | Setting |
| --- | --- |
| Training pool | 1,450 images released with PraNet (900 Kvasir-SEG, 550 CVC-ClinicDB) |
| Development split | `splits/development_v1.csv`: 1,305 training / 145 internal validation images (image level, seed 42) |
| Test sets | Kvasir (100), CVC-ClinicDB (62), CVC-300 (60), CVC-ColonDB (380), ETIS-LaribPolypDB (196); `splits/test_v1.csv` |
| Checkpoint selection | best internal validation score (Polyp-PVT `test()` routine at 352 px, strict improvement) |
| Test input | bilinear resize to 352 and 448 px, ImageNet normalization, logits averaged after resizing to the native mask size |
| Decision | logit ≥ 0 (probability 0.5); no flipping or other test-time augmentation |
| Metric | foreground Dice per image, averaged per dataset; *mean Dice* = unweighted mean of the five datasets |

Test images are not used for training, checkpoint selection or any tuning. Every file of
the training pool and of the test sets is pinned by SHA-256 in `splits/`.

## 2. Training recipe (MS-100)

The paper (Section IV-B and IV-C) specifies the multi-scale recipe of the released
Polyp-PVT code, identical for both models apart from the coarse head. The configurations in
`configs/` implement it:

* ImageNet-1k PVTv2-B2 encoder (`pvt_v2_b2.pth`), stochastic depth 0.1; decoder and head
  with PyTorch default initialization.
* Batch 16 at 352 × 352 without gradient accumulation, no data augmentation; masks resized
  bilinearly (soft targets).
* Every batch is presented at 256, 352 and 448 px (bilinear, `align_corners=True`) with one
  optimizer update per size.
* Loss: sum over the four outputs `c0 … c3` of the PraNet structure loss, boundary-weighted
  BCE plus weighted IoU (paper, Section III-C). In the released PraNet and Polyp-PVT code,
  which every run of the paper used, the BCE weighting has no effect: the call
  `binary_cross_entropy_with_logits(..., reduce='none')` returns the unweighted mean BCE.
  This package keeps that behaviour so that the loss values are identical
  (see `scope_polyp/losses.py`).
* AdamW, learning rate 1e-4 (constant), weight decay 1e-4; gradients clamped element-wise
  to ±0.5.
* 100 epochs, seed 42, FP32 with TF32 disabled for convolutions and matrix products.

## 3. Lineage of the released checkpoints

The PVT-PraNet checkpoint was trained exactly as specified in Section 2. The run that produced
the SCOPE checkpoint deviated from it in three settings, recorded below: it set no seed, it kept
the PyTorch default of cuDNN convolutions in TF32, and it ran 99 epochs, because the epoch loop
of the released Polyp-PVT script is `range(1, 100)` (the selected epoch, 47, lies well inside
both schedules). These settings concern only how the weights were obtained. Every test number
of the paper and of this repository is computed from the released weights with TF32 disabled.

| | PVT-PraNet | SCOPE |
| --- | --- | --- |
| Coarse head | linear 1×1 convolution (97 parameters) | residual semantic head, RSH (14,497 parameters in training form; 5,985 in the released form; 4,609 after folding) |
| Epochs trained | 100 (a 20-epoch run continued to 100 from its saved model, optimizer and RNG state) | 99 (the epoch loop of the released Polyp-PVT script, `range(1, 100)`) |
| Selected epoch | 94 | 47 |
| Internal validation score | 0.93680 | 0.93603 |
| Seed | 42 | none set |
| TF32 | disabled (convolutions and matrix products) | PyTorch defaults (cuDNN convolutions in TF32; matrix products in FP32) |
| Data-loader workers | 0 | 4 |
| Research checkpoint SHA-256 | `0db7b56a…f5eede0` | `fa54e1d8…f54e748d` |

The configurations in `configs/` follow the protocol of the paper (Section 2), not the
deviations of the SCOPE run. With no data augmentation, the number of data-loader workers
does not change the data.

Hardware and software of the released runs: NVIDIA GeForce RTX 5060 (8 GB), Windows,
PyTorch 2.11.0 with CUDA 12.8.

## 4. Release format

The research checkpoints were converted with `tools/export_checkpoint.py --research`. The
conversion renames modules and removes only tensors that cannot influence any output:

* `adapters.0` — the 1×1 adapter of the stride-4 features, which neither model uses;
* for SCOPE, the low-level branch of the fusion head (`conv5.low`, `conv5.filter`), whose
  output is replaced by zeros in the RSH configuration.

PVT-PraNet keeps 733 of 734 tensors and SCOPE 751 of 759. The removed tensors hold 16,384
parameters (the adapter) and, for SCOPE, 8,512 more (the low-level branch). This is why the
paper, which counts the training form, reports 33.14 M and 33.15 M parameters (Table II) and
14,497 parameters for the unfolded SCOPE head, while the released checkpoints have 33.12 M and
33.13 M, with 5,985 head parameters. The released files are
`safetensors` with the model name, epoch, validation score and the SHA-256 of the research
checkpoint in their metadata.

## 5. Verification against the original experiment code

The package was checked on the machine that trained the models, with TF32 disabled and
deterministic cuDNN kernels, against the original code (PraNet modules, the Polyp-PVT
training script and the project's experiment helpers):

| Check | PVT-PraNet | SCOPE |
| --- | --- | --- |
| Strict load of the converted checkpoint | pass | pass |
| Max. absolute logit difference, `c0 … c3`, inputs 256/352/448 | 0.0 | 0.0 |
| Folded RSH vs. training form (max. abs. logit difference) | — | 0.0 |
| Internal validation score, recomputed | 0.9368028 (recorded 0.9368028) | 0.9360331 (recorded 0.9360345) |
| Test Dice, final output, 352/448: mean (largest per-dataset deviation from Table I) | 86.97 (0.005) | 87.11 (0.004) |
| Training images and masks vs. Polyp-PVT loader (max. abs. difference) | 0.0 | 0.0 |
| One multi-scale step (256, 352, 448 px) from identical weights, losses: original / package | 6.65010, 6.02561, 5.83260 / 6.65010, 6.02564, 5.83259 | 6.80477, 6.27002, 6.10946 / 6.80477, 6.26995, 6.10902 |

The SCOPE validation score differs from the recorded value in the sixth decimal because the
original run validated with cuDNN TF32 enabled; the original `test()` routine applied to
the original model gives the same 0.9360331 as this package when TF32 is disabled. In the
training-step check, the first loss is identical and the following ones differ by about
1e-5. Two runs of the *original* code from the same weights differ by the same amount
(5.83255 vs. 5.83281 after the third update; maximum parameter difference 4.2e-4), which
is the non-determinism of CUDA backward kernels (bilinear interpolation, pooling) rather than
a difference between the implementations.

## 6. Expected results

`tools/evaluate.py --check` compares a released checkpoint with Table I of the paper
(tolerance 0.01 points). Foreground Dice (%), final output `c3`, threshold 0.5:

| Model | Kvasir | CVC-ClinicDB | CVC-300 | CVC-ColonDB | ETIS-LaribPolypDB | Mean (352/448) | Mean (352 only) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PVT-PraNet | 92.83 | 91.44 | 89.82 | 81.03 | 79.73 | 86.97 | 86.55 |
| SCOPE | 92.66 | 93.25 | 89.80 | 80.82 | 79.00 | **87.11** | 87.01 |

## 7. Retraining

Retraining reproduces the recipe, not the exact weights. Shuffling order, stochastic depth
and non-deterministic CUDA kernels make individual runs differ; the selected epoch and the
test Dice of a retrained model will vary around the released values, and a single retrained
run should be compared with the released checkpoints with that variation in mind. Use the
released checkpoints to reproduce the reported numbers exactly.

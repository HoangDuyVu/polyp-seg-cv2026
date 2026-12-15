<div align="center">

# What Closes the Gap from PraNet to Polyp-PVT?<br>A Controlled Study of Coarse-to-Fine Polyp Segmentation

**Tung-Duong Le-Duc · Thanh-Nhan Nguyen · Duy-Vu Hoang**

University of Science, VNU-HCM, Ho Chi Minh City, Vietnam

[![arXiv](https://img.shields.io/badge/arXiv-2612.19805-b31b1b.svg)](https://arxiv.org/abs/2612.19805)
[![Project Page](https://img.shields.io/badge/Project-Page-1f6feb.svg)](https://hoangduyvu.github.io/polyp-seg-cv2026)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Models-ffc107.svg)](https://huggingface.co/tduongvn/scope-polyp)
[![Demo Video](https://img.shields.io/badge/YouTube-Demo-ff0000.svg?logo=youtube&logoColor=white)](https://www.youtube.com/watch?v=9UL7eeDJsC0)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg?logo=python&logoColor=white)](#installation)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-ee4c2c.svg?logo=pytorch&logoColor=white)](https://pytorch.org)

</div>

Official code and checkpoints of **PVT-PraNet** and **SCOPE**, the two final models of the paper.

## News

- **2026-12-12** — The paper is available on [arXiv](https://arxiv.org/abs/2612.19805).
- **2026-12** — Code, checkpoints, [project page](https://hoangduyvu.github.io/polyp-seg-cv2026) and [demo video](https://www.youtube.com/watch?v=9UL7eeDJsC0) released.

## Overview

Polyp-PVT outperforms PraNet by a wide margin on unseen colonoscopy datasets, but it changes
the encoder, the decoder and the training recipe at once. We retrain both models on one split,
score every checkpoint with one per-image evaluator, and change one factor at a time.

- **The gap is mostly the encoder.** Swapping Res2Net for PVTv2-B2 adds **+6.38** mean Dice;
  with a shared encoder, the Polyp-PVT decoder adds nothing over the PraNet decoder (−0.17).
- **Multi-scale training helps through scale diversity, not extra updates.** With the number of
  updates matched, three input scales add +1.11 points, while repeated updates add nothing.
- **Reverse attention is mainly a training signal.** It moves the final output by less than half
  a point at test time, but a model trained without it has a 1.47-point weaker coarse output.
- **SCOPE** replaces the linear coarse head with a lightweight *residual semantic head* (RSH). It
  matches the linear head overall (87.11% vs. 86.97%) and gives a stronger coarse output on the
  smallest polyps (+5.67 points on polyps covering at most 1% of the image).
- **Protocol sensitivity.** Run-to-run variation (0.95 points) and the choice of evaluator
  (5.9–11.4 points) are as large as most architectural differences.

<p align="center">
  <img src="assets/gap.png" width="720" alt="Decomposition of the PraNet to Polyp-PVT gap">
  <br>
  <em>Where the PraNet–Polyp-PVT gap comes from (Fig. 3 of the paper). Orange: architecture; blue: training.</em>
</p>

## Results

Foreground Dice (%) on the five standard test sets (Table I of the paper). Final output, two-scale
test (352/448 px, logits averaged), threshold 0.5; the mean is the unweighted mean over datasets.
Kvasir and CVC-ClinicDB are seen domains, the other three are unseen.

| Model | Kvasir | CVC-ClinicDB | CVC-300 | CVC-ColonDB | ETIS | Mean |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| PraNet (SS-20) | 88.43 | 87.45 | 87.97 | 67.79 | 61.71 | 78.67 |
| Polyp-PVT (released recipe, MS-100) | 91.73 | 93.03 | 89.26 | 78.18 | 79.18 | 86.27 |
| Polyper (released recipe; 512 px, threshold 0.3) | 86.77 | 86.28 | 85.02 | 70.49 | 65.57 | 78.83 |
| **PVT-PraNet** (MS-100) | **92.83** | 91.44 | **89.82** | **81.03** | **79.73** | 86.97 |
| **SCOPE** (MS-100) | 92.66 | **93.25** | 89.80 | 80.82 | 79.00 | **87.11** |

All baselines were retrained on the same split. This repository releases and reproduces the
last two rows.

<p align="center">
  <img src="assets/qualitative.png" width="900" alt="Qualitative comparison">
  <br>
  <em>Qualitative comparison (Fig. 4 of the paper). Green: true positive; red: false positive; blue: false negative. Numbers give per-image Dice (%).</em>
</p>

## Model zoo

Checkpoints are hosted on Hugging Face: [`tduongvn/scope-polyp`](https://huggingface.co/tduongvn/scope-polyp).

| Model | Coarse head | Params | Selected epoch | Internal val. | Mean Dice (352/448) | Mean Dice (352) | Weights |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| PVT-PraNet | linear 1×1 conv | 33.12 M | 94 | 0.9368 | 86.97 | 86.55 | [download](https://huggingface.co/tduongvn/scope-polyp/blob/main/pvt-pranet/model.safetensors) |
| SCOPE | RSH | 33.13 M | 47 | 0.9360 | 87.11 | 87.01 | [download](https://huggingface.co/tduongvn/scope-polyp/blob/main/scope/model.safetensors) |

<details>
<summary>Why the parameter counts differ slightly from Table II of the paper</summary>

The paper counts the training form of the network, which also holds an unused stride-4 encoder
adapter (16,384 parameters) and, for SCOPE, the inactive low-level branch of the head:
33.14 M for PVT-PraNet and 33.15 M for SCOPE, with 14,497 head parameters for SCOPE. The released
checkpoints omit these tensors, which affect no output: the SCOPE head has 5,985 parameters in
the released form and 4,609 after folding for inference.
</details>

## Installation

Python ≥ 3.10 and a CUDA GPU (evaluation also runs on CPU, slowly). Install PyTorch for your
CUDA version from <https://pytorch.org/get-started/locally>, then:

```bash
git clone https://github.com/HoangDuyVu/polyp-seg-cv2026.git
cd polyp-seg-cv2026
pip install -r requirements.txt
```

or with conda (PyTorch wheels for CUDA 12.8 included):

```bash
conda env create -f environment.yml
conda activate scope-polyp
```

The released runs used PyTorch 2.11.0 with CUDA 12.8 on an NVIDIA GeForce RTX 5060 (8 GB).

## Data preparation

Download the training and test sets released with [PraNet](https://github.com/DengPingFan/PraNet)
(section *Downloading necessary data*) and arrange them as follows:

```
data/
├── TrainDataset/{images,masks}                  # 1,450 images (Kvasir-SEG + CVC-ClinicDB)
└── TestDataset/
    ├── Kvasir/{images,masks}                    # 100
    ├── CVC-ClinicDB/{images,masks}              #  62
    ├── CVC-300/{images,masks}                   #  60
    ├── CVC-ColonDB/{images,masks}               # 380
    └── ETIS-LaribPolypDB/{images,masks}         # 196
```

Verify every file against the SHA-256 manifests in `splits/` and download the ImageNet PVTv2-B2
weights used to initialize the encoder:

```bash
python tools/prepare_data.py --data-root data --weights
```

`splits/development_v1.csv` splits the training pool at image level into 1,305 training and 145
internal validation images. The test sets are used only for the final evaluation.

## Quick start

```python
from scope_polyp import from_pretrained

model = from_pretrained("scope").eval().cuda()   # or "pvt-pranet"
c0, c1, c2, c3 = model(image)   # image: (N, 3, H, W), ImageNet-normalized, H and W multiples of 32
mask = c3 >= 0                  # c3 is the final prediction, c0 the coarse one
```

Predict masks for a folder of images:

```bash
python tools/predict.py --release scope --input path/to/images --out predictions
```

For deployment, the RSH can be replaced by its folded form (`model.head = model.head.fold()` in
eval mode), which gives identical logits with fewer parameters.

## Evaluation

Reproduce Table I from the released checkpoints:

```bash
python tools/evaluate.py --release pvt-pranet --data-root data --out results/pvt-pranet --check
python tools/evaluate.py --release scope      --data-root data --out results/scope      --check
```

`--release` downloads the checkpoint from Hugging Face; `--checkpoint` takes a local
`.safetensors` file or a `best.pt` written by training. The script writes per-image Dice/IoU and
a summary for the coarse (`c0`) and final (`c3`) outputs at 352, 352/448 and 256/352/448 px.
With `--check` it fails unless the result matches Table I of the paper within 0.01 points.

## Training

```bash
python tools/train.py configs/pvt_pranet_ms100.yaml --data-root data
python tools/train.py configs/scope_ms100.yaml      --data-root data
```

Both configurations follow the MS-100 recipe of the paper (Section IV-B and IV-C), taken from the
released Polyp-PVT code: batch 16 at 352 px without gradient accumulation, each batch presented at
256, 352 and 448 px with one AdamW update per size (lr 1e-4, weight decay 1e-4), structure loss on
all four outputs, element-wise gradient clamping at 0.5, no augmentation, 100 epochs, seed 42,
FP32 with TF32 disabled. The checkpoint with the best internal validation score is kept, and
training resumes from `last.pt` if interrupted.

Export a trained model to the release format and evaluate it:

```bash
python tools/export_checkpoint.py runs/scope_ms100/best.pt --model scope --out release/scope/model.safetensors
python tools/evaluate.py --checkpoint release/scope/model.safetensors --data-root data
```

Retraining reproduces the recipe, not the exact weights: shuffling, stochastic depth and
non-deterministic CUDA kernels make runs differ. The run behind the released SCOPE checkpoint
also differed from the protocol in seed, TF32 and number of epochs; the exact settings of both
released runs are recorded in [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

Model cost (parameters, GFLOPs and FPS) is measured with `python tools/benchmark.py --release scope`.

## Web demo

The interactive demo shown in the [demo video](https://www.youtube.com/watch?v=9UL7eeDJsC0)
lets you upload or pick a colonoscopy image, compare PraNet, Polyp-PVT, PVT-PraNet and SCOPE, and
step through the coarse-to-fine outputs `c0`–`c3`. Its source code (FastAPI backend and web
frontend in `demo/`) lives on the
[`feat/web-demo`](https://github.com/HoangDuyVu/polyp-seg-cv2026/tree/feat/web-demo) branch;
see `demo/README.md` there for setup:

```bash
git clone -b feat/web-demo https://github.com/HoangDuyVu/polyp-seg-cv2026.git polyp-seg-demo
```

## Reproducibility

```bash
python -m pytest
```

The unit tests cover output shapes, parameter counts, the exactness of the RSH folding, the
structure loss, the metric, the checkpoint conversion and the split manifests. On the training
machine the package was also compared with the original experiment code: identical logits for
both checkpoints (maximum absolute difference 0.0), identical training data, the recorded
validation scores and the reported test Dice. See [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

<details>
<summary>Repository structure</summary>

```
scope_polyp/            reproduction package
├── models/pvtv2.py     PVTv2-B2 encoder
├── models/decoder.py   RFB, parallel partial decoder, reverse attention (PraNet)
├── models/heads.py     linear head, RSH and its folded inference form
├── models/network.py   PVT-PraNet / SCOPE network
├── data.py             split, training / validation / test datasets
├── losses.py           structure loss
├── training.py         multi-scale training recipe
├── evaluation.py       test protocol and validation routine
└── checkpoints.py      release format, Hugging Face download, checkpoint conversion
configs/                training configurations (MS-100)
splits/                 development split and test manifest with the SHA-256 of every file
tools/                  data check, train, evaluate, export, predict, benchmark
tests/                  unit tests
docs/                   reproducibility notes
assets/                 figures used in this README
```
</details>

## Citation

If you find this work useful, please cite:

```bibtex
@article{leduc2026closes,
  title   = {What Closes the Gap from PraNet to Polyp-PVT? A Controlled Study of Coarse-to-Fine Polyp Segmentation},
  author  = {Le-Duc, Tung-Duong and Nguyen, Thanh-Nhan and Hoang, Duy-Vu},
  journal = {arXiv preprint arXiv:2612.19805},
  year    = {2026}
}
```

## Acknowledgements

This work builds on [PraNet](https://github.com/DengPingFan/PraNet) (Fan et al., MICCAI 2020),
[Polyp-PVT](https://github.com/DengPingFan/Polyp-PVT) (Dong et al., CAAI AIR 2023) and
[PVTv2](https://github.com/whai362/PVT) (Wang et al., CVMJ 2022). We thank the authors for
releasing their code and data. Adapted code and its licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License and intended use

The code and models are released for academic research and teaching. They are not medical devices
and must not be used for clinical decisions. The datasets are not redistributed and remain subject
to the terms of their providers.

## Contributing

`main` holds tested code only. Work on a feature branch, run `python -m pytest`, and open a pull
request. Data, checkpoints and training outputs are never committed (see `.gitignore`).

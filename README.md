# What Closes the Gap from PraNet to Polyp-PVT?

**A Controlled Study of Coarse-to-Fine Polyp Segmentation**

Tung-Duong Le-Duc, Thanh-Nhan Nguyen, Duy-Vu Hoang — University of Science, VNU-HCM, Ho Chi Minh City, Vietnam

[Project page](https://hoangduyvu.github.io/polyp-seg-cv2026) ·
[Checkpoints on Hugging Face](https://huggingface.co/tduongvn/scope-polyp) ·
[Demo video](https://www.youtube.com/watch?v=9UL7eeDJsC0) ·
[Web demo source](https://github.com/HoangDuyVu/polyp-seg-cv2026/tree/feat/web-demo)

Code of the paper for its two final models. This repository contains a self-contained, tested
implementation of these models, their training recipe and the evaluation protocol, so that
every number the paper reports for them can be reproduced from the released checkpoints:

* **PVT-PraNet** — PraNet with a PVTv2-B2 encoder and PraNet's linear coarse head.
* **SCOPE** — the same network with the *residual semantic head* (RSH) as coarse head.

The two models differ only in the head that produces the first prediction `c0`; encoder,
decoder, reverse-attention refinement, data, loss, optimizer and evaluation are identical.

## Results

Foreground Dice (%) on the five standard test sets (Table I of the paper). Final output `c3`, inputs resized to 352
and 448 px with the logits averaged, threshold 0.5; mean over images per dataset, *mean* is
the unweighted mean over datasets.

| Model | Kvasir | CVC-ClinicDB | CVC-300 | CVC-ColonDB | ETIS-LaribPolypDB | Mean (352/448) | Mean (352 only) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PVT-PraNet | 92.83 | 91.44 | 89.82 | 81.03 | 79.73 | 86.97 | 86.55 |
| SCOPE | 92.66 | 93.25 | 89.80 | 80.82 | 79.00 | **87.11** | 87.01 |

Released checkpoints (Hugging Face repository
[`tduongvn/scope-polyp`](https://huggingface.co/tduongvn/scope-polyp)):

| Model | Coarse head | Head parameters (released form) | Total parameters (released form) | Selected epoch | Internal validation |
| --- | --- | --- | --- | --- | --- |
| PVT-PraNet | linear 1×1 convolution | 97 | 33.12 M | 94 | 0.9368 |
| SCOPE | RSH | 5,985 (4,609 folded) | 33.13 M | 47 | 0.9360 |

Parameters are counted on the released checkpoints. Table II of the paper counts the training
form of the network, which also holds the unused stride-4 encoder adapter (16,384 parameters)
and, for SCOPE, the inactive low-level branch of the head (14,497 head parameters before
folding): 33.14 M for PVT-PraNet and 33.15 M for SCOPE. Neither part affects any output.

## Repository layout

```
scope_polyp/            reproduction package
  models/pvtv2.py       PVTv2-B2 encoder
  models/decoder.py     RFB, parallel partial decoder, reverse attention (PraNet)
  models/heads.py       linear head, RSH and its folded inference form
  models/network.py     PVT-PraNet / SCOPE network
  data.py               split, training / validation / test datasets
  losses.py             structure loss
  training.py           multi-scale training recipe
  evaluation.py         test protocol and validation routine
  checkpoints.py        release format, Hugging Face download, research-checkpoint conversion
configs/                training configurations of the released runs
splits/                 development split and test manifest with the SHA-256 of every file
tools/                  command-line entry points (data check, train, evaluate, export, predict, benchmark)
tests/                  unit tests
docs/                   reproducibility notes
```

## Installation

Python ≥ 3.10 and a CUDA GPU (evaluation also runs on CPU, slowly). Install PyTorch for your
CUDA version from <https://pytorch.org/get-started/locally>, then:

```bash
pip install -r requirements.txt
```

or, with conda (PyTorch wheels for CUDA 12.8 included):

```bash
conda env create -f environment.yml
conda activate scope-polyp
```

The released runs used PyTorch 2.11.0 (CUDA 12.8) on an NVIDIA GeForce RTX 5060 (8 GB).

## Data

Use the training and test sets released with PraNet
(<https://github.com/DengPingFan/PraNet>, section *Downloading necessary data*) and place them
as follows:

```
data/
  TrainDataset/{images,masks}                  1,450 images (Kvasir-SEG + CVC-ClinicDB)
  TestDataset/Kvasir/{images,masks}              100
  TestDataset/CVC-ClinicDB/{images,masks}         62
  TestDataset/CVC-300/{images,masks}              60
  TestDataset/CVC-ColonDB/{images,masks}         380
  TestDataset/ETIS-LaribPolypDB/{images,masks}   196
```

Check every file against the manifests and download the ImageNet PVTv2-B2 weights used to
initialize the encoder:

```bash
python tools/prepare_data.py --data-root data --weights
```

The training pool is split at image level by `splits/development_v1.csv` into 1,305 training
and 145 internal validation images. The test sets are used only for the final evaluation.

## Evaluation

```bash
python tools/evaluate.py --release pvt-pranet --data-root data --out results/pvt-pranet --check
python tools/evaluate.py --release scope      --data-root data --out results/scope      --check
```

`--release` downloads the checkpoint from the Hugging Face repository; `--checkpoint` takes a
local `.safetensors` file or a `best.pt` written by training. The script writes per-image
Dice/IoU and a summary for the coarse (`c0`) and final (`c3`) outputs at 352, 352/448 and
256/352/448 px. `--check` compares the result with the paper (tolerance 0.01 points) and
exits with an error otherwise; the reference values are those of Table I of the paper.

## Training

```bash
python tools/train.py configs/pvt_pranet_ms100.yaml --data-root data
python tools/train.py configs/scope_ms100.yaml      --data-root data
```

Both configurations follow the MS-100 recipe of the paper (Section IV-B and IV-C), taken from
the released Polyp-PVT code: batch 16 at 352 px without gradient accumulation, each batch
presented at 256, 352 and 448 px with one AdamW update per size (lr 1e-4, weight decay 1e-4),
structure loss on all four outputs, element-wise gradient clamping at 0.5, no augmentation,
100 epochs, seed 42, FP32 with TF32 disabled. After every epoch the model is scored on the
internal validation split and the best checkpoint is kept. Training resumes from `last.pt` if
interrupted. The run behind the released SCOPE checkpoint differed from this protocol in seed,
TF32 and number of epochs; see [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

Export a trained model to the release format and evaluate it:

```bash
python tools/export_checkpoint.py runs/scope_ms100/best.pt --model scope --out release/scope/model.safetensors
python tools/evaluate.py --checkpoint release/scope/model.safetensors --data-root data
```

Retraining reproduces the recipe, not the exact weights: shuffling, stochastic depth and
non-deterministic CUDA kernels make runs differ. The exact settings of the released runs are
documented in [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

## Inference and model cost

```bash
python tools/predict.py --release scope --input path/to/images --out predictions
python tools/benchmark.py --release scope
```

```python
from scope_polyp import from_pretrained

model = from_pretrained("scope").eval().cuda()
c0, c1, c2, c3 = model(image)   # image: (N, 3, H, W), ImageNet-normalized, H and W multiples of 32
mask = c3 >= 0
```

For deployment the RSH can be replaced by its folded form (`model.head = model.head.fold()`,
in eval mode), which gives identical logits with fewer parameters.

## Web demo

The interactive web demo shown in the [demo video](https://www.youtube.com/watch?v=9UL7eeDJsC0)
(upload or pick a colonoscopy image, compare PraNet, Polyp-PVT, PVT-PraNet and SCOPE, and step
through the coarse-to-fine outputs `c0` to `c3`) is not part of `main`. Its source code, a
FastAPI backend and a web frontend, is on the
[`feat/web-demo`](https://github.com/HoangDuyVu/polyp-seg-cv2026/tree/feat/web-demo) branch,
in the `demo/` folder; see `demo/README.md` there for setup and usage:

```bash
git clone -b feat/web-demo https://github.com/HoangDuyVu/polyp-seg-cv2026 polyp-seg-demo
```

## Verification

```bash
python -m pytest
```

The unit tests cover output shapes, parameter counts, the exactness of the RSH folding, the
structure loss against the released formulation, the metric, the checkpoint conversion and the
split manifests. On the training machine the package was also compared with the original
experiment code: identical logits for both checkpoints (maximum absolute difference 0.0),
identical training data, the recorded validation scores and the reported test Dice. Details
are in [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

## Citation

```bibtex
@misc{leduc2026closes,
  title        = {What Closes the Gap from PraNet to Polyp-PVT? A Controlled Study of Coarse-to-Fine Polyp Segmentation},
  author       = {Le-Duc, Tung-Duong and Nguyen, Thanh-Nhan and Hoang, Duy-Vu},
  year         = {2026},
  howpublished = {\url{https://github.com/HoangDuyVu/polyp-seg-cv2026}},
  note         = {Preprint}
}
```

## Contributing

`main` holds tested code only. Work on a feature branch, run `python -m pytest`, and open a
pull request. Data, checkpoints and training outputs are never committed (see `.gitignore`).

## Acknowledgements and licenses

This work builds on PraNet (Fan et al., MICCAI 2020), Polyp-PVT (Dong et al., CAAI AIR 2023)
and PVTv2 (Wang et al., CVMJ 2022). Adapted code and its licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The datasets are not redistributed. The
models are for research and teaching only and are not intended for clinical use.

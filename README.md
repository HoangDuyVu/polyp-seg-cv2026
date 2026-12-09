# Polyp Segmentation — PVT-PraNet and SCOPE

Code for the CS412 (Computer Vision, 2026) study of coarse-to-fine polyp segmentation in
colonoscopy images. This repository contains a self-contained, tested implementation of the
two models in the report, the training recipe and the evaluation protocol, so that every
number reported for these models can be reproduced from the released checkpoints:

* **PVT-PraNet** — PraNet with a PVTv2-B2 encoder and PraNet's linear coarse head.
* **SCOPE** — the same network with the *residual semantic head* (RSH) as coarse head.

The two models differ only in the head that produces the first prediction `c0`; encoder,
decoder, reverse-attention refinement, data, loss, optimizer and evaluation are identical.

## Results

Foreground Dice (%) on the five standard test sets. Final output `c3`, inputs resized to 352
and 448 px with the logits averaged, threshold 0.5; mean over images per dataset, *mean* is
the unweighted mean over datasets.

| Model | Kvasir | CVC-ClinicDB | CVC-300 | CVC-ColonDB | ETIS-LaribPolypDB | Mean (352/448) | Mean (352 only) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PVT-PraNet | 92.83 | 91.44 | 89.82 | 81.03 | 79.73 | 86.97 | 86.55 |
| SCOPE | 92.66 | 93.25 | 89.80 | 80.82 | 79.00 | **87.11** | 87.01 |

Released checkpoints (private Hugging Face repository
[`tduongvn/scope-polyp`](https://huggingface.co/tduongvn/scope-polyp)):

| Model | Coarse head | Head parameters | Total parameters | Selected epoch | Internal validation |
| --- | --- | --- | --- | --- | --- |
| PVT-PraNet | linear 1×1 convolution | 97 | 33.12 M | 94 / 100 | 0.9368 |
| SCOPE | RSH | 5,985 (4,609 folded) | 33.13 M | 47 / 99 | 0.9360 |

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
docs/                   reproducibility notes and GPU pilot measurements
demo/                   web demo (see demo/README.md)
```

## Installation

Python ≥ 3.10 and a CUDA GPU (evaluation also runs on CPU, slowly). Install PyTorch for your
CUDA version from <https://pytorch.org/get-started/locally>, then:

```bash
pip install -r requirements.txt
hf auth login        # access to the private Hugging Face repository
```

The released runs used PyTorch 2.11.0 (CUDA 12.8) on an NVIDIA GeForce RTX 5060 (8 GB).
The project's conda environment (`environment.yml`) also satisfies these requirements after
`pip install safetensors huggingface_hub`.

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
256/352/448 px. `--check` compares the result with the report (tolerance 0.01 points) and
exits with an error otherwise.

## Training

```bash
python tools/train.py configs/pvt_pranet_ms100.yaml --data-root data
python tools/train.py configs/scope_ms100.yaml      --data-root data
```

Recipe (MS-100, from the released Polyp-PVT code): batch 16 at 352 px, each batch presented at
256, 352 and 448 px with one AdamW update per size (lr 1e-4, weight decay 1e-4), structure loss
on all four outputs, element-wise gradient clamping at 0.5, no augmentation. After every epoch
the model is scored on the internal validation split and the best checkpoint is kept. Training
resumes from `last.pt` if interrupted.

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

## Team resources

* GPU server access: [HUONG_DAN_SERVER.md](HUONG_DAN_SERVER.md).
* Conda environment: `environment.yml`; GPU pilot measurements: [docs/gpu_pilot.md](docs/gpu_pilot.md).
* Branches: `main` holds working code only; work on a feature branch and open a pull request.
  Data, checkpoints and training logs are never committed (see `.gitignore`).

## Acknowledgements and licenses

This work builds on PraNet (Fan et al., MICCAI 2020), Polyp-PVT (Dong et al., CAAI AIR 2023)
and PVTv2 (Wang et al., CVMJ 2022). Adapted code and its licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The datasets are not redistributed. The
models are for research and teaching only and are not intended for clinical use.

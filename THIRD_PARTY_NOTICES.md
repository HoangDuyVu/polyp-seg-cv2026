# Third-party notices

The reproduction package (`scope_polyp/`) contains code adapted from the following projects.

| Component | Source | License | Files |
| --- | --- | --- | --- |
| PVTv2 encoder | W. Wang et al., *PVT v2: Improved Baselines with Pyramid Vision Transformer*, CVMJ 2022 — <https://github.com/whai362/PVT> | Apache License 2.0 | `scope_polyp/models/pvtv2.py` |
| PraNet decoder (RFB, parallel partial decoder, reverse attention), structure loss | D.-P. Fan et al., *PraNet: Parallel Reverse Attention Network for Polyp Segmentation*, MICCAI 2020 — <https://github.com/DengPingFan/PraNet> | No license file in the upstream repository | `scope_polyp/models/decoder.py`, `scope_polyp/losses.py` |
| Training recipe, data loader behaviour and validation routine | B. Dong et al., *Polyp-PVT: Polyp Segmentation with Pyramid Vision Transformers*, CAAI AIR 2023 — <https://github.com/DengPingFan/Polyp-PVT> | No license file in the upstream repository | `scope_polyp/training.py`, `scope_polyp/data.py`, `scope_polyp/evaluation.py` |

Changes to the PVTv2 code are listed in the module docstring of `scope_polyp/models/pvtv2.py`.
The ImageNet-1k PVTv2-B2 weights (`pvt_v2_b2.pth`) are the official release of the PVT
authors (Apache License 2.0). The copy in the project's Hugging Face repository is the file
used for all reported runs; it has the same size as the release asset `v2/pvt_v2_b2.pth`
(101,501,299 bytes), and its SHA-256 is checked by `tools/prepare_data.py`.

The datasets (Kvasir-SEG, CVC-ClinicDB, CVC-ColonDB, ETIS-LaribPolypDB, CVC-300/EndoScene)
are not redistributed. They are subject to the terms of their respective providers.

Because the PraNet and Polyp-PVT repositories do not state a license, the adapted code is
used here for academic, non-commercial research only, with attribution to the original
authors.

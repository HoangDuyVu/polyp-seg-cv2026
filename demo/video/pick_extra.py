"""Pick extra test images for the tutorial's "test more images" step.

Random with a fixed seed (no cherry-picking): one image from each of the five test sets, plus one more from
the whole pool. Images already used in the demo (12 samples + kvasir_test.png) are excluded.
Copies image + ground-truth mask to shots/tutorial/extra/ and writes extra.json.

Run: python demo/video/pick_extra.py  [team_root, default C:/Users/Duong/pranet-reproduction]
"""
from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEAM = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/Users/Duong/pranet-reproduction")
TEST = TEAM / "dataset" / "TestDataset"
OUT = HERE / "shots" / "tutorial" / "extra"
SEED = 2026
DATASETS = [("Kvasir", "Kvasir", "seen"), ("CVC-ClinicDB", "ClinicDB", "seen"), ("CVC-300", "CVC-300", "unseen"),
            ("CVC-ColonDB", "ColonDB", "unseen"), ("ETIS-LaribPolypDB", "ETIS", "unseen")]


def main():
    manifest = json.loads((HERE.parent / "samples" / "manifest.json").read_text(encoding="utf-8"))
    used = {(m["source"]["dataset_folder"], m["source"]["file"]) for m in manifest}
    used.add(("Kvasir", "cju84hibuktj80871u519o71q.png"))  # kvasir_test.png in the upload step
    rng = random.Random(SEED)
    pool = {folder: sorted(p.name for p in (TEST / folder / "images").iterdir() if (folder, p.name) not in used)
            for folder, _, _ in DATASETS}
    picks = [(folder, rng.choice(pool[folder])) for folder, _, _ in DATASETS]
    rest = [(f, n) for f, names in pool.items() for n in names if (f, n) not in picks]
    picks.append(rng.choice(rest))
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    meta = {folder: (short, domain) for folder, short, domain in DATASETS}
    items = []
    for i, (folder, name) in enumerate(picks, 1):
        short, domain = meta[folder]
        stem = f"{i:02d}_{short.lower().replace('-', '')}_{Path(name).stem}"
        shutil.copy(TEST / folder / "images" / name, OUT / f"{stem}.png")
        shutil.copy(TEST / folder / "masks" / name, OUT / f"{stem}_mask.png")
        items.append(dict(file=f"{stem}.png", mask=f"{stem}_mask.png", dataset=short, domain=domain,
                          source=f"{folder}/{name}"))
        print(i, folder, name)
    (OUT / "extra.json").write_text(json.dumps(items, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

import csv
from collections import Counter

from scope_polyp.data import DEFAULT_SPLIT, REPO_ROOT, TEST_SETS


def test_development_split():
    with open(DEFAULT_SPLIT, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert Counter(r["split"] for r in rows) == {"train": 1305, "val": 145}
    assert Counter((r["dataset"], r["split"]) for r in rows) == {
        ("Kvasir", "train"): 810, ("Kvasir", "val"): 90,
        ("CVC-ClinicDB", "train"): 495, ("CVC-ClinicDB", "val"): 55}
    assert len({r["image"] for r in rows}) == 1450


def test_test_manifest():
    with open(REPO_ROOT / "splits" / "test_v1.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert dict(Counter(r["dataset"] for r in rows)) == TEST_SETS

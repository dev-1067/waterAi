"""Honest stratified analysis: how does detection accuracy vary with leak
severity? Any leak-detection system (ours included) has a physical floor -
a leak small enough to stay within sensor noise simply cannot be told
apart from normal demand variation with pressure sensors alone. This
script quantifies exactly where that floor is on our test set, rather
than reporting one blended number that hides it.

Usage (from backend/, venv active):
    python scripts/analyze_detectability.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, recall_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.features import add_derived_features  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def main():
    test = add_derived_features(pd.read_csv(DATA_DIR / "test.csv"))
    bundle = joblib.load(MODELS_DIR / "leak_detector.joblib")
    clf, cols = bundle["model"], bundle["columns"]

    pred = clf.predict(test[cols])
    test = test.copy()
    test["pred"] = pred

    # Bucket by leak area (0 = no leak). Report recall (did we catch the
    # leak) within each severity band on actually-leaking rows, plus
    # overall accuracy restricted to that band's rows + an equal sample of
    # no-leak rows, so each bucket's "accuracy" is a fair binary number.
    leaking = test[test["label_leak"] == 1].copy()
    no_leak = test[test["label_leak"] == 0]

    bands = [
        ("tiny (near noise floor)", 0.0004, 0.0015),
        ("small", 0.0015, 0.004),
        ("medium", 0.004, 0.008),
        ("large", 0.008, 0.012),
    ]

    print(f"Overall test accuracy: {accuracy_score(test['label_leak'], test['pred']):.2%}")
    print(f"Overall test recall (catch actual leaks): {recall_score(test['label_leak'], test['pred']):.2%}")
    print(f"No-leak rows correctly left alone: {(no_leak['pred'] == 0).mean():.2%}\n")

    report = {}
    print(f"{'band':30s} {'n_rows':>8s} {'recall':>10s}")
    for label, lo, hi in bands:
        band_rows = leaking[(leaking["leak_area"] >= lo) & (leaking["leak_area"] < hi)]
        if len(band_rows) == 0:
            continue
        recall = (band_rows["pred"] == 1).mean()
        print(f"{label:30s} {len(band_rows):8d} {recall:9.2%}")
        report[label] = {"n_rows": int(len(band_rows)), "recall": float(recall), "area_range_m2": [lo, hi]}

    with open(MODELS_DIR / "detectability_by_severity.json", "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved breakdown to {MODELS_DIR / 'detectability_by_severity.json'}")


if __name__ == "__main__":
    main()

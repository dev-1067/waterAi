"""Generates the labelled leak detection + localization dataset.

Usage (from backend/, with the venv active):
    python scripts/generate_dataset.py --scenarios 10000 --workers 4

Writes three CSVs to backend/data/: train.csv, val.csv, test.csv (70/15/15
split by scenario, not by row, so every row from one simulated day stays in
the same split - otherwise the model could "cheat" by seeing two rows from
the same leak event split across train and test).

Also writes held-out generalization sets to backend/data/generalization/:
  - unseen_leak_sizes.csv : leak areas sampled from a size range the main
    training set never sees, to check the model isn't just memorising the
    training size distribution.
  - extra_noise.csv       : same scenarios as a fresh sample, but with 3x
    the normal sensor noise, to check robustness to a noisier deployment.
  - sensor_failure.csv    : one randomly chosen sensor's readings replaced
    with NaN -> 0 (a dead/offline logger), to check the model degrades
    gracefully rather than breaking.
"""
from __future__ import annotations

import argparse
import multiprocessing as mp
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.scenario_gen import (
    LEAK_AREA_RANGE,
    NetworkContext,
    PRESSURE_NOISE_STD,
    extract_feature_rows,
    simulate_scenario,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

_ctx: NetworkContext | None = None
_baseline_cache: dict | None = None


def _worker_init():
    global _ctx, _baseline_cache
    _ctx = NetworkContext.build()
    _baseline_cache = {}


def _get_baseline(rng: random.Random):
    """Baseline (no-leak, demand_multiplier=1.0) is identical for every
    scenario, so each worker process computes it exactly once and reuses
    it - this alone halves the simulation work."""
    if "pressure" not in (_baseline_cache or {}):
        b = simulate_scenario(_ctx, None, 0.0, 0.0, rng, demand_multiplier=1.0)
        _baseline_cache["pressure"] = b.sensor_pressure
        _baseline_cache["flow"] = b.master_flow
    return _baseline_cache["pressure"], _baseline_cache["flow"]


def _run_one(args) -> list[dict]:
    scenario_id, seed, leak_prob, area_range, noise_mult, kill_sensor = args
    rng = random.Random(seed)
    baseline_p, baseline_f = _get_baseline(rng)

    has_leak = rng.random() < leak_prob
    if has_leak:
        leak_junction = rng.choice(_ctx.wn_template.junction_name_list)
        leak_area = rng.uniform(*area_range)
        start_hour = rng.uniform(0, 18)
        demand_mult = rng.uniform(0.85, 1.15)
    else:
        leak_junction = None
        leak_area = 0.0
        start_hour = 0.0
        demand_mult = rng.uniform(0.85, 1.15)

    scenario = simulate_scenario(_ctx, leak_junction, leak_area, start_hour, rng, demand_multiplier=demand_mult)

    noise_scale = PRESSURE_NOISE_STD * noise_mult
    import app.scenario_gen as sg

    old_std = sg.PRESSURE_NOISE_STD
    sg.PRESSURE_NOISE_STD = noise_scale
    try:
        rows = extract_feature_rows(scenario, baseline_p, baseline_f, rng, scenario_id)
    finally:
        sg.PRESSURE_NOISE_STD = old_std

    if kill_sensor is not None:
        for row in rows:
            row[f"res_p_{kill_sensor}"] = 0.0
            row[f"obs_p_{kill_sensor}"] = 0.0

    return rows


def generate(n_scenarios: int, workers: int, leak_prob: float, area_range, noise_mult=1.0, kill_sensor=None, seed_offset=0):
    jobs = [
        (i, seed_offset * 10_000_000 + i, leak_prob, area_range, noise_mult, kill_sensor)
        for i in range(n_scenarios)
    ]
    t0 = time.time()
    with mp.Pool(workers, initializer=_worker_init) as pool:
        results = pool.map(_run_one, jobs, chunksize=max(1, n_scenarios // (workers * 8)))
    elapsed = time.time() - t0
    rows = [r for scenario_rows in results for r in scenario_rows]
    print(f"  {n_scenarios} scenarios -> {len(rows)} rows in {elapsed:.1f}s ({elapsed / n_scenarios * 1000:.0f} ms/scenario)")
    return pd.DataFrame(rows)


def split_by_scenario(df: pd.DataFrame, train_frac=0.70, val_frac=0.15, seed=0):
    scenario_ids = df["scenario_id"].unique()
    rng = np.random.RandomState(seed)
    rng.shuffle(scenario_ids)
    n = len(scenario_ids)
    n_train = int(n * train_frac)
    n_val = int(n * val_frac)
    train_ids = set(scenario_ids[:n_train])
    val_ids = set(scenario_ids[n_train : n_train + n_val])
    test_ids = set(scenario_ids[n_train + n_val :])
    train = df[df["scenario_id"].isin(train_ids)].reset_index(drop=True)
    val = df[df["scenario_id"].isin(val_ids)].reset_index(drop=True)
    test = df[df["scenario_id"].isin(test_ids)].reset_index(drop=True)
    return train, val, test


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenarios", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--leak-prob", type=float, default=0.65)
    parser.add_argument("--gen-scenarios", type=int, default=400, help="scenarios per generalization set")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "generalization").mkdir(exist_ok=True)

    print(f"Generating {args.scenarios} main scenarios with {args.workers} workers...")
    df = generate(args.scenarios, args.workers, args.leak_prob, LEAK_AREA_RANGE, seed_offset=1)

    train, val, test = split_by_scenario(df)
    train.to_csv(DATA_DIR / "train.csv", index=False)
    val.to_csv(DATA_DIR / "val.csv", index=False)
    test.to_csv(DATA_DIR / "test.csv", index=False)
    print(f"  train={len(train)} rows / val={len(val)} rows / test={len(test)} rows")
    print(f"  leak rate: train={train['label_leak'].mean():.2%} val={val['label_leak'].mean():.2%} test={test['label_leak'].mean():.2%}")

    print(f"\nGenerating held-out generalization sets ({args.gen_scenarios} scenarios each)...")

    print("unseen_leak_sizes (areas outside training range)...")
    unseen_range = (LEAK_AREA_RANGE[1] * 1.3, LEAK_AREA_RANGE[1] * 2.2)
    df_unseen = generate(args.gen_scenarios, args.workers, 0.85, unseen_range, seed_offset=2)
    df_unseen.to_csv(DATA_DIR / "generalization" / "unseen_leak_sizes.csv", index=False)

    print("extra_noise (3x normal sensor noise)...")
    df_noise = generate(args.gen_scenarios, args.workers, 0.65, LEAK_AREA_RANGE, noise_mult=3.0, seed_offset=3)
    df_noise.to_csv(DATA_DIR / "generalization" / "extra_noise.csv", index=False)

    print("sensor_failure (one sensor dead)...")
    df_fail = generate(args.gen_scenarios, args.workers, 0.65, LEAK_AREA_RANGE, kill_sensor=3, seed_offset=4)
    df_fail.to_csv(DATA_DIR / "generalization" / "sensor_failure.csv", index=False)

    print("\nDone. All CSVs written to", DATA_DIR)


if __name__ == "__main__":
    main()

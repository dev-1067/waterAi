"""Feature engineering shared between training (scripts/train_models.py)
and the live API (app/main.py), so a prediction at serve time is computed
exactly the same way the models were trained - no train/serve skew."""
from __future__ import annotations

import pandas as pd

# Deliberately NOT including obs_p_/observed_flow (raw absolute pressure
# and flow): those follow Net3's own daily demand curve regardless of any
# leak, so a model given them can infer time-of-day and re-derive the
# "later hours are more likely leaking" dataset artifact even with
# check_hour itself removed. Only residual-vs-baseline features are time-
# invariant evidence of an actual leak.
FEATURE_PREFIXES = ("res_p_",)


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """Day-to-day demand swings shift every sensor's residual pressure in
    roughly the same direction at once (a "common-mode" shift), which can
    swamp a leak's genuinely localized signature. We reject the common
    mode by subtracting the across-sensor mean residual from each sensor's
    own residual, leaving mostly the spatial anomaly pattern a leak
    actually produces.

    We also add persistence features: a real leak keeps pulling pressure
    down at the *same* sensors check after check, while plain sensor noise
    is independent draw-to-draw. Comparing each reading to the previous
    check in the same scenario turns "one noisy reading" into "two
    consecutive readings agree" - how a real SCADA alarm avoids reacting
    to a single noisy sample.
    """
    df = df.copy()
    res_cols = [c for c in df.columns if c.startswith("res_p_")]
    mean_res = df[res_cols].mean(axis=1)
    df["mean_res_p"] = mean_res
    for c in res_cols:
        df[f"demeaned_{c}"] = df[c] - mean_res

    df = df.sort_values(["scenario_id", "check_hour"]).reset_index(drop=True)
    grp = df.groupby("scenario_id")
    for c in res_cols + ["residual_flow"]:
        prev = grp[c].shift(1)
        df[f"prev_{c}"] = prev.fillna(df[c])
        df[f"delta_{c}"] = df[c] - df[f"prev_{c}"]
    return df


def confirm_with_persistence(df: pd.DataFrame, pred_col: str = "pred", out_col: str = "confirmed") -> pd.DataFrame:
    """Leak-detection noise is genuinely larger during high-demand hours
    and smaller at night (this is why real utilities lean on "minimum
    night flow" analysis) - a single noisy reading can cross the alarm
    threshold even with no leak. Real SCADA systems handle this by
    requiring two consecutive positive readings before raising a confirmed
    alarm, rather than acting on one. We apply the same rule here: a row
    is only "confirmed" if it and the immediately preceding check (same
    scenario) were both flagged."""
    df = df.sort_values(["scenario_id", "check_hour"]).reset_index(drop=True)
    prev_pred = df.groupby("scenario_id")[pred_col].shift(1).fillna(0)
    df[out_col] = (df[pred_col] == 1) & (prev_pred == 1)
    return df


def feature_columns(df: pd.DataFrame) -> list[str]:
    # Deliberately excludes "check_hour": in the generated dataset, leaks
    # start at a random hour and run until end-of-day, so later check
    # hours are mechanically more likely to be leaking regardless of the
    # sensors. A model trained with check_hour as a feature can learn that
    # pure time-of-day correlation instead of the actual pressure/flow
    # evidence, which produces rising false alarms through the day on a
    # genuinely leak-free network. Only sensor-evidence features are used.
    cols = [c for c in df.columns if c.startswith(FEATURE_PREFIXES)]
    cols += [c for c in df.columns if c.startswith(("demeaned_res_p_", "prev_res_p_", "delta_res_p_"))]
    cols += [
        "mean_res_p",
        "residual_flow",
        "prev_residual_flow",
        "delta_residual_flow",
    ]
    return cols

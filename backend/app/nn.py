"""NumPy inference for the network trained in scripts/train.py (no PyTorch at runtime)."""
from __future__ import annotations

import numpy as np


def _gelu(x):
    return 0.5 * x * (1.0 + np.tanh(np.sqrt(2.0 / np.pi) * (x + 0.044715 * x ** 3)))


def _softmax(x):
    e = np.exp(x - x.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


class Net:
    def __init__(self, path) -> None:
        self.w = {k: v for k, v in np.load(path).items()}

    def __call__(self, x: np.ndarray):
        w = self.w
        h = (x - w["mean"]) / w["std"]
        for i in range(3):
            h = h @ w[f"w{i}"].T + w[f"b{i}"]
            mu = h.mean(-1, keepdims=True)
            sd = np.sqrt(((h - mu) ** 2).mean(-1, keepdims=True) + 1e-5)
            h = _gelu((h - mu) / sd * w[f"g{i}"] + w[f"o{i}"])
        leak = 1.0 / (1.0 + np.exp(-(h @ w["det_w"].T + w["det_b"])[..., 0]))
        zone = _softmax(h @ w["zone_w"].T + w["zone_b"])
        junc = _softmax(h @ w["junc_w"].T + w["junc_b"])
        return leak, zone, junc

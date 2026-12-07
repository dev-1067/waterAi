"""NumPy inference for the network trained in scripts/train.py (no PyTorch at runtime).

A two-layer GRU reads the day's checks in order, so evidence builds up over time. It is
strictly causal: the answer for a check never depends on a later one.
"""
from __future__ import annotations

import numpy as np

LAYERS = 2


def _gelu(x):
    return 0.5 * x * (1.0 + np.tanh(np.sqrt(2.0 / np.pi) * (x + 0.044715 * x ** 3)))


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _softmax(x):
    e = np.exp(x - x.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


def _norm(h, gain, offset):
    mu = h.mean(-1, keepdims=True)
    sd = np.sqrt(((h - mu) ** 2).mean(-1, keepdims=True) + 1e-5)
    return (h - mu) / sd * gain + offset


class Net:
    def __init__(self, path) -> None:
        self.w = {k: v for k, v in np.load(path).items()}

    def _gru(self, x: np.ndarray, layer: int) -> np.ndarray:
        """x [days, checks, width] -> hidden state after every check (same shape)."""
        w = self.w
        wi, wh = w[f"gru_wi{layer}"], w[f"gru_wh{layer}"]
        inputs = x @ wi.T + w[f"gru_bi{layer}"]
        h = np.zeros(x.shape[:1] + (wh.shape[1],), np.float32)
        out = np.empty_like(x)
        for t in range(x.shape[1]):
            ir, iz, i_new = np.split(inputs[:, t], 3, axis=-1)
            hr, hz, h_new = np.split(h @ wh.T + w[f"gru_bh{layer}"], 3, axis=-1)
            r, z = _sigmoid(ir + hr), _sigmoid(iz + hz)
            h = (1 - z) * np.tanh(i_new + r * h_new) + z * h
            out[:, t] = h
        return out

    def __call__(self, x: np.ndarray):
        """x [checks, features] or [days, checks, features] -> leak, zone and junction scores per check."""
        w = self.w
        single = x.ndim == 2
        x = ((x[None] if single else x) - w["mean"]) / w["std"]
        a = _gelu(_norm(x @ w["in_w"].T + w["in_b"], w["in_g"], w["in_o"])).astype(np.float32)
        h = a
        for layer in range(LAYERS):
            h = self._gru(h, layer)
        h = np.concatenate([a, h], axis=-1)
        h = _gelu(_norm(h @ w["mix_w"].T + w["mix_b"], w["mix_g"], w["mix_o"]))
        leak = _sigmoid(h @ w["det_w"].T + w["det_b"])[..., 0]
        zone = _softmax(h @ w["zone_w"].T + w["zone_b"])
        junc = _softmax(h @ w["junc_w"].T + w["junc_b"])
        return (leak[0], zone[0], junc[0]) if single else (leak, zone, junc)

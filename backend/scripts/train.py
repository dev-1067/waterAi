"""Train the multi-task network (leak? which zone? which junction?) per sensor layout.

    python scripts/train.py                 # all layouts, comparison table
    python scripts/train.py --layouts P20+DMA --epochs 40

Needs PyTorch (GPU optional). Splits are by simulated day, so no day appears in two splits.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

# Optional: borrow wntr/networkx from another environment when the PyTorch one lacks them.
if os.environ.get("EXTRA_SITE"):
    sys.path.append(os.environ["EXTRA_SITE"])

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.features import LAYOUTS, Layout  # noqa: E402
from app.hydraulics import CHECK_HOURS, Net  # noqa: E402
from app.nn import Net as NumpyNet  # noqa: E402

DEV = "cuda" if torch.cuda.is_available() else "cpu"
SEVERITY = [("tiny", 0.0002, 0.0015), ("small", 0.0015, 0.004), ("medium", 0.004, 0.008), ("large", 0.008, 0.0121)]


class Model(nn.Module):
    """Encoder -> 2-layer GRU over the day's checks -> three answers per check (mirrored in app/nn.py)."""

    def __init__(self, n_in, n_junc, width=192):
        super().__init__()
        self.inp, self.in_ln = nn.Linear(n_in, width), nn.LayerNorm(width)
        self.gru = nn.GRU(width, width, 2, batch_first=True, dropout=0.15)
        self.mix, self.mix_ln = nn.Linear(2 * width, width), nn.LayerNorm(width)
        self.det, self.zone, self.junc = nn.Linear(width, 1), nn.Linear(width, 10), nn.Linear(width, n_junc)
        self.drop = nn.Dropout(0.15)

    def forward(self, x):                       # [days, checks, features]
        a = F.gelu(self.in_ln(self.inp(x)), approximate="tanh")
        h, _ = self.gru(self.drop(a))
        h = self.drop(F.gelu(self.mix_ln(self.mix(torch.cat([a, h], -1))), approximate="tanh"))
        return self.det(h)[..., 0], self.zone(h), self.junc(h)


def labels(d, net):
    n, c = len(d["day"]), len(CHECK_HOURS)
    hours = np.array(CHECK_HOURS)[None]
    active = (d["leak"][:, None] >= 0) & (d["start"][:, None] <= hours)
    junc = np.where(active, d["leak"][:, None], -1)
    zone = np.where(active, net.zone_of[np.maximum(d["leak"], 0)][:, None], -1)
    area = np.where(active, d["area"][:, None], 0.0)
    return active.astype(np.float32).reshape(n * c), zone.reshape(-1), junc.reshape(-1), area.reshape(-1)


def confirmed(flags):
    """Operating rule: alarm only after two abnormal checks in a row. flags [days, checks]."""
    out = flags.copy()
    out[:, 0] = False
    out[:, 1:] &= flags[:, :-1]
    return out


def score(prob, zone_p, junc_p, y, zone, junc, area, thr):
    c = len(CHECK_HOURS)
    flag = prob >= thr
    conf = confirmed(flag.reshape(-1, c)).reshape(-1)
    leak = y == 1

    def binary(pred):
        tp, fp = (pred & leak).sum(), (pred & ~leak).sum()
        fn = (~pred & leak).sum()
        prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
        return {"accuracy": float((pred == leak).mean()), "precision": float(prec), "recall": float(rec),
                "f1": float(2 * prec * rec / max(prec + rec, 1e-9))}

    z, j = zone_p[leak], junc_p[leak]
    zr = np.argsort(-z, 1)
    jr = np.argsort(-j, 1)
    leak_days = leak.reshape(-1, c).any(1)
    caught = (conf & leak).reshape(-1, c).any(1)
    clean = ~leak.reshape(-1, c).any(1)
    return {
        "single_check": binary(flag),
        "confirmed": binary(conf),
        "events_caught": float(caught[leak_days].mean()),
        "false_alarm_days": float(conf.reshape(-1, c).any(1)[clean].mean()),
        "zone_top1": float((zr[:, 0] == zone[leak]).mean()),
        "zone_top2": float((zr[:, :2] == zone[leak][:, None]).any(1).mean()),
        "junction_top1": float((jr[:, 0] == junc[leak]).mean()),
        "junction_top5": float((jr[:, :5] == junc[leak][:, None]).any(1).mean()),
        "recall_by_size": {n: float(flag[leak & (area >= lo) & (area < hi)].mean()) for n, lo, hi in SEVERITY},
        "n_checks": int(len(y)),
    }


def run(name, d, net, epochs, save):
    t0 = time.time()
    lay = Layout(net, name)
    rng = np.random.default_rng(7)
    p, q = lay.observe(d["P"], d["Q"], rng)
    X = lay.features(p, q, d["base_p"], d["base_q"])
    n, c, f = X.shape
    y, zone, junc, area = labels(d, net)
    order = np.random.default_rng(0).permutation(n)
    parts = {"train": order[: int(.70 * n)], "val": order[int(.70 * n): int(.85 * n)], "test": order[int(.85 * n):]}
    parts["val"], parts["test"] = np.sort(parts["val"]), np.sort(parts["test"])
    rows = {k: (v[:, None] * c + np.arange(c)).reshape(-1) for k, v in parts.items()}
    tr = parts["train"]
    mean = X[tr].reshape(-1, f).mean(0)
    std = X[tr].reshape(-1, f).std(0) + 1e-6

    torch.manual_seed(0)
    model = Model(f, len(net.junctions)).to(DEV)
    Xt = torch.from_numpy((X - mean) / std).to(DEV)
    yt = torch.from_numpy(y.reshape(n, c)).to(DEV)
    zt = torch.from_numpy(zone.reshape(n, c)).long().to(DEV)
    jt = torch.from_numpy(junc.reshape(n, c)).long().to(DEV)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=0.05)
    batch = min(512, max(32, len(tr) // 8))
    steps = len(tr) // batch
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=epochs * steps, pct_start=0.1)
    trt = torch.from_numpy(tr).to(DEV)

    def predict(days):
        """Flat per-check scores for the given days, in day order."""
        model.eval()
        out = [[], [], []]
        with torch.no_grad():
            for k in range(0, len(days), 2000):
                d_, z_, j_ = model(Xt[torch.from_numpy(days[k:k + 2000]).to(DEV)])
                for o, v_ in zip(out, (torch.sigmoid(d_), z_.softmax(-1), j_.softmax(-1))):
                    o.append(v_.cpu().numpy())
        pr, zp, jp = (np.concatenate(o) for o in out)
        return pr.reshape(-1), zp.reshape(-1, zp.shape[-1]), jp.reshape(-1, jp.shape[-1])

    history, best, best_state = [], -1, None
    v = rows["val"]
    for ep in range(1, epochs + 1):
        model.train()
        perm = trt[torch.randperm(len(trt), device=DEV)]
        total = 0.0
        for s in range(steps):
            i = perm[s * batch:(s + 1) * batch]
            x = Xt[i]
            dl, zl, jl = model(x + 0.03 * torch.randn_like(x))
            leak = zt[i] >= 0
            loss = F.binary_cross_entropy_with_logits(dl, yt[i])
            loss = loss + F.cross_entropy(zl[leak], zt[i][leak]) + 0.4 * F.cross_entropy(jl[leak], jt[i][leak])
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
            sch.step()
            total += loss.item()
        pr, zp, jp = predict(parts["val"])
        lk = y[v] == 1
        acc = float(((pr >= .5) == lk).mean())
        zacc = float((zp[lk].argmax(1) == zone[v][lk]).mean())
        history.append({"epoch": ep, "loss": round(total / steps, 4), "val_detect": round(acc, 4), "val_zone": round(zacc, 4)})
        if acc + zacc > best:
            best, best_state = acc + zacc, {k: t.detach().clone() for k, t in model.state_dict().items()}
        if ep % 4 == 0 or ep == 1:
            print(f"  [{name}] epoch {ep:3d} loss {history[-1]['loss']:.3f} val detect {acc:.4f} zone {zacc:.4f}", flush=True)
    model.load_state_dict(best_state)

    # threshold chosen on validation only
    pr, _, _ = predict(parts["val"])
    thr = float(max(np.linspace(.2, .8, 61), key=lambda t: ((pr >= t) == (y[v] == 1)).mean()))
    t = rows["test"]
    pr, zp, jp = predict(parts["test"])
    test = score(pr, zp, jp, y[t], zone[t], junc[t], area[t], thr)
    result = {"model": "A recurrent network (GRU) that remembers earlier readings.", "layout": name, "pressure_loggers": len(lay.sensors), "flow_meters": len(lay.meters),
              "features": f, "epochs": epochs, "threshold": thr, "days": int(n),
              "train_days": len(parts["train"]), "test_days": len(parts["test"]), "test": test}
    print(f"  [{name}] TEST detect {test['single_check']['accuracy']:.4f} zone {test['zone_top1']:.4f} "
          f"top2 {test['zone_top2']:.4f} junction5 {test['junction_top5']:.4f} ({time.time() - t0:.0f}s)", flush=True)

    if save:
        sd = {k: v.cpu().numpy() for k, v in model.state_dict().items()}
        out = {"mean": mean, "std": std}
        for ours, theirs in (("in", "inp"), ("mix", "mix")):
            out[f"{ours}_w"], out[f"{ours}_b"] = sd[f"{theirs}.weight"], sd[f"{theirs}.bias"]
            out[f"{ours}_g"], out[f"{ours}_o"] = sd[f"{ours}_ln.weight"], sd[f"{ours}_ln.bias"]
        for i in range(2):
            out[f"gru_wi{i}"], out[f"gru_wh{i}"] = sd[f"gru.weight_ih_l{i}"], sd[f"gru.weight_hh_l{i}"]
            out[f"gru_bi{i}"], out[f"gru_bh{i}"] = sd[f"gru.bias_ih_l{i}"], sd[f"gru.bias_hh_l{i}"]
        for h in ("det", "zone", "junc"):
            out[f"{h}_w"], out[f"{h}_b"] = sd[f"{h}.weight"], sd[f"{h}.bias"]
        path = ROOT / "models" / f"{name.replace('+', '_')}.npz"
        np.savez_compressed(path, **out)
        # NumPy inference must match PyTorch before we ship it.
        a = NumpyNet(path)(X[parts["test"][:200]])
        m = 200 * c
        assert np.abs(a[0].reshape(-1) - pr[:m]).max() < 1e-3 and np.abs(a[1].reshape(m, -1) - zp[:m]).max() < 1e-3, "export mismatch"
        # stress tests on the test days
        ti = parts["test"]
        stress = {}
        for label, noise, dead in (("double_noise", 2.0, None), ("one_logger_dead", 1.0, 3)):
            p2, q2 = lay.observe(d["P"][ti], d["Q"][ti], np.random.default_rng(11), noise)
            if dead is not None:
                p2[:, :, dead] = d["base_p"][:, lay.p_idx[dead]]
            x2 = lay.features(p2, q2, d["base_p"], d["base_q"])
            pr2, zp2, jp2 = NumpyNet(path)(x2)
            pr2, zp2, jp2 = pr2.reshape(-1), zp2.reshape(len(ti) * c, -1), jp2.reshape(len(ti) * c, -1)
            s = score(pr2, zp2, jp2, y[t], zone[t], junc[t], area[t], thr)
            stress[label] = {"detect": s["single_check"]["accuracy"], "zone_top1": s["zone_top1"]}
        result["stress"] = stress
        result["history"] = history
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts", nargs="*", default=list(LAYOUTS))
    ap.add_argument("--epochs", type=int, default=24)
    a = ap.parse_args()
    d = dict(np.load(ROOT / "data" / "days.npz"))
    net = Net()
    (ROOT / "models").mkdir(exist_ok=True)
    path = ROOT / "models" / "metrics.json"
    report = json.loads(path.read_text()) if path.exists() else {}
    for name in a.layouts:
        report[name] = run(name, d, net, a.epochs, save=True)
        path.write_text(json.dumps(report, indent=1))
    print("device:", DEV)

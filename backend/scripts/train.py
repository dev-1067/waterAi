"""Train the multi-task network (leak? which zone? which junction?) per sensor layout.

    python scripts/train.py                 # all layouts, comparison table
    python scripts/train.py --layouts P20+DMA --epochs 60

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
    def __init__(self, n_in, n_junc, width=384):
        super().__init__()
        dims = [n_in, width, width, width]
        self.fc = nn.ModuleList(nn.Linear(dims[i], dims[i + 1]) for i in range(3))
        self.ln = nn.ModuleList(nn.LayerNorm(width) for _ in range(3))
        self.det, self.zone, self.junc = nn.Linear(width, 1), nn.Linear(width, 10), nn.Linear(width, n_junc)
        self.drop = nn.Dropout(0.15)

    def forward(self, x):
        for fc, ln in zip(self.fc, self.ln):
            x = self.drop(F.gelu(ln(fc(x)), approximate="tanh"))
        return self.det(x)[:, 0], self.zone(x), self.junc(x)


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
    X = X.reshape(n * c, f)
    y, zone, junc, area = labels(d, net)
    order = np.random.default_rng(0).permutation(n)
    parts = {"train": order[: int(.70 * n)], "val": order[int(.70 * n): int(.85 * n)], "test": order[int(.85 * n):]}
    rows = {k: (np.sort(v)[:, None] * c + np.arange(c)).reshape(-1) for k, v in parts.items()}
    tr = rows["train"]
    mean, std = X[tr].mean(0), X[tr].std(0) + 1e-6

    torch.manual_seed(0)
    model = Model(f, len(net.junctions)).to(DEV)
    Xt = torch.from_numpy((X - mean) / std).to(DEV)
    yt = torch.from_numpy(y).to(DEV)
    zt, jt = torch.from_numpy(zone).long().to(DEV), torch.from_numpy(junc).long().to(DEV)
    opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=0.05)
    batch = min(2048, max(64, len(tr) // 8))
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2.5e-3, total_steps=epochs * (len(tr) // batch), pct_start=0.1)
    trt = torch.from_numpy(tr).to(DEV)

    def predict(idx):
        model.eval()
        with torch.no_grad():
            d_, z_, j_ = model(Xt[torch.from_numpy(idx).to(DEV)])
        return torch.sigmoid(d_).cpu().numpy(), z_.softmax(1).cpu().numpy(), j_.softmax(1).cpu().numpy()

    history, best, best_state = [], -1, None
    v = rows["val"]
    for ep in range(1, epochs + 1):
        model.train()
        perm = trt[torch.randperm(len(trt), device=DEV)]
        total = 0.0
        for s in range(len(tr) // batch):
            i = perm[s * batch:(s + 1) * batch]
            dl, zl, jl = model(Xt[i])
            leak = zt[i] >= 0
            loss = F.binary_cross_entropy_with_logits(dl, yt[i])
            loss = loss + F.cross_entropy(zl[leak], zt[i][leak]) + 0.4 * F.cross_entropy(jl[leak], jt[i][leak])
            opt.zero_grad()
            loss.backward()
            opt.step()
            sch.step()
            total += loss.item()
        pr, zp, jp = predict(v)
        lk = y[v] == 1
        acc = float(((pr >= .5) == lk).mean())
        zacc = float((zp[lk].argmax(1) == zone[v][lk]).mean())
        history.append({"epoch": ep, "loss": round(total / (len(tr) // batch), 4), "val_detect": round(acc, 4), "val_zone": round(zacc, 4)})
        if acc + zacc > best:
            best, best_state = acc + zacc, {k: t.detach().clone() for k, t in model.state_dict().items()}
        if ep % 5 == 0 or ep == 1:
            print(f"  [{name}] epoch {ep:3d} loss {history[-1]['loss']:.3f} val detect {acc:.4f} zone {zacc:.4f}", flush=True)
    model.load_state_dict(best_state)

    # threshold chosen on validation only
    pr, _, _ = predict(v)
    thr = float(max(np.linspace(.2, .8, 61), key=lambda t: ((pr >= t) == (y[v] == 1)).mean()))
    t = rows["test"]
    pr, zp, jp = predict(t)
    test = score(pr, zp, jp, y[t], zone[t], junc[t], area[t], thr)
    result = {"layout": name, "pressure_loggers": len(lay.sensors), "flow_meters": len(lay.meters),
              "features": f, "epochs": epochs, "threshold": thr, "days": int(n),
              "train_days": len(parts["train"]), "test_days": len(parts["test"]), "test": test}
    print(f"  [{name}] TEST detect {test['single_check']['accuracy']:.4f} zone {test['zone_top1']:.4f} "
          f"top2 {test['zone_top2']:.4f} junction5 {test['junction_top5']:.4f} ({time.time() - t0:.0f}s)", flush=True)

    if save:
        sd = {k: v.cpu().numpy() for k, v in model.state_dict().items()}
        out = {"mean": mean, "std": std}
        for i in range(3):
            out[f"w{i}"], out[f"b{i}"] = sd[f"fc.{i}.weight"], sd[f"fc.{i}.bias"]
            out[f"g{i}"], out[f"o{i}"] = sd[f"ln.{i}.weight"], sd[f"ln.{i}.bias"]
        for h in ("det", "zone", "junc"):
            out[f"{h}_w"], out[f"{h}_b"] = sd[f"{h}.weight"], sd[f"{h}.bias"]
        path = ROOT / "models" / f"{name.replace('+', '_')}.npz"
        np.savez_compressed(path, **out)
        # NumPy inference must match PyTorch before we ship it.
        a = NumpyNet(path)(X[t[:500]])
        assert np.abs(a[0] - pr[:500]).max() < 1e-3 and np.abs(a[1] - zp[:500]).max() < 1e-3, "export mismatch"
        # stress tests on the test days
        ti = np.sort(parts["test"])
        stress = {}
        for label, noise, dead in (("double_noise", 2.0, None), ("one_logger_dead", 1.0, 3)):
            p2, q2 = lay.observe(d["P"][ti], d["Q"][ti], np.random.default_rng(11), noise)
            if dead is not None:
                p2[:, :, dead] = d["base_p"][:, lay.p_idx[dead]]
            x2 = lay.features(p2, q2, d["base_p"], d["base_q"]).reshape(len(ti) * c, f)
            pr2, zp2, jp2 = NumpyNet(path)(x2)
            s = score(pr2, zp2, jp2, y[t], zone[t], junc[t], area[t], thr)
            stress[label] = {"detect": s["single_check"]["accuracy"], "zone_top1": s["zone_top1"]}
        result["stress"] = stress
        result["history"] = history
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts", nargs="*", default=list(LAYOUTS))
    ap.add_argument("--epochs", type=int, default=40)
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

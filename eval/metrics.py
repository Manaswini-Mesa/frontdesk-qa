"""Metric primitives (no sklearn dependency so the harness runs anywhere)."""
from __future__ import annotations

from collections import Counter


def cohen_kappa(a: list, b: list) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if pe == 1:
        return 1.0 if po == 1 else 0.0
    return (po - pe) / (1 - pe)


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f, "tp": tp, "fp": fp, "fn": fn}


def boundary_f1(pred: list[tuple[int, int]], true: list[tuple[int, int]], tol: int = 1) -> dict:
    """Starts and ends are matched one-to-one within +/- tol lines."""
    tp = fp = fn = 0
    for idx in (0, 1):
        p = sorted(x[idx] for x in pred)
        t = sorted(x[idx] for x in true)
        used = set()
        for b in p:
            hit = next((j for j, tb in enumerate(t) if j not in used and abs(tb - b) <= tol), None)
            if hit is None:
                fp += 1
            else:
                used.add(hit)
                tp += 1
        fn += len(t) - len(used)
    return prf(tp, fp, fn)


def macro_f1(y_true: list, y_pred: list) -> float:
    labels = sorted(set(y_true))
    fs = []
    for lab in labels:
        tp = sum(t == lab and p == lab for t, p in zip(y_true, y_pred))
        fp = sum(t != lab and p == lab for t, p in zip(y_true, y_pred))
        fn = sum(t == lab and p != lab for t, p in zip(y_true, y_pred))
        fs.append(prf(tp, fp, fn)["f1"])
    return sum(fs) / len(fs) if fs else 0.0


def ece(conf: list[float], correct: list[bool], bins: int = 5) -> tuple[float, list[dict]]:
    out, total, err = [], len(conf), 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(conf) if lo <= c < hi or (b == bins - 1 and c == 1.0)]
        if not idx:
            out.append({"bucket": f"{lo:.1f}-{hi:.1f}", "n": 0, "accuracy": None, "mean_conf": None})
            continue
        acc = sum(correct[i] for i in idx) / len(idx)
        mc = sum(conf[i] for i in idx) / len(idx)
        err += len(idx) / total * abs(acc - mc)
        out.append({"bucket": f"{lo:.1f}-{hi:.1f}", "n": len(idx), "accuracy": acc, "mean_conf": mc})
    return err, out

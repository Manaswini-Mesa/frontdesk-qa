"""Stage-by-stage evaluation of pipeline outputs against synthetic ground truth.

The ONLY module family allowed to read data/truth/ and data/manual_audit/.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from common import config
from common.config import DATA
from common.io import read_json, read_jsonl
from eval.metrics import boundary_f1, cohen_kappa, ece, macro_f1, prf

STANDARDS = ["S1", "S2", "S3", "S4", "S5", "S6"]
TYPES = ["VISITOR", "PHONE", "STAFF", "BACKGROUND"]


def load_truth():
    lines = read_jsonl(DATA / "truth" / "lines.jsonl")
    segs = read_jsonl(DATA / "truth" / "segments.jsonl")
    verdicts = read_jsonl(DATA / "truth" / "verdicts.jsonl")
    return lines, segs, verdicts


def load_outputs(variant: str, days) -> list[dict]:
    out = []
    for clinic, date in days:
        p = DATA / "out" / variant / f"{clinic}_{date}.json"
        if p.exists():
            out.append(read_json(p))
    return out


def match_segments(pred_lines: list[dict], true_lines: list[dict]) -> dict[str, str | None]:
    """truth visitor segment -> predicted segment with the largest line overlap (Jaccard >= 0.5)."""
    pred_by = defaultdict(set)
    for l in pred_lines:
        if l["segment_type"] == "VISITOR":
            pred_by[l["segment"]].add(l["line_id"])
    true_by = defaultdict(set)
    for l in true_lines:
        if l["segment_type"] == "VISITOR":
            true_by[l["segment_id"]].add(l["line_id"])
    line_to_pred = {lid: s for s, ids in pred_by.items() for lid in ids}
    out = {}
    for ts, ids in true_by.items():
        cand = Counter(line_to_pred[i] for i in ids if i in line_to_pred)
        best, score = None, 0.0
        for ps, _ in cand.most_common(3):
            j = len(ids & pred_by[ps]) / len(ids | pred_by[ps])
            if j > score:
                best, score = ps, j
        out[ts] = best if score >= 0.5 else None
    return out


def evaluate(variant: str, days, truth=None) -> dict | None:
    truth = truth or load_truth()
    t_lines, t_segs, t_verdicts = truth
    outs = load_outputs(variant, days)
    if not outs:
        return None
    dayset = {(o["clinic"], o["date"]) for o in outs}
    t_lines = [l for l in t_lines if (l["clinic"], l["date"]) in dayset]
    t_segs = [s for s in t_segs if (s["clinic"], s["date"]) in dayset]
    t_seg_by = {s["segment_id"]: s for s in t_segs}
    t_ver = {(v["segment_id"], v["standard"]): v for v in t_verdicts if (v["clinic"], v["date"]) in dayset}
    t_line_by = {l["line_id"]: l for l in t_lines}

    res = {"variant": variant, "clinic_days": len(outs)}
    bf = {"tp": 0, "fp": 0, "fn": 0}
    exact = total_true = 0
    type_counts = {t: Counter() for t in TYPES}
    role_true, role_pred = [], []
    vt_pairs, waits = [], []
    ver_pairs = defaultdict(list)
    conf_pairs = []
    ev_valid = ev_total = ev_support = ev_support_n = 0
    hard = defaultdict(lambda: {"n": 0, "correct": 0, "segments": 0, "found": 0})
    nested_found = nested_total = 0
    disagreements = []
    matched_n = 0
    cost, runtime = [], []

    for o in outs:
        p_lines = o["lines"]
        idx = {l["line_id"]: i for i, l in enumerate(p_lines)}
        tl = [l for l in t_lines if (l["clinic"], l["date"]) == (o["clinic"], o["date"])]
        # boundaries
        def spans(ls, key):
            d = defaultdict(list)
            for l in ls:
                if l["segment_type"] == "VISITOR":
                    d[l[key]].append(idx[l["line_id"]])
            return {k: (min(v), max(v)) for k, v in d.items()}, d
        p_sp, p_sets = spans(p_lines, "segment")
        t_sp, t_sets = spans(tl, "segment_id")
        b = boundary_f1(list(p_sp.values()), list(t_sp.values()))
        for k in bf:
            bf[k] += b[k]
        p_setlist = {frozenset(v) for v in p_sets.values()}
        exact += sum(frozenset(v) in p_setlist for v in t_sets.values())
        total_true += len(t_sets)
        # segment types by line
        for l in p_lines:
            tt = t_line_by[l["line_id"]]["segment_type"]
            for T in TYPES:
                if l["segment_type"] == T and tt == T:
                    type_counts[T]["tp"] += 1
                elif l["segment_type"] == T:
                    type_counts[T]["fp"] += 1
                elif tt == T:
                    type_counts[T]["fn"] += 1
        # speakers inside true visitor segments
        for l in p_lines:
            t = t_line_by[l["line_id"]]
            if t["segment_type"] == "VISITOR":
                role_true.append(t["role"])
                role_pred.append(l["role"])
        # matched segments
        m = match_segments(p_lines, tl)
        p_seg = {s["segment_id"]: s for s in o["segments"]}
        p_ver = {(v["segment_id"], v["standard"]): v for v in o["verdicts"]}
        p_line_by = {l["line_id"]: l for l in p_lines}
        # nested phone calls
        for ts in [s for s in t_segs if s["type"] == "PHONE" and s.get("parent_segment") and (s["clinic"], s["date"]) == (o["clinic"], o["date"])]:
            nested_total += 1
            ids = [l["line_id"] for l in tl if l["segment_id"] == ts["segment_id"]]
            pl = [p_line_by[i] for i in ids]
            phone_ok = sum(l["segment_type"] == "PHONE" for l in pl) >= len(pl) / 2
            parent_pred = m.get(ts["parent_segment"])
            linked = any(l.get("parent_segment") == parent_pred for l in pl) if parent_pred else False
            nested_found += phone_ok and linked
        for ts, ps in m.items():
            tseg = t_seg_by[ts]
            tags = tseg.get("hard_cases", [])
            for tag in tags:
                hard[tag]["segments"] += 1
                hard[tag]["found"] += ps is not None
            if ps is None:
                for std in STANDARDS:
                    disagreements.append({"clinic": o["clinic"], "date": o["date"], "true_segment": ts, "pred_segment": None,
                                          "standard": std, "truth": t_ver[(ts, std)]["verdict"], "pred": "MISSED",
                                          "origin": "segmentation", "hard_cases": tags})
                continue
            matched_n += 1
            pseg = p_seg[ps]
            vt_pairs.append((tseg["visitor_type"], pseg.get("visitor_type")))
            waits.append(abs(pseg["measures"]["wait_seconds"] - tseg["true_wait_seconds"]))
            seg_true_lines = [l for l in tl if l["segment_id"] == ts]
            spk_acc = sum(p_line_by[l["line_id"]]["role"] == l["role"] for l in seg_true_lines) / max(1, len(seg_true_lines))
            for std in STANDARDS:
                tv = t_ver[(ts, std)]
                pv = p_ver.get((ps, std))
                if pv is None:
                    continue
                ver_pairs[std].append((tv["verdict"], pv["verdict"]))
                correct = tv["verdict"] == pv["verdict"]
                conf_pairs.append((float(pv.get("confidence", 0.5)), correct))
                for tag in tags:
                    hard[tag]["n"] += 1
                    hard[tag]["correct"] += correct
                if pv["verdict"] in ("PASS", "FAIL"):
                    ev_total += 1
                    ev_valid += bool(pv.get("evidence_valid"))
                    if correct and tv["evidence_line_ids"]:
                        ev_support_n += 1
                        ev_support += bool(set(pv["evidence_line_ids"]) & set(tv["evidence_line_ids"]))
                if not correct:
                    if not set(p_sets.get(ps, [])) == set(idx[i] for i in [l["line_id"] for l in seg_true_lines if l["segment_type"] == "VISITOR"]) and spk_acc >= 0.85 and pseg.get("visitor_type") == tseg["visitor_type"]:
                        origin = "segmentation"
                    elif pseg.get("visitor_type") != tseg["visitor_type"] and std in ("S2", "S3", "S4"):
                        origin = "visitor_type"
                    elif spk_acc < 0.85:
                        origin = "speaker"
                    else:
                        origin = "judgement"
                    disagreements.append({"clinic": o["clinic"], "date": o["date"], "true_segment": ts, "pred_segment": ps,
                                          "standard": std, "truth": tv["verdict"], "pred": pv["verdict"], "origin": origin,
                                          "hard_cases": tags, "rationale": pv.get("rationale"), "speaker_acc": round(spk_acc, 2)})
        cost.append(o["usage"]["cost_inr"])
        runtime.append(o["runtime_seconds"])

    res["boundary"] = prf(bf["tp"], bf["fp"], bf["fn"])
    res["exact_segment_rate"] = exact / max(1, total_true)
    res["segment_match_rate"] = matched_n / max(1, total_true)
    res["types"] = {T: prf(c["tp"], c["fp"], c["fn"]) for T, c in type_counts.items()}
    res["nested_call_recall"] = nested_found / max(1, nested_total)
    res["nested_calls"] = nested_total
    res["speaker_accuracy"] = sum(a == b for a, b in zip(role_true, role_pred)) / max(1, len(role_true))
    res["speaker_macro_f1"] = macro_f1(role_true, role_pred)
    res["visitor_type_accuracy"] = sum(a == b for a, b in vt_pairs) / max(1, len(vt_pairs))
    res["wait_mae_seconds"] = sum(waits) / max(1, len(waits))
    res["standards"] = {}
    all_t, all_p = [], []
    for std in STANDARDS:
        pairs = ver_pairs[std]
        t, p = [x[0] for x in pairs], [x[1] for x in pairs]
        all_t += t
        all_p += p
        res["standards"][std] = {"n": len(pairs), "agreement": sum(a == b for a, b in pairs) / max(1, len(pairs)),
                                 "kappa": cohen_kappa(t, p),
                                 "confusion": dict(Counter(f"{a}->{b}" for a, b in pairs))}
    res["verdict_agreement"] = sum(a == b for a, b in zip(all_t, all_p)) / max(1, len(all_t))
    res["evidence_validity"] = ev_valid / max(1, ev_total)
    res["evidence_supports_truth"] = ev_support / max(1, ev_support_n)
    e, buckets = ece([c for c, _ in conf_pairs], [k for _, k in conf_pairs])
    res["calibration"] = {"ece": e, "buckets": buckets}
    res["hard_cases"] = {k: {"accuracy": v["correct"] / max(1, v["n"]), "verdicts": v["n"],
                             "segments": v["segments"], "segment_found_rate": v["found"] / max(1, v["segments"])}
                         for k, v in sorted(hard.items())}
    res["origin_by_standard"] = {}
    for d in disagreements:
        res["origin_by_standard"].setdefault(d["origin"], Counter())[d["standard"]] += 1
    res["origin_by_standard"] = {k: dict(v) for k, v in res["origin_by_standard"].items()}
    res["disagreements"] = disagreements
    res["cost_inr_per_clinic_day"] = sum(cost) / max(1, len(cost))
    res["runtime_seconds_per_clinic_day"] = sum(runtime) / max(1, len(runtime))
    return res


def split_days(split: str):
    return [tuple(x) for x in config.pipeline()["splits"][split]]

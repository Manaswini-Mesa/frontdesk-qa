"""python -m pipeline.export_web : write the static JSON the web app (web/) reads.

Only redacted display_text leaves this step. Truth is NOT exported except through eval
reports and the blind labelling sample (eval-owned)."""
from __future__ import annotations

from aggregate.scores import day_scorecard, heatmap, receptionist_cards
from common import config
from common.config import DATA, ROOT
from common.io import read_json, write_json
from review.queue import apply_overrides, build_queue, load_overrides

WEB = ROOT / "web" / "data"


def main() -> None:
    status = read_json(DATA / "out" / "run_status.json")
    ev = read_json(ROOT / "reports" / "eval.json")
    variant = ev["headline_variant"]
    overrides = load_overrides()
    days, vbd, cards_in, queue = [], {}, [], []
    scorecards = {}
    for clinic, date in config.all_clinic_days():
        p = DATA / "out" / variant / f"{clinic}_{date}.json"
        if not p.exists():
            continue
        d = read_json(p)
        vs = apply_overrides(d["verdicts"], overrides)
        rules = None
        if variant != "A" and (DATA / "out" / "A" / f"{clinic}_{date}.json").exists():
            rules = {f"{v['segment_id']}|{v['standard']}": v["verdict"] for v in read_json(DATA / "out" / "A" / f"{clinic}_{date}.json")["verdicts"]}
        days.append(d)
        vbd[(clinic, date)] = vs
        scorecards[f"{clinic}_{date}"] = day_scorecard(d, vs)
        q = build_queue(vs)
        queue += q
        write_json(WEB / "day" / f"{clinic}_{date}.json", {
            "clinic": clinic, "date": date, "variant": variant, "split": config.split_of(clinic, date),
            "lines": [{k: l[k] for k in ("line_id", "ts", "t", "display_text", "segment", "segment_type", "parent_segment",
                                         "role", "role_confidence", "lang")} for l in d["lines"]],
            "segments": d["segments"], "verdicts": vs, "rules_verdicts": rules, "usage": d["usage"]})
        cards_in += vs
    cards = receptionist_cards(days, cards_in)
    hm = heatmap(days, vbd)
    clinics = {}
    for c, meta in config.pipeline()["clinics"].items():
        r = config.rubric_for_clinic(c)
        clinics[c] = {"city": meta["city"], "business_type": meta["business_type"], "display_name": r["display_name"],
                      "anchor_new": r["anchor_action"]["new"], "anchor_returning": r["anchor_action"]["returning"],
                      "rubric_version": r["version"],
                      "standards": {s["id"]: {"name": s["name"], "severity": s["severity"], "definition": s["definition"],
                                              "applies_to": s["applies_to"]} for s in r["standards"]},
                      "roster": config.roster(c)}
    gen = read_json(DATA / "truth" / "generator_report.json")
    rubrics = {c["business_type"]: config.rubric(c["business_type"]) for c in config.pipeline()["clinics"].values()}
    write_json(WEB / "summary.json", {
        "variant": variant, "run_status": {k: {"ran": len(v["ran"]), "skipped": len(v["skipped"])} for k, v in status.items()},
        "clinics": clinics, "days": [[d["clinic"], d["date"], config.split_of(d["clinic"], d["date"])] for d in days],
        "scorecards": scorecards, "coaching": cards, "heatmap": hm, "review_queue": queue,
        "eval": {"headline_variant": ev["headline_variant"], "targets": ev["targets"], "results": ev["results"],
                 "manual_audit": ev["manual_audit"]},
        "generator": {k: gen[k] for k in ("clinic_days", "lines", "visitor_segments", "phone_segments", "staff_segments",
                                           "background_segments", "render_validation_rate", "hard_case_counts")},
        "planted_stories": config.generator()["planted_stories"],
        "severity_weights": next(iter(rubrics.values()))["severity_weights"],
        "rubrics": rubrics,
    })
    write_json(WEB / "labelling.json", read_json(DATA / "manual_audit" / "sample.json"))
    (WEB / "where_it_breaks.md").write_text((ROOT / "reports" / "where_it_breaks.md").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"exported {len(days)} clinic-days (variant {variant}), {len(queue)} review items, {len(cards)} coaching cards")


if __name__ == "__main__":
    main()

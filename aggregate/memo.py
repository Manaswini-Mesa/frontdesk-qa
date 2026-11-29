"""python -m aggregate.memo : reports/findings_memo.md, one page per clinic (from pipeline output only)."""
from __future__ import annotations

from aggregate.scores import day_scorecard, receptionist_cards
from common import config
from common.config import DATA, ROOT
from common.io import read_json
from review.queue import apply_overrides, load_overrides


def main():
    variant = read_json(ROOT / "reports" / "eval.json")["headline_variant"]
    ov = load_overrides()
    L = ["# Findings memo", "", f"From pipeline variant {variant} over 3 synthetic days per clinic. Quotes are redacted. "
         "Scores support coaching, not HR decisions.", ""]
    for clinic, meta in config.pipeline()["clinics"].items():
        days = [read_json(DATA / "out" / variant / f"{clinic}_{d}.json") for c, d in config.all_clinic_days() if c == clinic]
        verdicts = [v for d in days for v in apply_overrides(d["verdicts"], ov)]
        merged = {"clinic": clinic, "date": "all", "lines": [l for d in days for l in d["lines"]],
                  "segments": [s for d in days for s in d["segments"]]}
        sc = day_scorecard(merged, verdicts)
        r = config.rubric_for_clinic(clinic)
        L += [f"## {meta['city']} — {r['display_name']}", "",
              f"{sc['visitors']} visitor interactions · median wait {sc['wait_median']} s · p90 {sc['wait_p90']} s · "
              f"worst hours {', '.join(f'{h}:00' for h in sc['worst_hours'])}", "", "| Standard | Pass rate | n |", "|---|---|---|"]
        for std, x in sc["rates"].items():
            L.append(f"| {std} {x['name']} | {'—' if x['rate'] is None else f'{100 * x['rate']:.0f}%'} | {x['applicable']} |")
        L += ["", "**Top problems**", ""]
        for i, p in enumerate(sc["problems"], 1):
            L.append(f"{i}. **{p['standard']} {p['name']}** ({p['severity']}) — missed {p['misses']} of {p['applicable']} ({100 * p['miss_rate']:.0f}%).")
            for vb in p["verbatims"][:2]:
                L.append(f"   - “{vb['text']}” (`{vb['line_id']}`)")
        L += ["", "**Three actions**", ""] + [f"{i}. {a}" for i, a in enumerate(sc["fix_first"][:3], 1)]
        cards = [c for c in receptionist_cards(days, verdicts) if c["clinic"] == clinic]
        L += ["", "**By receptionist** (roster-based, 90% CI)", ""]
        for c in cards:
            h = c["habit"]
            L.append(f"- {c['name']} ({c['interactions']} interactions): habit to change — {h['standard']} {h['name']} at "
                     f"{100 * (h['rate'] or 0):.0f}% (CI {100 * h['ci'][0]:.0f}–{100 * h['ci'][1]:.0f}%).")
        L += ["", "---", ""]
    (ROOT / "reports" / "findings_memo.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()

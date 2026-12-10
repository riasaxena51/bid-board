"""Compare vendor quotes side by side with a weighted score."""
import glob
import os
import sys

from extract import extract

WEIGHTS = {"cost": 0.5, "speed": 0.3, "support": 0.2}


def support_score(text):
    t = (text or "").lower()
    if "24/7" in t or "dedicated" in t:
        return 1.0
    if "business-hours" in t or "monthly" in t:
        return 0.6
    return 0.3


def load(folder):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.txt"))):
        with open(path, encoding="utf-8") as f:
            rows.append(extract(f.read(), os.path.basename(path)))
    return rows


def add_scores(rows, horizon_months=12):
    for r in rows:
        r["total_cost"] = (r["setup_fee"] or 0) + (r["monthly_fee"] or 0) * horizon_months
    costs = [r["total_cost"] for r in rows]
    times = [r["timeline_weeks"] or 0 for r in rows]
    lo_c, hi_c, lo_t, hi_t = min(costs), max(costs), min(times), max(times)
    for r in rows:
        cost_n = 1 - (r["total_cost"] - lo_c) / (hi_c - lo_c or 1)
        speed_n = 1 - ((r["timeline_weeks"] or 0) - lo_t) / (hi_t - lo_t or 1)
        r["score"] = round(100 * (WEIGHTS["cost"] * cost_n + WEIGHTS["speed"] * speed_n
                                  + WEIGHTS["support"] * support_score(r["support"])), 1)
    return sorted(rows, key=lambda r: r["score"], reverse=True)


def flags(rows, horizon=12):
    out = []
    for r in rows:
        missing = [k for k in ("setup_fee", "monthly_fee", "timeline_weeks", "contract_months") if r[k] is None]
        if missing:
            out.append(f"{r['vendor']}: missing {', '.join(missing)} - check the quote by hand")
        if r["contract_months"] and r["contract_months"] > horizon:
            out.append(f"{r['vendor']}: {r["contract_months"]}-month commitment is longer than the comparison window")
    return out


def main(folder="quotes", horizon=12):
    rows = add_scores(load(folder), horizon)
    print(f"{'Rank':<5}{'Vendor':<26}{'Setup':>9}{'Monthly':>9}{'Weeks':>7}{'Term':>6}{'Total cost':>11}{'Score':>7}")
    for i, r in enumerate(rows, 1):
        print(f"{i:<5}{r['vendor']:<26}{r['setup_fee']:>9,.0f}{r['monthly_fee']:>9,.0f}"
              f"{r['timeline_weeks']:>7}{r['contract_months']:>6}{r['total_cost']:>11,.0f}{r['score']:>7}")
    for f in flags(rows, horizon):
        print("FLAG:", f)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "quotes",
         int(sys.argv[2]) if len(sys.argv) > 2 else 12)

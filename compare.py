"""Compare vendor quotes side by side with a weighted score.

Rules (the web page in index.html follows the same ones):
  * total cost = setup fee + monthly fee x months, rounded to cents.
  * A quote with no setup fee or no monthly fee is INCOMPLETE. It is flagged and
    left out of the ranking, because a missing number is not a free one.
  * A complete quote with no timeline gets the lowest speed score and is flagged.
  * score = 100 x (cost weight x cost + speed weight x speed + support weight x support),
    where cost and speed are scaled 0 to 1 across the complete quotes (lowest is best).
  * Weights are normalised, so 50/30/20 and 5/3/2 are the same.
"""
import argparse
import glob
import json
import math
import os
import sys

from csv_import import load_csv
from extract import extract

DEFAULT_WEIGHTS = {"cost": 0.5, "speed": 0.3, "support": 0.2}
WEIGHTS = DEFAULT_WEIGHTS  # kept for older imports
CHECK_FIELDS = ("setup_fee", "monthly_fee", "timeline_weeks", "contract_months")


def support_score(text):
    t = (text or "").lower()
    if "24/7" in t or "dedicated" in t:
        return 1.0
    if "business-hours" in t or "monthly" in t:
        return 0.6
    return 0.3


def is_complete(row):
    return row["setup_fee"] is not None and row["monthly_fee"] is not None


def total_cost(row, months):
    """Round half up to cents, the same way the web page does."""
    return math.floor(((row["setup_fee"] or 0) + (row["monthly_fee"] or 0) * months) * 100 + 0.5) / 100


def _score(weighted):
    """weighted is 0 to 1. Return 0 to 100 rounded half up to one decimal, like the web page."""
    return math.floor(1000 * weighted + 0.5) / 10


def rank(rows, horizon_months=12, weights=None):
    """Return {"ranked": [...], "incomplete": [...], "cheapest": row or None, "flags": [...]}.

    The input rows are not modified.
    """
    w = dict(DEFAULT_WEIGHTS if weights is None else weights)
    total_w = (w["cost"] + w["speed"] + w["support"]) or 1
    wc, ws, wp = w["cost"] / total_w, w["speed"] / total_w, w["support"] / total_w

    complete = [dict(r, total_cost=total_cost(r, horizon_months)) for r in rows if is_complete(r)]
    incomplete = [dict(r, total_cost=None, score=None) for r in rows if not is_complete(r)]

    if complete:
        costs = [r["total_cost"] for r in complete]
        times = [r["timeline_weeks"] for r in complete if r["timeline_weeks"] is not None]
        lo_c, hi_c = min(costs), max(costs)
        lo_t, hi_t = (min(times), max(times)) if times else (0, 0)
        for r in complete:
            cost_n = 1 - (r["total_cost"] - lo_c) / ((hi_c - lo_c) or 1)
            speed_n = 0 if r["timeline_weeks"] is None else 1 - (r["timeline_weeks"] - lo_t) / ((hi_t - lo_t) or 1)
            r["score"] = _score(wc * cost_n + ws * speed_n + wp * support_score(r["support"]))
        complete.sort(key=lambda r: r["score"], reverse=True)

    cheapest = None
    for r in complete:
        if cheapest is None or r["total_cost"] < cheapest["total_cost"]:
            cheapest = r
    return {"ranked": complete, "incomplete": incomplete, "cheapest": cheapest,
            "flags": flags(complete + incomplete, horizon_months)}


def flags(rows, horizon=12):
    out = []
    for r in rows:
        missing = [k for k in CHECK_FIELDS if r[k] is None]
        if missing:
            out.append(f"{r['vendor']}: missing {', '.join(missing)}. Check the quote by hand.")
        if r["contract_months"] and r["contract_months"] > horizon:
            out.append(f"{r['vendor']}: {r['contract_months']}-month commitment is longer than the {horizon}-month window.")
    return out


def load(folder):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.txt"))):
        with open(path, encoding="utf-8") as f:
            rows.append(extract(f.read(), os.path.basename(path)))
    return rows


def parse_weights(text):
    try:
        parts = [float(p) for p in text.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("weights must be three numbers like 50,30,20") from None
    if len(parts) != 3 or any(p < 0 for p in parts):
        raise argparse.ArgumentTypeError("weights must be three non-negative numbers like 50,30,20")
    return {"cost": parts[0], "speed": parts[1], "support": parts[2]}


def _n(v, spec):
    return "n/a" if v is None else format(v, spec)


def print_table(result, months):
    print(f"{'Rank':<5}{'Vendor':<26}{'Setup':>9}{'Monthly':>9}{'Weeks':>7}{'Term':>6}{'Total cost':>11}{'Score':>7}")
    for i, r in enumerate(result["ranked"], 1):
        print(f"{i:<5}{r['vendor']:<26}{_n(r['setup_fee'], ',.0f'):>9}{_n(r['monthly_fee'], ',.0f'):>9}"
              f"{_n(r['timeline_weeks'], 'd'):>7}{_n(r['contract_months'], 'd'):>6}{r['total_cost']:>11,.0f}{r['score']:>7}")
    for r in result["incomplete"]:
        print(f"{'-':<5}{r['vendor']:<26}{_n(r['setup_fee'], ',.0f'):>9}{_n(r['monthly_fee'], ',.0f'):>9}"
              f"{_n(r['timeline_weeks'], 'd'):>7}{_n(r['contract_months'], 'd'):>6}{'incomplete':>18}")
    if result["cheapest"]:
        c = result["cheapest"]
        print(f"Lowest total cost over {months} months: {c['vendor']} (${c['total_cost']:,.0f})")
    for f in result["flags"]:
        print("FLAG:", f)


def build_parser():
    p = argparse.ArgumentParser(description="Compare vendor quotes with a weighted score.")
    p.add_argument("source", nargs="?", default="quotes",
                   help="folder of .txt quotes (default: quotes), or a .csv file")
    p.add_argument("months", nargs="?", type=int, help="comparison window in months (default: 12)")
    p.add_argument("--months", dest="months_opt", type=int, help="same as the positional months")
    p.add_argument("--weights", type=parse_weights, default=None, metavar="COST,SPEED,SUPPORT",
                   help="for example 50,30,20 (the default)")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    months = args.months_opt if args.months_opt is not None else args.months
    if months is None:
        months = 12
    if months < 1:
        print("error: months must be at least 1", file=sys.stderr)
        return 2
    errors = []
    if args.source.lower().endswith(".csv"):
        if not os.path.isfile(args.source):
            print(f"error: {args.source} not found", file=sys.stderr)
            return 2
        rows, errors = load_csv(args.source)
    else:
        if not os.path.isdir(args.source):
            print(f"error: folder {args.source} not found", file=sys.stderr)
            return 2
        rows = load(args.source)
    for e in errors:
        print("IMPORT:", e, file=sys.stderr)
    if not rows:
        print("error: no quotes found (expected .txt files in the folder, or a .csv with a vendor column)", file=sys.stderr)
        return 2
    result = rank(rows, months, args.weights)
    if args.json:
        print(json.dumps({"months": months, **result}, indent=2))
    else:
        print_table(result, months)
    return 0


if __name__ == "__main__":
    sys.exit(main())

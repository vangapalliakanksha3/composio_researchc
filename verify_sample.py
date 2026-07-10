"""
Composio Take-Home: Verification Loop
=======================================

WHAT THIS DOES:
1. Pulls a random, category-balanced sample of ~18 apps from your
   results_pass1.csv (a real sample, not just the easy ones).
2. Writes them to verify_sheet.csv with empty "human_verdict" and
   "human_correction" columns for you to fill in by hand, using the
   evidence_url the agent gave (or your own search if that URL is bad).
3. Once you've filled it in, run this script again with --score to get
   your pass-1 accuracy number and a list of exactly what went wrong.

HOW TO RUN:
Step 1: python verify_sample.py --sample
   -> creates verify_sheet.csv, open it, fill in human_verdict
      (Correct / Wrong) for each field you check, and human_correction
      with the right value if it was wrong.
Step 2: python verify_sample.py --score
   -> prints your pass-1 accuracy %, broken down by field, and the list
      of specific misses (this is what goes on the case-study page).

AFTER YOU FIX THE AGENT (better prompt, better field logic) AND RE-RUN
research_agent.py on the flagged/failed apps into results_pass2.csv, run:
   python verify_sample.py --score --file results_pass2.csv
to get your "after" number for the same sample. Pass1 % vs Pass2 % on the
SAME apps is your headline verification proof.
"""

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

SAMPLE_SIZE = 18
CHECK_FIELDS = ["auth_method", "self_serve", "api_surface",
                 "mcp_exists", "buildability_verdict"]


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sample():
    rows = load_rows("results_pass1.csv")
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)

    # take roughly proportional picks from each category so the sample
    # isn't accidentally all "easy" dev-tool apps
    sampled = []
    cats = list(by_cat.keys())
    random.shuffle(cats)
    i = 0
    while len(sampled) < SAMPLE_SIZE and cats:
        cat = cats[i % len(cats)]
        pool = by_cat[cat]
        if pool:
            sampled.append(pool.pop(random.randrange(len(pool))))
        else:
            cats.remove(cat)
            continue
        i += 1

    out_fields = ["app_name", "category", "evidence_url"] + CHECK_FIELDS + \
                 ["human_verdict_auth_method", "human_verdict_self_serve",
                  "human_verdict_api_surface", "human_verdict_mcp_exists",
                  "human_verdict_buildability_verdict", "human_notes"]

    with open("verify_sheet.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        for r in sampled:
            row = {k: r.get(k, "") for k in ["app_name", "category", "evidence_url"] + CHECK_FIELDS}
            for field in CHECK_FIELDS:
                row[f"human_verdict_{field}"] = ""  # fill: Correct / Wrong
            row["human_notes"] = ""
            writer.writerow(row)

    print(f"Wrote verify_sheet.csv with {len(sampled)} apps across "
          f"{len(set(r['category'] for r in sampled))} categories.")
    print("Fill in the human_verdict_* columns by hand, then run --score.")


def score(path):
    if not Path("verify_sheet.csv").exists():
        print("Run --sample first.")
        return
    rows = load_rows("verify_sheet.csv")
    total, correct = 0, 0
    field_totals = defaultdict(lambda: [0, 0])  # field -> [correct, total]
    misses = []

    for r in rows:
        for field in CHECK_FIELDS:
            verdict = r.get(f"human_verdict_{field}", "").strip()
            if not verdict:
                continue  # not yet checked
            total += 1
            field_totals[field][1] += 1
            if verdict.lower() == "correct":
                correct += 1
                field_totals[field][0] += 1
            else:
                misses.append((r["app_name"], field, r[field], r.get("human_notes", "")))

    if total == 0:
        print("No human_verdict entries filled in yet.")
        return

    print(f"\n=== Accuracy on {path} ===")
    print(f"Overall: {correct}/{total} = {correct/total:.0%}\n")
    print("By field:")
    for field, (c, t) in field_totals.items():
        if t:
            print(f"  {field:22s} {c}/{t} = {c/t:.0%}")

    print("\nMisses (put these on the case-study page honestly):")
    for app, field, agent_answer, note in misses:
        print(f"  - {app}: {field} agent said '{agent_answer}' — {note}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--file", default="results_pass1.csv")
    args = ap.parse_args()

    if args.sample:
        sample()
    elif args.score:
        score(args.file)
    else:
        print("Use --sample first, then fill in verify_sheet.csv, then --score")

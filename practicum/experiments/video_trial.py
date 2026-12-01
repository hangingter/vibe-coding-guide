"""Analyze a two-arm video trial. Retain failed attempts and pair by prompt."""
import argparse
import csv
import json
import math
import random
import statistics

ARMS = ("direct", "storyboard")
OUTCOMES = ("usable", "unusable", "failed")


def p95(values):
    return sorted(values)[math.ceil(len(values) * 0.95) - 1] if values else None


def analyze(rows, seed=42):
    arms = {arm: {} for arm in ARMS}
    for row in rows:
        arm, prompt, outcome = row["arm"], row["prompt"].strip(), row["outcome"]
        if arm not in arms or not prompt or prompt in arms[arm] or outcome not in OUTCOMES:
            raise ValueError("each arm requires a unique prompt and known outcome")
        charge = int(row["charge_minor"])
        elapsed = float(row["elapsed_seconds"])
        score = int(row["score"]) if row["score"] else None
        if charge < 0 or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError("invalid charge or elapsed time")
        if (outcome == "failed" and score is not None
                or outcome != "failed" and (score is None or not 0 <= score <= 6)):
            raise ValueError("failed trials must have no score; other scores must be in 0..6")
        arms[arm][prompt] = (outcome, charge, elapsed, score)
    if not arms[ARMS[0]] or set(arms[ARMS[0]]) != set(arms[ARMS[1]]):
        raise ValueError("every input needs one recorded outcome per arm")

    overview = {}
    for arm, data in arms.items():
        alive = sum(outcome == "usable" for outcome, *_ in data.values())
        charge = sum(cost for _, cost, _, _ in data.values())
        overview[arm] = {"attempted": len(data), "usable": alive, "charged": charge,
                         "cost_per_usable": round(charge / alive, 2) if alive else None,
                         "p95_elapsed_seconds": p95([elapsed for _, _, elapsed, _ in data.values()])}

    paired = []
    failed = []
    for prompt in sorted(arms[ARMS[0]]):
        direct, storyboard = (arms[arm][prompt][-1] for arm in ARMS)
        if direct is None or storyboard is None:
            failed.append(prompt)
        else:
            paired.append(storyboard - direct)
    interval = None
    if len(paired) >= 2:
        rng = random.Random(seed)
        means = sorted(statistics.mean(rng.choices(paired, k=len(paired))) for _ in range(2000))
        interval = [means[49], means[1949]]
    return {"arms": overview, "paired_inputs": len(paired),
            "incomplete_inputs": failed, "mean_storyboard_minus_direct": statistics.mean(paired) if paired else None,
            "bootstrap_percentile_95": interval}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=argparse.FileType("r", encoding="utf-8"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    with args.csv_file as stream:
        try:
            data = analyze(csv.DictReader(stream), args.seed)
        except (KeyError, ValueError) as error:
            parser.error(str(error))
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()

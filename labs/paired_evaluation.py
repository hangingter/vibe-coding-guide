"""Analyze one paired numeric score per prompt with a seeded bootstrap."""
import argparse
import csv
import math
import random
import statistics


def load_differences(stream):
    by_prompt = {}
    reader = csv.DictReader(stream)
    if not {"prompt_id", "a", "b"}.issubset(reader.fieldnames or []):
        raise ValueError("expected CSV columns prompt_id,a,b")
    for row in reader:
        prompt = (row["prompt_id"] or "").strip()
        if not prompt or prompt in by_prompt:
            raise ValueError("each prompt_id must be present exactly once")
        a, b = float(row["a"] or "nan"), float(row["b"] or "nan")
        if not all(math.isfinite(score) and 0 <= score <= 6 for score in (a, b)):
            raise ValueError("each arm requires a finite score between 0 and 6")
        by_prompt[prompt] = b - a
    if len(by_prompt) < 2:
        raise ValueError("need at least two paired prompts")
    return list(by_prompt.values())


def estimate(differences, seed=42, draws=2000):
    rng = random.Random(seed)
    size = len(differences)
    means = sorted(statistics.mean(rng.choices(differences, k=size)) for _ in range(draws))
    return {
        "pairs": size,
        "mean_b_minus_a": statistics.mean(differences),
        "bootstrap_percentile_95": [means[int((draws - 1) * 0.025)],
                                    means[int((draws - 1) * 0.975)]],
        "wins_ties_losses": [sum(difference > 0 for difference in differences),
                             sum(difference == 0 for difference in differences),
                             sum(difference < 0 for difference in differences)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=argparse.FileType("r", encoding="utf-8"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    with args.csv_file as stream:
        try:
            differences = load_differences(stream)
        except ValueError as error:
            parser.error(str(error))
    for key, value in estimate(differences, args.seed).items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()

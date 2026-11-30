"""Seeded, finite queue simulation. Time is virtual, in seconds."""
import argparse
import csv
import heapq
import math
import random
import statistics
from pathlib import Path


def simulate(workers, capacity, arrivals, rate, mean_service, seed):
    rng = random.Random(seed)
    arrival_times = []
    now = 0.0
    for _ in range(arrivals):
        now += rng.expovariate(rate)
        arrival_times.append(now)

    # Each timestamp is when a worker becomes next available.
    worker_free = [0.0] * workers
    pending_starts = []
    for index, arrival in enumerate(arrival_times):
        service = rng.expovariate(1 / mean_service)
        while pending_starts and pending_starts[0] <= arrival:
            heapq.heappop(pending_starts)
        next_free = worker_free[0]
        if next_free > arrival and len(pending_starts) >= capacity:
            yield (index, arrival, None, None, "rejected")
            continue
        start = max(arrival, next_free)
        end = start + service
        heapq.heapreplace(worker_free, end)
        if start > arrival:
            heapq.heappush(pending_starts, start)
        yield (index, arrival, start, end, "accepted")


def percentile(values, proportion):
    if not values:
        return None
    return sorted(values)[math.ceil(len(values) * proportion) - 1]


def summarize(rows):
    accepted = [row for row in rows if row[4] == "accepted"]
    waits = [start - arrival for _, arrival, start, _, _ in accepted]
    totals = [end - arrival for _, arrival, _, end, _ in accepted]
    end_time = max(rows[-1][1], *(row[3] for row in accepted))
    return {
        "completed_per_second": len(accepted) / end_time,
        "wait_p50": statistics.median(waits) if waits else None,
        "wait_p95": percentile(waits, 0.95),
        "total_p95": percentile(totals, 0.95),
        "rejection_rate": 1 - len(accepted) / len(rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--capacity", type=int, default=20)
    parser.add_argument("--arrivals", type=int, default=400)
    parser.add_argument("--rate", type=float, default=0.6)
    parser.add_argument("--mean-service", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("queue.csv"))
    args = parser.parse_args()
    if min(args.workers, args.arrivals) < 1 or args.capacity < 0:
        parser.error("workers and arrivals must be positive, capacity nonnegative")
    if any(not math.isfinite(value) or value <= 0 for value in (args.rate, args.mean_service)):
        parser.error("rate and mean service must be finite and positive")
    rows = list(simulate(args.workers, args.capacity, args.arrivals, args.rate,
                         args.mean_service, args.seed))
    with args.output.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("id", "arrival", "start", "end", "status"))
        writer.writerows(rows)
    for name, value in summarize(rows).items():
        print(f"{name}: {value:.4f}" if value is not None else f"{name}: unavailable")


if __name__ == "__main__":
    main()

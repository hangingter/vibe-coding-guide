"""Open-loop workload for the local reference API. Records rejects and timeouts."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import ipaddress
import json
import math
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener
import uuid


def http(base, path, token, key=None):
    headers = {"Authorization": "Bearer " + token}
    data = None
    if key is not None:
        headers.update({"Content-Type": "application/json", "Idempotency-Key": key})
        data = json.dumps({"subject": "paper boat", "duration_seconds": 3,
                           "camera": "tracking"}).encode()
    request = Request(base + path, data=data, headers=headers)
    client = build_opener(ProxyHandler({}))
    try:
        with client.open(request, timeout=3) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def one(base, token, key, due, timeout, poll_interval):
    started = time.monotonic()
    row = {"key": key, "start_delay_s": started - due, "ack_s": "", "done_s": "",
           "http_status": "", "outcome": "transport_error"}
    try:
        code, payload = http(base, "/v1/jobs", token, key)
        row.update(http_status=code, ack_s=time.monotonic() - started)
        if code != 202:
            row["outcome"] = payload.get("code", "REJECTED")
            return row
        deadline = started + timeout
        while time.monotonic() < deadline:
            code, job = http(base, payload["status_url"], token)
            if code != 200:
                row["outcome"] = "poll_" + str(code)
                return row
            if job["status"] in {"succeeded", "failed", "review"}:
                row.update(outcome=job["status"], done_s=time.monotonic() - started)
                return row
            time.sleep(poll_interval)
        row["outcome"] = "observe_timeout"
    except (OSError, URLError, ValueError, KeyError):
        pass
    return row


def p95(values):
    return sorted(values)[math.ceil(len(values) * 0.95) - 1] if values else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8081")
    parser.add_argument("--rate", type=float, default=3.0)
    parser.add_argument("--jobs", type=int, default=18)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--poll", type=float, default=0.5)
    parser.add_argument("--output", type=Path, default=Path("load.csv"))
    args = parser.parse_args()
    base = urlsplit(args.base)
    try:
        is_local = base.hostname == "localhost" or ipaddress.ip_address(base.hostname or "").is_loopback
    except ValueError:
        is_local = False
    if not is_local or base.scheme != "http" or base.path not in ("", "/") or base.query or base.fragment:
        parser.error("use only the loopback address of your own practicum server")
    if not (1 <= args.jobs <= 120 and 0.1 <= args.rate <= 30 and 1 <= args.timeout <= 60 and 0.2 <= args.poll <= 2):
        parser.error("use rate 0.1–30, jobs 1–120, timeout 1–60, poll 0.2–2")
    begin = time.monotonic()
    prefix = uuid.uuid4().hex[:12]
    with ThreadPoolExecutor(max_workers=32) as executor:
        pending = []
        for index in range(args.jobs):
            due = begin + index / args.rate
            time.sleep(max(0.0, due - time.monotonic()))
            pending.append(executor.submit(one, args.base.rstrip("/"), "local-a",
                                           f"load-{prefix}-{index}", due, args.timeout, args.poll))
        rows = [future.result() for future in pending]
    with args.output.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=tuple(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    outcomes = {status: sum(row["outcome"] == status for row in rows)
                for status in sorted({row["outcome"] for row in rows})}
    print(json.dumps({"outcomes": outcomes,
                      "start_delay_p95_s": p95([row["start_delay_s"] for row in rows]),
                      "ack_p95_s": p95([row["ack_s"] for row in rows if row["ack_s"] != ""]),
                      "success_p95_s": p95([row["done_s"] for row in rows if row["outcome"] == "succeeded"])},
                     indent=2))


if __name__ == "__main__":
    main()

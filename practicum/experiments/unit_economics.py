"""Summarize a cohort in one currency using integer minor units."""
import argparse
import csv
import json

FIELDS = ("received", "refunded", "payment_fees", "vendor", "storage", "support")


def summarize(rows):
    expected_currency = None
    buyers = set()
    totals = dict.fromkeys(FIELDS, 0)
    delivered = 0
    for row in rows:
        if row["buyer"] in buyers or not row["buyer"].strip():
            raise ValueError("expected one row per buyer in the chosen window")
        buyers.add(row["buyer"])
        expected_currency = expected_currency or row["currency"]
        if not expected_currency or row["currency"] != expected_currency:
            raise ValueError("do not mix currencies in one cohort")
        for field in FIELDS:
            value = int(row[field])
            if value < 0:
                raise ValueError("money fields must be nonnegative; use refunded for returns")
            totals[field] += value
        delivered_count = int(row["delivered"])
        if delivered_count < 0:
            raise ValueError("delivered must be nonnegative")
        delivered += delivered_count
    if not buyers:
        raise ValueError("no cohort rows")
    net_receipts = totals["received"] - totals["refunded"]
    variable_cost = sum(totals[field] for field in ("payment_fees", "vendor", "storage", "support"))
    return {"currency": expected_currency, "buyers": len(buyers), "usable_videos": delivered,
            "net_receipts": net_receipts, "variable_cost": variable_cost,
            "contribution": net_receipts - variable_cost,
            "cost_per_usable": round(variable_cost / delivered, 2) if delivered else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=argparse.FileType("r", encoding="utf-8"))
    args = parser.parse_args()
    with args.csv_file as source:
        try:
            result = summarize(csv.DictReader(source))
        except (KeyError, ValueError) as error:
            parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

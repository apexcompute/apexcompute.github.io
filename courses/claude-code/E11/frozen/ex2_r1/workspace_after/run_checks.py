# Copyright (c) 2026 the course author. MIT License, see LICENSE in the materials package.
"""The full check: checks the stock table and stock.py one item at a time. Each item is slow on purpose (like the half-minute test run of a real project)."""
import os
import sys
import time

from stock import load_items, low_stock, out_of_stock, total_value

STEP_SECONDS = float(os.environ.get("CHECK_STEP_SECONDS", "5"))


def check(n, total, name, ok, detail):
    time.sleep(STEP_SECONDS)
    print(f"[{n}/{total}] {name} ... {'ok' if ok else 'FAILED'}")
    for line in detail:
        print(f"      {line}")
    return ok


items = load_items()
names = [i["name"] for i in items]
rows = [f"{i['name']}: qty={i['qty']} price={i['price']} reorder_at={i['reorder_at']}" for i in items]
checks = [
    ("csv_columns", len(items) == 5, rows),
    ("unique_names", len(set(names)) == len(names), [f"names: {', '.join(names)}"]),
    ("no_negative_qty", all(i["qty"] >= 0 for i in items), [f"{i['name']}: qty={i['qty']} >= 0" for i in items]),
    ("total_value", total_value(items) == 480.0,
     [f"{i['name']}: {i['qty']} x {i['price']} = {i['qty'] * i['price']}" for i in items]
     + [f"total_value = {total_value(items)}, expected 480.0"]),
    ("out_of_stock", out_of_stock(items) == ["glue"], [f"out_of_stock = {out_of_stock(items)}", "expected ['glue']"]),
    ("low_stock", low_stock(items) == ["notebook", "tape", "glue"],
     [f"low_stock = {low_stock(items)}", "expected ['notebook', 'tape', 'glue']"]),
]
t0 = time.time()
passed = sum(check(k, len(checks), *c) for k, c in enumerate(checks, 1))
failed = len(checks) - passed
print(f"{passed} passed, {failed} failed in {time.time() - t0:.1f}s")
sys.exit(1 if failed else 0)

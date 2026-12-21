import csv


def load_items(path="data/items.csv"):
    """Load inventory items from a CSV file into a list of dicts."""
    with open(path, encoding="utf-8") as f:
        return [
            {"name": r["name"], "qty": int(r["qty"]), "price": float(r["price"]),
             "reorder_at": int(r["reorder_at"])}
            for r in csv.DictReader(f)
        ]


def total_value(items):
    """Return the total inventory value (qty * price), rounded to 2 decimals."""
    return round(sum(i["qty"] * i["price"] for i in items), 2)


def low_stock(items):
    """Return names of items at or below their reorder threshold."""
    return [i["name"] for i in items if i["qty"] <= i["reorder_at"]]


def out_of_stock(items):
    """Return names of items with zero quantity."""
    return [i["name"] for i in items if i["qty"] == 0]

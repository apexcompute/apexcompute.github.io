import csv


def load_items(path="data/items.csv"):
    with open(path, encoding="utf-8") as f:
        return [
            {"name": r["name"], "qty": int(r["qty"]), "price": float(r["price"]),
             "reorder_at": int(r["reorder_at"])}
            for r in csv.DictReader(f)
        ]


def total_value(items):
    return round(sum(i["qty"] * i["price"] for i in items), 2)


def low_stock(items):
    return [i["name"] for i in items if i["qty"] <= i["reorder_at"]]


def out_of_stock(items):
    return [i["name"] for i in items if i["qty"] == 0]

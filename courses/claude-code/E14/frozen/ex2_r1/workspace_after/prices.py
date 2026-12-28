def total(items, tax_rate=0):
    """Sum of qty * price over a list of {"qty": int, "price": float}, with optional tax."""
    return round(sum(i["qty"] * i["price"] for i in items) * (1 + tax_rate), 2)

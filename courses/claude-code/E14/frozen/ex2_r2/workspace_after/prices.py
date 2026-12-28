def total(items, tax_rate=0):
    """Sum of qty * price over a list of {"qty": int, "price": float}, plus tax.

    tax_rate is a fraction (e.g. 0.08 for 8%); result = subtotal * (1 + tax_rate).
    """
    return round(sum(i["qty"] * i["price"] for i in items) * (1 + tax_rate), 2)


def format_price(amount):
    return f"${amount:.2f}"

"""Stock: how many are left, hold units when an order is placed, put them back on cancel, warn below 5 units."""

LOW_STOCK = 5           # fewer than 5 units left: time to restock


class Inventory:
    def __init__(self, stock: dict[str, int]):
        self.stock = dict(stock)        # sku -> units for sale
        self.reserved = {}              # order id -> {sku: units}

    def available(self, sku: str) -> int:
        return self.stock.get(sku, 0)

    def reserve(self, order_id: str, wants: dict[str, int]):
        """Hold the units an order needs; if any product is short, hold nothing and raise."""
        short = [s for s, n in wants.items() if self.available(s) < n]
        if short:
            raise ValueError(f"not enough stock: {', '.join(short)}")
        for s, n in wants.items():
            self.stock[s] -= n
        self.reserved[order_id] = dict(wants)

    def release(self, order_id: str):
        """Cancel an order: put the held units back."""
        for s, n in self.reserved.pop(order_id, {}).items():
            self.stock[s] += n

    def low_stock(self) -> list[str]:
        """Products to restock."""
        return sorted(s for s, n in self.stock.items() if n < LOW_STOCK)

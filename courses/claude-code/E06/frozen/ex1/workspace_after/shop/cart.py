"""Cart: add items, take them out, work out the subtotal and the total weight."""
from dataclasses import dataclass, field


@dataclass
class Item:
    sku: str            # product code
    name: str           # product name
    price: float        # unit price (dollars)
    weight_kg: float    # weight of one unit (kg)


@dataclass
class Cart:
    lines: dict = field(default_factory=dict)   # sku -> [Item, quantity]

    def add(self, item: Item, qty: int = 1):
        """Add qty units; adding the same product again adds to its quantity."""
        if qty <= 0:
            raise ValueError("quantity must be positive")
        if item.sku in self.lines:
            self.lines[item.sku][1] += qty
        else:
            self.lines[item.sku] = [item, qty]

    def remove(self, sku: str, qty: int = 1):
        """Take out qty units; when none are left, the line is removed."""
        if sku not in self.lines:
            raise KeyError(f"{sku} is not in the cart")
        self.lines[sku][1] -= qty
        if self.lines[sku][1] <= 0:
            del self.lines[sku]

    def subtotal(self) -> float:
        """Goods subtotal: unit price x quantity, added up, before any discount."""
        return round(sum(it.price * n for it, n in self.lines.values()), 2)

    def weight(self) -> float:
        """Total weight (kg), used for shipping."""
        return round(sum(it.weight_kg * n for it, n in self.lines.values()), 3)

    def count(self) -> int:
        """How many units in all."""
        return sum(n for _, n in self.lines.values())

    def is_empty(self) -> bool:
        return not self.lines

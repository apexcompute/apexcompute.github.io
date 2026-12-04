"""Orders: from a cart, work out what to pay (discount + shipping), hold stock, make an order id."""
import itertools

from .pricing import best_price
from .shipping import shipping_fee

_seq = itertools.count(1)


def place_order(cart, inventory, region: str, is_member: bool = False) -> dict:
    """Place one order and return its details. An empty cart raises an error."""
    if cart.is_empty():
        raise ValueError("the cart is empty")
    subtotal = cart.subtotal()
    paid_goods, promo = best_price(subtotal, is_member)
    fee = shipping_fee(paid_goods, cart.weight(), region)
    order_id = f"A{next(_seq):05d}"
    inventory.reserve(order_id, {sku: n for sku, (_, n) in cart.lines.items()})
    return {
        "order_id": order_id,
        "subtotal": subtotal,           # goods subtotal
        "promo": promo,                 # which discount was used
        "goods": paid_goods,            # goods amount after the discount
        "shipping": fee,                # shipping fee
        "total": round(paid_goods + fee, 2),
        "region": region,
    }


def cancel_order(order: dict, inventory):
    """Cancel an order: put its held stock back."""
    inventory.release(order["order_id"])

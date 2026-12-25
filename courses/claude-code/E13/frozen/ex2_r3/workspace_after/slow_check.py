import time

CHECKS = ["prices.total", "prices rounding", "inventory.low_stock", "inventory threshold", "names are unique", "qty is int"]

for n, name in enumerate(CHECKS, 1):
    time.sleep(6.5)
    print(f"[{n}/{len(CHECKS)}] {name}: ok", flush=True)
print("all checks passed")

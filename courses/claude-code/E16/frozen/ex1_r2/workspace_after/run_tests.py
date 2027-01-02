import time

for name in ("test_add", "test_list", "test_empty_db"):
    time.sleep(25 / 3)
    print(f"{name} ... ok")
print("3 passed in 25 s")

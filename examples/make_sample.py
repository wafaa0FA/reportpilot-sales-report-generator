"""Regenerates examples/sales_2025.csv (deterministic synthetic sales, 1,200 rows incl. a few bad rows)."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(12)
products = {"Laptop Pro": ("Electronics", 1200), "Wireless Mouse": ("Accessories", 25), "Monitor 27in": ("Electronics", 320),
            "USB-C Dock": ("Accessories", 140), "Office Chair": ("Furniture", 210), "Standing Desk": ("Furniture", 480),
            "Webcam HD": ("Accessories", 70), "Noise Headset": ("Electronics", 180)}
regions = ["North", "South", "East", "West"]
with open(Path(__file__).parent / "sales_2025.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Order Date", "Product", "Category", "Region", "Customer", "Quantity", "Unit Price", "Revenue"])
    for i in range(1200):
        d = date(2025, 1, 1) + timedelta(days=int(rng.triangular(0, 364, 300)))
        p = rng.choice(list(products)); cat, price = products[p]
        q = rng.randint(1, 5); up = round(price * rng.uniform(0.9, 1.1), 2)
        w.writerow([d.isoformat(), p, cat, rng.choice(regions), f"Customer {rng.randint(1, 120):03d}", q, up, f"{q * up:.2f}"])
    w.writerow(["not-a-date", "Laptop Pro", "Electronics", "North", "Customer 001", 1, 1200, "1200.00"])
    w.writerow(["2025-06-01", "Webcam HD", "Accessories", "East", "Customer 002", 1, 70, "n/a"])
print("ok")

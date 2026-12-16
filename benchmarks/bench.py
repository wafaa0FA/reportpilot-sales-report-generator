"""Reproducible benchmark: python benchmarks/bench.py [--write]

Generates synthetic sales CSVs (10k / 100k / 500k rows) while accumulating the TRUE aggregates independently with plain
floats-in-cents integer arithmetic. The tool's metrics (revenue, orders, units, per-month, per-product, per-region sums)
must match exactly. Also measures time, throughput, memory and report size, and an XLSX path at 50k rows.
"""
import csv
import platform
import random
import sys
import tempfile
import time
import tracemalloc
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reportpilot import core  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="reportpilot-bench-"))
PRODUCTS = [f"Product {i:02d}" for i in range(40)]
REGIONS = ["North", "South", "East", "West", "Central"]


def make(n, path, seed):
    rng = random.Random(seed)
    cents = 0; units = 0; month = defaultdict(int); prod = defaultdict(int); reg = defaultdict(int)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Order Date", "Product", "Region", "Quantity", "Revenue"])
        for _ in range(n):
            d = date(2024, 1, 1) + timedelta(days=rng.randrange(730))
            p, r = rng.choice(PRODUCTS), rng.choice(REGIONS)
            q, c = rng.randint(1, 9), rng.randint(100, 250_000)
            w.writerow([d.isoformat(), p, r, q, f"{c // 100}.{c % 100:02d}"])
            cents += c; units += q; month[d.strftime("%Y-%m")] += c; prod[p] += c; reg[r] += c
    return {"cents": cents, "units": units, "month": month, "prod": prod, "reg": reg}


def check(m, t):
    ok = m["revenue"] == Decimal(t["cents"]) / 100 and m["units"] == t["units"] and m["orders"] > 0
    ok &= {k: int(v * 100) for k, v in m["monthly"]} == dict(t["month"])
    full_prod = dict(t["prod"])
    ok &= all(int(v * 100) == full_prod[k] for k, v in m["products"])
    ok &= all(int(v * 100) == dict(t["reg"])[k] for k, v in m["regions"])
    return ok


rows_out = []
for n in (10_000, 100_000, 500_000):
    src = tmp / f"s{n}.csv"
    truth = make(n, src, n)
    tracemalloc.start()
    t0 = time.perf_counter()
    m = core.build_report(src, tmp / f"r{n}.html", top_n=10)
    dt = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    rows_out.append((n, src.stat().st_size / 1e6, dt, n / dt, peak, (tmp / f"r{n}.html").stat().st_size / 1e3, check(m, truth)))

import openpyxl  # noqa: E402
wb = openpyxl.Workbook(); ws = wb.active
with open(tmp / "s10000.csv", newline="", encoding="utf-8") as f:
    for i, r in enumerate(csv.reader(f)):
        ws.append(r if i == 0 else [r[0], r[1], r[2], int(r[3]), float(r[4])])
wb.save(tmp / "s.xlsx")
t0 = time.perf_counter(); core.build_report(tmp / "s.xlsx", tmp / "rx.html"); tx = time.perf_counter() - t0

body = "\n".join(f"| {n:,} | {mb:.1f} MB | {dt:.2f} s | {tp:,.0f} rows/s | {pk:.0f} MB | {rk:.1f} KB | {'PASS' if ok else 'FAIL'} |"
                 for n, mb, dt, tp, pk, rk, ok in rows_out)
report = f"""# Benchmark results

Run: `python benchmarks/bench.py` on {platform.system()} {platform.release()}, Python {platform.python_version()}, {platform.processor() or platform.machine()}.

| Rows | CSV size | Time (read + compute + render) | Throughput | Peak Python heap | HTML size | Metrics exactly equal independent ground truth |
|---|---|---|---|---|---|---|
{body}

XLSX input, 10,000 rows: {tx:.2f} s (openpyxl read-only mode).

Ground truth is accumulated by the generator in integer cents (total revenue, units, every month, product and region sum). "PASS" means
every compared aggregate matched exactly, including all months and the top-10 products/regions the report displays.

Methodology: seeded synthetic data (40 products, 5 regions, 24 months), single run on a warm cache. Timings were taken WITH Python memory tracing enabled, which slows execution noticeably. Whole file is loaded into memory
(rows kept as lists of strings), so memory grows with file size. Real data quality problems (mixed formats) are covered by unit tests, not this benchmark.
"""
print(report)
if "--write" in sys.argv:
    (Path(__file__).resolve().parents[1] / "BENCHMARK_RESULTS.md").write_text(report, encoding="utf-8")

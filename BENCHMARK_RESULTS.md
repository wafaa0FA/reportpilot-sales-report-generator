# Benchmark results

Run: `python benchmarks/bench.py` on Windows 11, Python 3.13.17, Intel64 Family 6 Model 183 Stepping 1, GenuineIntel.

| Rows | CSV size | Time (read + compute + render) | Throughput | Peak Python heap | HTML size | Metrics exactly equal independent ground truth |
|---|---|---|---|---|---|---|
| 10,000 | 0.4 MB | 0.69 s | 14,512 rows/s | 6 MB | 9.1 KB | PASS |
| 100,000 | 3.9 MB | 11.29 s | 8,854 rows/s | 56 MB | 9.1 KB | PASS |
| 500,000 | 19.3 MB | 62.88 s | 7,951 rows/s | 278 MB | 9.2 KB | PASS |

XLSX input, 10,000 rows: 0.85 s (openpyxl read-only mode).

Ground truth is accumulated by the generator in integer cents (total revenue, units, every month, product and region sum). "PASS" means
every compared aggregate matched exactly, including all months and the top-10 products/regions the report displays.

Methodology: seeded synthetic data (40 products, 5 regions, 24 months), single run on a warm cache. Timings were taken WITH Python memory tracing enabled, which slows execution noticeably. Whole file is loaded into memory
(rows kept as lists of strings), so memory grows with file size. Real data quality problems (mixed formats) are covered by unit tests, not this benchmark.

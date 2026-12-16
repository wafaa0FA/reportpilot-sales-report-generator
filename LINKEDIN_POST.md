Every month someone exports a sales sheet and rebuilds the same pivot tables and charts by hand. I built ReportPilot to make that a single command.

It reads a CSV or Excel file, detects the columns (or takes a --map override), computes revenue, orders, average order value, monthly trend, growth and top products/categories/regions, and writes one self-contained HTML file with inline SVG charts. No JavaScript, no network, nothing to host. Rows it cannot parse are skipped and listed in the report, and all values are HTML-escaped. An optional MCP server writes only a new .html file inside folders you allow.

Measured on my machine (Windows 11, Python 3.13), checked against ground truth accumulated independently by the data generator:
- 10k / 100k / 500k synthetic sales rows: every total, month, product and region figure matched exactly
- 500,000 rows in 63 s in the saved run (about 8,000 rows/s, timed with memory tracing on; an earlier run took 30 s, so expect noisy timings), 278 MB peak Python heap
- The report itself stays around 9 KB

Limits: first sheet only, one currency symbol, whole file in memory, static charts. The benchmark uses synthetic data.

Try it: `python -m reportpilot demo`

Repo: [GitHub URL placeholder]

#Python #Reporting #DataAnalytics #Automation #OpenSource

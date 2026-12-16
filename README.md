# ReportPilot — Automated Business Report Generator

Turn a sales CSV or Excel file into a **single self-contained HTML report**: revenue, orders, average order value, units, monthly trend, best/weakest month, month-over-month growth, and top products / categories / regions / customers, with inline SVG charts. No JavaScript, no external files, no network. Open it in any browser, email it, or print it to PDF.

![report](docs/report.png)
*Screenshot of the real generated HTML report (rendered with headless Edge) from the bundled synthetic sample. `python -m reportpilot demo` prints the console summary.*

## Install and run
```bash
git clone <repo-url> && cd ReportPilot
python -m pip install -e .
python -m reportpilot demo
```
```bash
reportpilot report sales.xlsx -o report.html --currency "$" --title "Q3 Sales"
reportpilot report sales.csv --map revenue="Net Sales" date="Invoice Day"   # when headers are unusual
reportpilot report eu_sales.csv --dayfirst --top 15
reportpilot stats sales.csv                                                  # metrics as JSON
```

## Input
Columns are detected by name (case/space-insensitive): **date** (`date, order_date, invoice_date, ...`), **revenue** (`revenue, total, amount, sales, ...`) *or* **quantity × unit_price**, and optional **product, category, region, customer, quantity**. Override any with `--map field=Column`. Bad rows (unparsable date/amount) are skipped and listed in a *Data notes* section of the report, never silently dropped.

```mermaid
flowchart LR
  I[CSV / XLSX] --> R[read rows] --> M[map columns] --> C[compute metrics: Decimal arithmetic]
  C --> H[escape + render HTML + inline SVG charts]
  C --> S[stats JSON]
  H --> O[(report.html)]
```

## Optional MCP server (stdio)
```bash
pip install -e ".[mcp]"
reportpilot-mcp --allow ~/data
```
Tools: `sales_metrics` (read-only) and `generate_report` (writes one new `.html` in allowed directories; refuses to overwrite unless `overwrite=true`). Works without any AI assistant.

## Limitations
- First sheet only for Excel; one currency (you choose the symbol, no conversion). Amounts use Decimal; both `1,234.50` and `1.234,50` are understood.
- Dates: ISO, `mm/dd/yyyy`, `dd-Mon-yyyy` and similar; `dd/mm/yyyy` needs `--dayfirst`.
- Whole file is loaded in memory (about 278 MB peak Python heap for 500,000 rows). Charts are static (no interactivity). Report text is English.
- Refunds/negative rows are included in totals as given.
- HTML values are escaped, so product names containing markup are shown as text.

## Tests and benchmark
```bash
python -m pip install -e ".[dev]"     # test dependencies (pytest, mcp)
python -m pytest -q          # 16 tests
python benchmarks/bench.py --write
```
See [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md): computed metrics are compared with independently accumulated ground truth at 10k, 100k and 500k rows.

License: MIT

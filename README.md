# ReportPilot — Automated Business Report Generator

[![CI](https://github.com/wafaa0FA/reportpilot-sales-report-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/wafaa0FA/reportpilot-sales-report-generator/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

Turn a sales CSV or Excel file into a **single self-contained HTML report**: revenue, orders, average order value, units, monthly trend, best/weakest month, month-over-month growth, and top products / categories / regions / customers, with inline SVG charts. No JavaScript, no external files, no network. Open it in any browser, email it, or print it to PDF.

![report](docs/report.png)
*Screenshot of the real generated HTML report (rendered with headless Edge) from the bundled synthetic sample. `python -m reportpilot demo` prints the console summary.*

## Install and run
```bash
git clone https://github.com/wafaa0FA/reportpilot-sales-report-generator.git && cd reportpilot-sales-report-generator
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

### MCP client configuration
Install the package with its MCP extra into the Python your client will use (`python -m pip install -e ".[mcp]"`), then register the server. `python -m reportpilot.mcp_server` works on Windows, macOS and Linux without relying on PATH.

**Claude Desktop** (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "reportpilot": {
      "command": "python",
      "args": ["-m", "reportpilot.mcp_server", "--allow", "/path/to/folder"]
    }
  }
}
```
**Claude Code:** `claude mcp add reportpilot -- python -m reportpilot.mcp_server --allow /path/to/folder`

Any other stdio MCP client takes the same command and arguments. Use an absolute path to the right interpreter (for example your virtual environment's `python`) if `python` is not the one with ReportPilot installed. `--allow` may be repeated; `REPORTPILOT_ALLOWED_DIRS` (path-separator list) is an alternative. With no allowed directory the server refuses every path.

**What was verified** (real stdio sessions, see `tests/test_mcp.py`): the server starts, tools are discovered, tools return structured results on the bundled sample data, paths outside the allowed directories are refused with a readable reason and no side effect. `sales_metrics` is read-only; `generate_report` refuses to overwrite an existing file.

## Limitations
- First sheet only for Excel; one currency (you choose the symbol, no conversion). Amounts use Decimal; both `1,234.50` and `1.234,50` are understood.
- Dates: ISO, `mm/dd/yyyy`, `dd-Mon-yyyy` and similar; `dd/mm/yyyy` needs `--dayfirst`.
- Whole file is loaded in memory (about 278 MB peak Python heap for 500,000 rows). Charts are static (no interactivity). Report text is English.
- Refunds/negative rows are included in totals as given.
- HTML values are escaped, so product names containing markup are shown as text.

## Platform support
GitHub Actions installs the package, runs the test suite and runs the demo on **Ubuntu, Windows and macOS** with **Python 3.10, 3.12 and 3.13** (9 jobs) on every push; all 9 jobs passed on the commit that added this section (Ubuntu 17 passed, Windows 17 passed, macOS 17 passed). The CI badge at the top shows the current status. Other Python versions and operating-system releases were not tested.

## Tests and benchmark
```bash
python -m pip install -e ".[dev]"     # test dependencies (pytest, mcp)
python -m pytest -q          # 16 tests
python benchmarks/bench.py --write
```
See [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md): computed metrics are compared with independently accumulated ground truth at 10k, 100k and 500k rows.

License: MIT

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import core

SAMPLE = Path(__file__).resolve().parents[2] / "examples" / "sales_2025.csv"


def _summary(m):
    print(f"Revenue {m['revenue']:,.2f} over {m['orders']:,} orders (AOV {m['aov']:,.2f}); {m['start']} to {m['end']}")
    print(f"Best month {m['best_month'][0]} ({m['best_month'][1]:,.2f}); top product {m['products'][0][0] if m['products'] else '-'}")
    for why, n in m["skipped"].items():
        print(f"  note: {n} row(s) skipped ({why})")


def _mapping(a):
    out = {}
    for kv in a.map or []:
        if "=" not in kv:
            raise core.ReportError(f"--map expects field=Column, got {kv!r}")
        k, v = kv.split("=", 1)
        if k not in core.ALIASES:
            raise core.ReportError(f"unknown field {k!r}; fields: {', '.join(core.ALIASES)}")
        out[k] = v
    return out


def cmd_report(a) -> int:
    out = Path(a.output or Path(a.file).with_suffix(".html"))
    if out.exists() and not a.overwrite:
        print(f"error: {out} exists (use --overwrite)", file=sys.stderr)
        return 2
    m = core.build_report(a.file, out, a.title, a.currency, _mapping(a), a.dayfirst, a.top)
    _summary(m)
    print(f"Report written: {out}")
    return 0


def cmd_stats(a) -> int:
    h, rows = core.read_rows(a.file)
    m = core.compute(h, rows, core.map_columns(h, _mapping(a)), a.dayfirst)
    print(json.dumps({k: (str(v) if not isinstance(v, (list, dict, int, type(None))) else v) for k, v in m.items()
                      if k in ("revenue", "orders", "aov", "units", "rows_used", "rows_total", "skipped")}, indent=2, default=str))
    return 0


def cmd_demo(a) -> int:
    if not SAMPLE.is_file():
        print("examples/sales_2025.csv not found (run from a source checkout)", file=sys.stderr)
        return 2
    out = Path(tempfile.mkdtemp(prefix="reportpilot-demo-")) / "sales_report.html"
    m = core.build_report(SAMPLE, out, "Demo Sales Report 2025", "$")
    _summary(m)
    print(f"Report written: {out}  ({out.stat().st_size:,} bytes, open it in a browser)")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="reportpilot", description="Sales CSV/Excel to an HTML report.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("file"); sp.add_argument("--map", nargs="+", metavar="FIELD=COLUMN", help="override column detection")
        sp.add_argument("--dayfirst", action="store_true", help="also accept dd/mm/yyyy dates")

    r = sub.add_parser("report", help="write an HTML report"); common(r)
    r.add_argument("-o", "--output"); r.add_argument("--title"); r.add_argument("--currency", default="")
    r.add_argument("--top", type=int, default=10); r.add_argument("--overwrite", action="store_true"); r.set_defaults(fn=cmd_report)
    s = sub.add_parser("stats", help="print key metrics as JSON"); common(s); s.set_defaults(fn=cmd_stats)
    d = sub.add_parser("demo"); d.set_defaults(fn=cmd_demo)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except core.ReportError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

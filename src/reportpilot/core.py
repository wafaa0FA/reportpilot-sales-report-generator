"""ReportPilot engine: load sales data, compute metrics, render a self-contained HTML report (inline SVG charts)."""
from __future__ import annotations

import csv
import html
import io
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

ALIASES = {
    "date": ["date", "order_date", "orderdate", "invoice_date", "sale_date", "day", "timestamp"],
    "product": ["product", "item", "sku", "product_name", "description"],
    "category": ["category", "product_category", "type", "group"],
    "region": ["region", "country", "state", "city", "territory", "store"],
    "customer": ["customer", "client", "customer_name", "account"],
    "quantity": ["quantity", "qty", "units", "units_sold", "count"],
    "unit_price": ["unit_price", "price", "unitprice", "price_each"],
    "revenue": ["revenue", "total", "amount", "sales", "net_sales", "line_total", "total_price", "subtotal"],
}
DATE_FMTS = ["%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d-%b-%Y", "%b %d, %Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"]


class ReportError(Exception):
    pass


def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_")


def read_rows(path) -> tuple[list[str], list[list[str]]]:
    p = Path(path)
    if not p.is_file():
        raise ReportError(f"file not found: {p}")
    ext = p.suffix.lower()
    if ext in (".csv", ".tsv", ".txt"):
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
    elif ext in (".xlsx", ".xlsm"):
        import openpyxl
        try:
            wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        except Exception as e:
            raise ReportError(f"cannot open workbook: {e}") from e
        rows = [["" if v is None else (v.date().isoformat() if isinstance(v, datetime) else str(v)) for v in r]
                for r in wb.worksheets[0].iter_rows(values_only=True)]
        wb.close()
    else:
        raise ReportError(f"unsupported format {ext!r}; use .csv or .xlsx")
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ReportError("file has no data rows")
    return [h.strip() for h in rows[0]], rows[1:]


def map_columns(headers: list[str], overrides: dict[str, str] | None = None) -> dict[str, int]:
    norm = [_norm(h) for h in headers]
    m: dict[str, int] = {}
    for field, names in ALIASES.items():
        for n in (_norm((overrides or {}).get(field, "")),) if overrides and field in overrides else names:
            if n in norm:
                m[field] = norm.index(n)
                break
        else:
            if overrides and field in overrides:
                raise ReportError(f"column {overrides[field]!r} (for {field}) not found; columns: {', '.join(headers)}")
    if "date" not in m:
        raise ReportError(f"no date column found; columns: {', '.join(headers)}. Use --map date=<column>")
    if "revenue" not in m and not ("quantity" in m and "unit_price" in m):
        raise ReportError("need a revenue column, or both quantity and unit_price. Use --map revenue=<column>")
    return m


def _money(s: str) -> Decimal | None:
    s = re.sub(r"[^\d.,\-()]", "", s)
    if not s:
        return None
    neg = s.startswith("(") or s.startswith("-")
    s = s.strip("()-")
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{1,2}$", s) else s.replace(",", "")
    try:
        v = Decimal(s)
    except InvalidOperation:
        return None
    return -v if neg else v


def _date(s: str, dayfirst: bool) -> date | None:
    s = s.strip()
    for f in DATE_FMTS + (["%d/%m/%Y"] if dayfirst else []):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def compute(headers, rows, mapping, dayfirst=False, top_n=10) -> dict:
    g = lambda r, k: (r[mapping[k]].strip() if k in mapping and mapping[k] < len(r) else "")  # noqa: E731
    total = Decimal(0); orders = 0; units = Decimal(0)
    by_month, by_product, by_cat, by_region, by_cust = (defaultdict(Decimal) for _ in range(5))
    dmin = dmax = None
    skipped: dict[str, int] = defaultdict(int)
    for r in rows:
        d = _date(g(r, "date"), dayfirst)
        if d is None:
            skipped["unparsable date"] += 1; continue
        if "revenue" in mapping:
            rev = _money(g(r, "revenue"))
        else:
            q, up = _money(g(r, "quantity")), _money(g(r, "unit_price"))
            rev = q * up if q is not None and up is not None else None
        if rev is None:
            skipped["unparsable amount"] += 1; continue
        q = _money(g(r, "quantity")) if "quantity" in mapping else None
        total += rev; orders += 1
        if q is not None:
            units += q
        by_month[d.strftime("%Y-%m")] += rev
        for key, dct in (("product", by_product), ("category", by_cat), ("region", by_region), ("customer", by_cust)):
            if key in mapping:
                dct[g(r, key) or "(blank)"] += rev
        dmin = d if dmin is None or d < dmin else dmin
        dmax = d if dmax is None or d > dmax else dmax
    if orders == 0:
        raise ReportError("no valid rows: " + ", ".join(f"{v} {k}" for k, v in skipped.items()))
    months = sorted(by_month)
    growth = [(m, (by_month[m] - by_month[p]) / by_month[p] * 100 if by_month[p] else None) for p, m in zip(months, months[1:])]
    top = lambda dct: sorted(dct.items(), key=lambda kv: -kv[1])[:top_n]  # noqa: E731
    return {"rows_total": len(rows), "rows_used": orders, "skipped": dict(skipped), "revenue": total, "orders": orders,
            "units": units if "quantity" in mapping else None, "aov": total / orders, "start": dmin, "end": dmax,
            "monthly": [(m, by_month[m]) for m in months], "growth": growth,
            "best_month": max(by_month.items(), key=lambda kv: kv[1]), "worst_month": min(by_month.items(), key=lambda kv: kv[1]),
            "products": top(by_product), "categories": top(by_cat), "regions": top(by_region), "customers": top(by_cust)}


# ---------- rendering ----------
def _fmt(v, cur="") -> str:
    return f"{cur}{v:,.2f}"


def svg_bars(items, width=560, bar_h=22, color="#2563eb") -> str:
    if not items:
        return ""
    mx = max(float(v) for _, v in items) or 1
    h = bar_h * len(items) + 8
    out = [f'<svg viewBox="0 0 {width} {h}" role="img" aria-label="bar chart" width="100%">']
    for i, (k, v) in enumerate(items):
        y = i * bar_h + 4
        w = max(1, (float(v) / mx) * (width - 270)) if v > 0 else 1
        out.append(f'<text x="0" y="{y + 15}" font-size="12" fill="#334155">{html.escape(str(k)[:28])}</text>'
                   f'<rect x="190" y="{y + 3}" width="{w:.1f}" height="{bar_h - 8}" fill="{color}" rx="2"/>'
                   f'<text x="{190 + w + 6:.1f}" y="{y + 15}" font-size="11" fill="#475569">{float(v):,.0f}</text>')
    return "".join(out) + "</svg>"


def svg_line(points, width=720, height=220, color="#059669") -> str:
    if len(points) < 2:
        return svg_bars(points) if points else ""
    vals = [float(v) for _, v in points]
    lo, hi = min(0.0, min(vals)), max(vals) or 1
    px = lambda i: 50 + i * (width - 70) / (len(points) - 1)  # noqa: E731
    py = lambda v: height - 30 - (v - lo) / ((hi - lo) or 1) * (height - 60)  # noqa: E731
    pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(vals))
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="line chart" width="100%">',
           f'<line x1="50" y1="{py(lo):.1f}" x2="{width - 20}" y2="{py(lo):.1f}" stroke="#cbd5e1"/>',
           f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"/>']
    step = max(1, len(points) // 8)
    for i, (m, v) in enumerate(points):
        out.append(f'<circle cx="{px(i):.1f}" cy="{py(float(v)):.1f}" r="3" fill="{color}"/>')
        if i % step == 0:
            out.append(f'<text x="{px(i):.1f}" y="{height - 10}" font-size="10" text-anchor="middle" fill="#475569">{html.escape(m)}</text>')
    out.append(f'<text x="4" y="{py(hi) + 4:.1f}" font-size="10" fill="#475569">{hi:,.0f}</text>')
    return "".join(out) + "</svg>"


def render_html(m: dict, title="Sales Report", currency="", source="") -> str:
    e = html.escape
    kpi = lambda label, val: f'<div class="kpi"><div class="v">{e(val)}</div><div class="l">{e(label)}</div></div>'  # noqa: E731
    k = [kpi("Revenue", _fmt(m["revenue"], currency)), kpi("Orders", f"{m['orders']:,}"), kpi("Avg order value", _fmt(m["aov"], currency))]
    if m["units"] is not None:
        k.append(kpi("Units", f"{m['units']:,.0f}"))
    sections = []
    sections.append(f"<h2>Monthly revenue</h2>{svg_line(m['monthly'])}")
    g = ", ".join(f"{e(mo)}: {gr:+.1f}%" for mo, gr in m["growth"] if gr is not None)
    sections.append(f"<p>Best month <b>{e(m['best_month'][0])}</b> ({_fmt(m['best_month'][1], currency)}), "
                    f"weakest <b>{e(m['worst_month'][0])}</b> ({_fmt(m['worst_month'][1], currency)}).</p>"
                    f"<details><summary>Month-over-month growth</summary><p>{g or 'n/a'}</p></details>")
    for label, key in (("Top products", "products"), ("By category", "categories"), ("By region", "regions"), ("Top customers", "customers")):
        if m[key]:
            share = "".join(f"<tr><td>{e(str(n))}</td><td class='n'>{_fmt(v, currency)}</td><td class='n'>{float(v / m['revenue'] * 100):.1f}%</td></tr>" for n, v in m[key])
            sections.append(f"<h2>{label}</h2>{svg_bars(m[key])}<table><tr><th>Name</th><th>Revenue</th><th>Share</th></tr>{share}</table>")
    notes = "".join(f"<li>{n} row(s) skipped: {e(why)}</li>" for why, n in m["skipped"].items())
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><style>
body{{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:920px;margin:2rem auto;padding:0 1rem;color:#0f172a}}
h1{{margin-bottom:.2rem}} .sub{{color:#64748b;margin-top:0}} .kpis{{display:flex;gap:1rem;flex-wrap:wrap;margin:1.2rem 0}}
.kpi{{flex:1;min-width:150px;background:#f1f5f9;border-radius:10px;padding:1rem}} .kpi .v{{font-size:1.5rem;font-weight:700}} .kpi .l{{color:#64748b;font-size:.85rem}}
table{{border-collapse:collapse;width:100%;margin:.6rem 0}} th,td{{border-bottom:1px solid #e2e8f0;padding:.35rem .5rem;text-align:left}} .n{{text-align:right}}
h2{{margin-top:2rem;border-bottom:2px solid #e2e8f0;padding-bottom:.2rem}} footer{{color:#94a3b8;font-size:.8rem;margin-top:2rem}}
</style></head><body><h1>{e(title)}</h1>
<p class="sub">{e(str(m['start']))} to {e(str(m['end']))} &middot; {m['rows_used']:,} of {m['rows_total']:,} rows used{' &middot; ' + e(source) if source else ''}</p>
<div class="kpis">{''.join(k)}</div>{''.join(sections)}
{'<h2>Data notes</h2><ul>' + notes + '</ul>' if notes else ''}
<footer>Generated locally by ReportPilot. Figures are computed from the supplied file only.</footer></body></html>"""


def build_report(src, out, title=None, currency="", mapping=None, dayfirst=False, top_n=10) -> dict:
    headers, rows = read_rows(src)
    m = compute(headers, rows, map_columns(headers, mapping), dayfirst, top_n)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(m, title or f"Sales report: {Path(src).stem}", currency, Path(src).name), encoding="utf-8")
    return m

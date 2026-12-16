from decimal import Decimal as D

import pytest

from reportpilot import core
from reportpilot.cli import main

CSV = """Date,Product,Category,Region,Qty,Price,Total
2025-01-05,Widget,Tools,North,2,10.00,20.00
2025-01-20,Gadget,Tools,South,1,30.00,30.00
2025-02-03,Widget,Tools,North,5,10.00,50.00
2025-03-09,Gizmo,Toys,East,1,100.00,100.00
"""


@pytest.fixture
def csvfile(tmp_path):
    p = tmp_path / "s.csv"; p.write_text(CSV); return p


def test_metrics_exact(csvfile):
    h, rows = core.read_rows(csvfile)
    m = core.compute(h, rows, core.map_columns(h))
    assert m["revenue"] == D("200.00") and m["orders"] == 4 and m["aov"] == D("50") and m["units"] == D("9")
    assert m["monthly"] == [("2025-01", D("50.00")), ("2025-02", D("50.00")), ("2025-03", D("100.00"))]
    assert m["best_month"] == ("2025-03", D("100.00")) and m["growth"][1][1] == pytest.approx(100.0)
    assert m["products"][0] == ("Gizmo", D("100.00")) and dict(m["categories"]) == {"Tools": D("100.00"), "Toys": D("100.00")}


def test_revenue_from_qty_times_price(tmp_path):
    p = tmp_path / "s.csv"; p.write_text("date,qty,unit_price\n2025-01-01,3,2.50\n")
    h, rows = core.read_rows(p)
    assert core.compute(h, rows, core.map_columns(h))["revenue"] == D("7.50")


@pytest.mark.parametrize("s,v", [("$1,234.50", "1234.50"), ("1.234,50", "1234.50"), ("(10.00)", "-10.00"), ("12,5", "12.5")])
def test_money(s, v):
    assert core._money(s) == D(v)


def test_bad_rows_skipped_and_reported(tmp_path):
    p = tmp_path / "s.csv"; p.write_text("date,revenue\n2025-01-01,10\nnope,5\n2025-01-02,abc\n")
    h, rows = core.read_rows(p)
    m = core.compute(h, rows, core.map_columns(h))
    assert m["rows_used"] == 1 and m["skipped"] == {"unparsable date": 1, "unparsable amount": 1}


def test_column_errors_and_overrides(tmp_path):
    p = tmp_path / "s.csv"; p.write_text("when,how_much\n2025-01-01,10\n")
    h, rows = core.read_rows(p)
    with pytest.raises(core.ReportError, match="no date column"):
        core.map_columns(h)
    assert core.map_columns(h, {"date": "when", "revenue": "how_much"}) == {"date": 0, "revenue": 1}
    with pytest.raises(core.ReportError, match="not found"):
        core.map_columns(h, {"date": "zzz"})
    with pytest.raises(core.ReportError, match="revenue"):
        core.map_columns(["date", "x"])


def test_all_rows_bad_and_empty(tmp_path):
    p = tmp_path / "s.csv"; p.write_text("date,revenue\nx,y\n")
    h, rows = core.read_rows(p)
    with pytest.raises(core.ReportError, match="no valid rows"):
        core.compute(h, rows, core.map_columns(h))
    (tmp_path / "e.csv").write_text("date,revenue\n")
    with pytest.raises(core.ReportError):
        core.read_rows(tmp_path / "e.csv")
    with pytest.raises(core.ReportError):
        core.read_rows(tmp_path / "missing.csv")


def test_dayfirst_dates(tmp_path):
    p = tmp_path / "s.csv"; p.write_text("date,revenue\n25/12/2025,10\n")
    h, rows = core.read_rows(p)
    with pytest.raises(core.ReportError):
        core.compute(h, rows, core.map_columns(h), dayfirst=False)
    assert core.compute(h, rows, core.map_columns(h), dayfirst=True)["end"].isoformat() == "2025-12-25"


def test_xlsx_input(tmp_path):
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["Date", "Product", "Revenue"]); ws.append(["2025-01-01", "A", 10]); ws.append(["2025-02-01", "B", 5.5])
    wb.save(tmp_path / "s.xlsx")
    h, rows = core.read_rows(tmp_path / "s.xlsx")
    assert core.compute(h, rows, core.map_columns(h))["revenue"] == D("15.5")


def test_html_is_escaped_and_self_contained(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text('date,product,revenue\n2025-01-01,"<script>alert(1)</script>",10\n2025-02-01,B,20\n')
    out = tmp_path / "r.html"
    core.build_report(p, out, title="<b>x</b>")
    t = out.read_text(encoding="utf-8")
    assert "<script>" not in t and "&lt;script&gt;" in t and "&lt;b&gt;x&lt;/b&gt;" in t
    assert "<svg" in t and "http://" not in t.replace("http://www.w3.org", "") and "src=" not in t  # no external resources


def test_single_month_still_renders(tmp_path):
    p = tmp_path / "s.csv"; p.write_text("date,revenue\n2025-01-01,10\n2025-01-02,5\n")
    core.build_report(p, tmp_path / "r.html")
    assert "<svg" in (tmp_path / "r.html").read_text()


def test_cli(csvfile, tmp_path, capsys):
    out = tmp_path / "o.html"
    assert main(["report", str(csvfile), "-o", str(out), "--currency", "$"]) == 0
    assert "$200.00" in out.read_text()
    assert main(["report", str(csvfile), "-o", str(out)]) == 2
    assert main(["report", str(csvfile), "-o", str(out), "--overwrite"]) == 0
    assert main(["stats", str(csvfile)]) == 0
    assert main(["report", str(csvfile), "--map", "bogus=x", "--overwrite"]) == 2
    assert main(["demo"]) == 0

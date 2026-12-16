"""Optional MCP server (stdio): pip install "reportpilot[mcp]"; run `reportpilot-mcp --allow DIR`.

sales_metrics is read-only; generate_report writes one NEW html file inside allowed directories (no overwrite unless overwrite=true).
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from . import core

ALLOWED: list[Path] = []


def _check(path: str) -> Path:
    p = Path(path).resolve()
    if not ALLOWED:
        raise ValueError("no allowed directories configured (use --allow)")
    if not any(p == r or r in p.parents for r in ALLOWED):
        raise PermissionError(f"{p} is outside the authorized directories")
    return p


def _plain(m: dict) -> dict:
    return {"revenue": str(m["revenue"]), "orders": m["orders"], "average_order_value": str(round(m["aov"], 2)),
            "units": None if m["units"] is None else str(m["units"]), "period": [str(m["start"]), str(m["end"])],
            "rows_used": m["rows_used"], "rows_total": m["rows_total"], "skipped": m["skipped"],
            "monthly": [[k, str(v)] for k, v in m["monthly"]], "top_products": [[k, str(v)] for k, v in m["products"]],
            "by_category": [[k, str(v)] for k, v in m["categories"]], "by_region": [[k, str(v)] for k, v in m["regions"]]}


def sales_metrics(path: str, day_first: bool = False, mapping: dict[str, str] | None = None) -> dict:
    """Compute revenue, orders, AOV, monthly trend and top products/categories/regions from a CSV/XLSX file."""
    h, rows = core.read_rows(_check(path))
    return _plain(core.compute(h, rows, core.map_columns(h, mapping), day_first))


def generate_report(path: str, output: str, title: str | None = None, currency: str = "", day_first: bool = False,
                    overwrite: bool = False, mapping: dict[str, str] | None = None) -> dict:
    """Write a self-contained HTML report (inline SVG charts). Refuses to overwrite unless overwrite=true."""
    src, out = _check(path), _check(output)
    if out.suffix.lower() != ".html":
        raise ValueError("output must end in .html")
    if out.exists() and not overwrite:
        raise FileExistsError(f"{out} exists; pass overwrite=true")
    m = core.build_report(src, out, title, currency, mapping, day_first)
    return {"written": str(out), **_plain(m)}


def _safe(fn):
    """Report the real reason a tool failed (e.g. 'outside the authorized directories') instead of a generic error."""
    import functools
    try:
        from mcp.server.fastmcp.exceptions import ToolError
    except ImportError:
        from mcp.server.mcpserver.exceptions import ToolError

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ToolError:
            raise
        except Exception as e:  # noqa: BLE001 - deliberately broad: every failure becomes a readable tool error
            raise ToolError(f"{type(e).__name__}: {e}") from None
    return wrapper


def main() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        from mcp.server.mcpserver import MCPServer as FastMCP
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow", action="append", default=[])
    a = ap.parse_args()
    env = [x for x in os.environ.get("REPORTPILOT_ALLOWED_DIRS", "").split(os.pathsep) if x]
    ALLOWED[:] = [Path(x).resolve() for x in a.allow + env]
    mcp = FastMCP("reportpilot")
    for fn in (sales_metrics, generate_report):
        mcp.tool()(_safe(fn))
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

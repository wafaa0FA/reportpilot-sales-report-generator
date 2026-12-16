import asyncio
import sys

import pytest

from reportpilot import mcp_server as m


def test_tools_and_scope(tmp_path, tmp_path_factory):
    m.ALLOWED[:] = [tmp_path.resolve()]
    try:
        (tmp_path / "s.csv").write_text("date,revenue,product\n2025-01-01,10,A\n2025-02-01,20,B\n")
        r = m.sales_metrics(str(tmp_path / "s.csv"))
        assert r["revenue"] == "30" and r["orders"] == 2
        out = tmp_path / "r.html"
        assert m.generate_report(str(tmp_path / "s.csv"), str(out))["written"] == str(out.resolve())
        with pytest.raises(FileExistsError):
            m.generate_report(str(tmp_path / "s.csv"), str(out))
        with pytest.raises(ValueError):
            m.generate_report(str(tmp_path / "s.csv"), str(tmp_path / "r.txt"))
        other = tmp_path_factory.mktemp("o") / "x.csv"; other.write_text("a")
        with pytest.raises(PermissionError):
            m.sales_metrics(str(other))
    finally:
        m.ALLOWED.clear()


def test_stdio_handshake(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "reportpilot.mcp_server", "--allow", str(tmp_path)])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return {t.name for t in (await s.list_tools()).tools}

    assert asyncio.run(run()) == {"sales_metrics", "generate_report"}


def test_tool_errors_carry_the_reason():
    """mcp 2.x reports only 'Error executing tool X' unless the failure is a ToolError; _safe keeps the real reason visible to clients."""
    import pytest
    from reportpilot.mcp_server import _safe

    def boom():
        raise PermissionError("/data is outside the authorized directories")
    with pytest.raises(Exception, match="PermissionError: /data is outside the authorized directories"):
        _safe(boom)()
    assert _safe(lambda: 5)() == 5

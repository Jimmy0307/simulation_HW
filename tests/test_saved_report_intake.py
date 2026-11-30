"""All fixtures synthetic; no real-company game data in the public repository."""
from __future__ import annotations

from marketplace_sim.saved_report_intake import audit_saved_reports, parse_saved_html


def _table(title: str, header: str, rows: str, *, caption: str = "") -> str:
    return (f"<html><head><title>{title}</title></head><body>"
            f"<h2>Quarter Menu - Quarter 4</h2><h1>{title}</h1>"
            f"<table><caption>{caption}</caption><tr>{header}</tr>{rows}</table></body></html>")


def _sale_table(total: bool = True) -> str:
    hdr = ("<th>Brand</th><th>Net<br>Demand</th><th>Lost Sales Due<br>to Stock-outs</th>"
           "<th>Units<br>Sold</th><th>Sales<br>Revenue</th><th>Rebates</th>"
           "<th>Cost of<br>Goods Sold</th><th>Gross<br>Margin</th>")
    row = "<tr><td>SampleBike</td><td>8</td><td>1</td><td>7</td><td>700</td><td>0</td><td>400</td><td>300</td></tr>"
    rows = row + ("<tr><td>Total</td><td>8</td><td>1</td><td>7</td><td>700</td><td>0</td>"
                  "<td>400</td><td>300</td></tr>" if total else "")
    return f"<table><tr>{hdr}</tr>{rows}</table>"


def test_heading_beats_filename_and_missing_is_not_zero() -> None:
    bad = _table("Cash Flow", "<th>Quarter 1</th>", "<tr><td>123</td></tr>")
    got = parse_saved_html(bad, "Income Statement")
    assert got["status"] == "wrong_page"
    assert got["actual"] == "Cash Flow"
    assert got["tables"] == []
    empty = parse_saved_html("<h1>Income Statement</h1><table><tr><td>No data</td></tr></table>",
                             "Income Statement")
    assert empty["status"] == "missing_data"


def test_linebreak_headers_and_prior_quarter_label() -> None:
    text = ('<h2>Quarter Menu - Quarter 4</h2><h1>Sales</h1>'
            '<div>Results of the previous quarter (Quarter 3).</div>'
            + _sale_table())
    result = parse_saved_html(text, "Sales")
    assert result["status"] == "parsed"
    assert result["selected_ui_quarter"] == 4
    assert result["settled_quarter"] == 3
    assert result["quarter_basis"] == "report_caption"
    assert result["tables"][0][0]["Units Sold"] == "7"


def test_cross_report_arithmetic_with_synthetic_values() -> None:
    sales = '<h1>Sales</h1>' + _sale_table()
    demand = _table("Demand and Ill Will",
                     "<th>Brand</th><th>Generated Demand</th><th>Ill Will Penalty in Units</th><th>Net Demand</th>",
                     "<tr><td>SampleBike</td><td>10</td><td>2</td><td>8</td></tr>"
                     "<tr><td>Total</td><td>10</td><td>2</td><td>8</td></tr>")
    bal = _table("Balance Sheet",
                  "<th></th><th>Quarter 1</th>",
                  "<tr><td>Cash</td><td>500</td></tr>"
                  "<tr><td>= Total Assets</td><td>1,000</td></tr>"
                  "<tr><td>= Total Debt and Equity</td><td>1,000</td></tr>")
    result = audit_saved_reports({"Sales.html": sales, "Demand and Ill Will.html": demand,
                                  "Balance Sheet.html": bal})
    assert result["fail_count"] == 0
    assert result["pass_count"] > 0
    assert "Income Statement.html" in result["missing_files"]
    assert "cash" not in result


def test_failed_accounting_check_is_detected() -> None:
    bad = '<h1>Sales</h1>' + _sale_table().replace('>300</td>', '>400</td>')
    result = audit_saved_reports({"Sales.html": bad})
    assert result["fail_count"] == 1
    assert any("gross_margin_SampleBike" == x["name"] and x["status"] == "fail"
               for x in result["checks"])

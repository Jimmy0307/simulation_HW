"""Read-only intake and accounting checks for browser-saved Marketplace HTML.

This is not the game's PHP backend, not a demand estimator, and never makes
network requests. Store all parsed company values in a PRIVATE workspace;
only synthetic fixtures and generic code belong in a public repository.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Mapping

REPORT_FILES: dict[str, str] = {
    "Balance Sheet.html": "Balance Sheet",
    "Cash Flow.html": "Cash Flow",
    "Income Statement.html": "Income Statement",
    "Sales.html": "Sales",
    "Market Share.html": "Market Share",
    "Demand and Ill Will.html": "Demand and Ill Will",
    "Balanced Scorecard.html": "Balanced Scorecard",
    "Cumulative Balanced Scorecard.html": "Cumulative Balanced Scorecard",
    "Players' Standings.html": "Players' Standings",
}
REQUIRED_HEADERS: dict[str, set[str]] = {
    "Balance Sheet": {"Quarter 1", "Cash", "= Total Assets", "= Total Debt and Equity"},
    "Cash Flow": {"Quarter 1"},
    "Income Statement": {"Quarter 1"},
    "Sales": {"Brand", "Net Demand", "Units Sold", "Sales Revenue", "Cost of Goods Sold", "Gross Margin"},
    "Market Share": {"Market"},
    "Demand and Ill Will": {"Brand", "Generated Demand", "Ill Will Penalty in Units", "Net Demand"},
    "Balanced Scorecard": {"Average", "Manufacturing Productivity"},
    "Cumulative Balanced Scorecard": {"Average", "Cumulative Total Performance"},
    "Players' Standings": {"Company Name", "Cumulative Total Performance"},
}


class _TableReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[str, str]] = []
        self.tables: list[list[list[str]]] = []
        self._skip: list[str] = []
        self._heading_tag: str | None = None
        self._heading_buf: list[str] = []
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell_buf: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip.append(tag)
        if self._skip:
            return
        if tag in ("h1", "h2"):
            self._heading_tag, self._heading_buf = tag, []
        elif tag == "br" and self._cell_buf is not None:
            self._cell_buf.append(" ")
        elif tag == "table" and self._table is None:
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell_buf = []

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._heading_tag is not None:
            self._heading_buf.append(data)
        if self._cell_buf is not None:
            self._cell_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._skip:
            if tag == self._skip[-1]:
                self._skip.pop()
            return
        if tag in ("td", "th") and self._cell_buf is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell_buf).split()))
            self._cell_buf = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            if self._row:
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None
        elif tag == self._heading_tag:
            self.headings.append((tag, " ".join("".join(self._heading_buf).split())))
            self._heading_tag = None


def _num(value: str) -> Decimal | None:
    value = value.strip().replace(",", "").replace("$", "").replace("%", "")
    if not value or value in ("-", "N/A"):
        return None
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _rows(table: list[list[str]]) -> list[dict[str, str]]:
    if not table:
        return []
    columns = table[0]
    if len(columns) != len(set(columns)):
        return []
    return [dict(zip(columns, line)) for line in table[1:] if len(line) == len(columns)]


def parse_saved_html(content: str, expected: str) -> dict[str, Any]:
    """Validate an actual DOM heading and relevant tables; never trust a filename alone."""
    if expected not in REQUIRED_HEADERS:
        raise ValueError(f"Unknown report type: {expected}")
    reader = _TableReader()
    reader.feed(content)
    h1 = [text for kind, text in reader.headings if kind == "h1"]
    actual = h1[0] if h1 else None
    quarter_match = next((re.search(r"Quarter Menu\s*-\s*Quarter\s*(\d+)", text)
                          for kind, text in reader.headings if kind == "h2"
                          and re.search(r"Quarter Menu\s*-\s*Quarter\s*(\d+)", text)), None)
    selected = int(quarter_match.group(1)) if quarter_match else None
    if actual != expected:
        return {"status": "wrong_page", "expected": expected, "actual": actual,
                "selected_ui_quarter": selected, "tables": []}
    relevant = []
    for table in reader.tables:
        if not table:
            continue
        vocabulary = {cell for line in table[:min(len(table), 16)] for cell in line}
        if REQUIRED_HEADERS[expected] <= vocabulary:
            relevant.append(table)
    if not relevant:
        return {"status": "missing_data", "expected": expected, "actual": actual,
                "selected_ui_quarter": selected, "tables": []}
    observed_quarters = sorted({int(m.group(1)) for table in relevant for line in table[:1]
                                for cell in line if (m := re.fullmatch(r"Quarter\s+(\d+)", cell))})
    settled_match = re.search(r"Results of the previous quarter\s*\(Quarter\s*(\d+)\)", content, re.I)
    settled = int(settled_match.group(1)) if settled_match else (max(observed_quarters) if observed_quarters else None)
    return {"status": "parsed", "expected": expected, "actual": actual,
            "selected_ui_quarter": selected,
            "settled_quarter": settled,
            "quarter_basis": "report_caption" if settled_match else ("table_column" if observed_quarters else "unknown"),
            "latest_column_quarter": max(observed_quarters) if observed_quarters else None,
            "tables": [_rows(t) for t in relevant]}


def _check_money(a: Decimal | None, b: Decimal | None, tolerance: Decimal) -> bool:
    return a is not None and b is not None and abs(a - b) <= tolerance


def audit_saved_reports(pages: Mapping[str, str]) -> dict[str, Any]:
    """Cross-check sales, generated demand, and balance sheet with no invented missing statements.

    The output includes private brand and financial data; caller must protect it.
    """
    parsed = {name: parse_saved_html(html, expected) for name, expected in REPORT_FILES.items()
              if (html := pages.get(name)) is not None}
    checks: list[dict[str, Any]] = []

    def check(label: str, good: bool, detail: str) -> None:
        checks.append({"name": label, "status": "pass" if good else "fail", "detail": detail})

    balance = parsed.get("Balance Sheet.html", {})
    if balance.get("status") == "parsed":
        # Balance sheet rows are keyed by an empty leading column.
        lookup = {row.get("", ""): row for row in balance["tables"][0]}
        for column in ("Quarter 1", "Quarter 2", "Quarter 3", "Quarter 4", "Quarter 5"):
            if column in lookup.get("= Total Assets", {}):
                check(f"balance_{column}", _check_money(_num(lookup["= Total Assets"][column]),
                    _num(lookup.get("= Total Debt and Equity", {}).get(column,"")), Decimal("1")),
                    "Assets must equal debt plus equity")
    sales = parsed.get("Sales.html", {})
    demand = parsed.get("Demand and Ill Will.html", {})
    if sales.get("status") == "parsed":
        summary = {r["Brand"]: r for r in sales["tables"][0]}
        for brand, row in summary.items():
            if brand == "Total":
                continue
            net, lost, sold = (_num(row.get(x,"")) for x in ("Net Demand", "Lost Sales Due to Stock-outs", "Units Sold"))
            check(f"sales_units_{brand}", net is not None and lost is not None and sold is not None
                  and net - lost == sold, "Net demand - lost sales = units sold")
            rev, rebates, cogs, margin = (_num(row.get(x,"")) for x in
                                          ("Sales Revenue", "Rebates", "Cost of Goods Sold", "Gross Margin"))
            check(f"gross_margin_{brand}", None not in (rev,rebates,cogs,margin)
                  and _check_money(rev - rebates - cogs, margin, Decimal("1")),
                  "Revenue - rebates - COGS = gross margin")
        if len(sales["tables"]) >= 3:
            for field in ("Net Demand", "Lost Sales Due to Stock-outs", "Units Sold", "Sales Revenue", "Gross Margin"):
                sums = [_num(t[-1].get(field,"")) if t else None for t in sales["tables"][:3]]
                tolerance = Decimal("2") if field in ("Sales Revenue", "Gross Margin") else Decimal("0")
                check(f"channel_total_{field}", None not in sums and _check_money(sums[0], sums[1]+sums[2], tolerance),
                      "Total channels = store + web (rounding tolerance for currency)")
    if demand.get("status") == "parsed":
        demand_rows = {r["Brand"]: r for r in demand["tables"][0]}
        for brand, row in demand_rows.items():
            generated, penalty, net = (_num(row.get(x,"")) for x in
                                       ("Generated Demand", "Ill Will Penalty in Units", "Net Demand"))
            check(f"illwill_{brand}", None not in (generated,penalty,net) and generated - penalty == net,
                  "Generated - ill will = net demand")
            if sales.get("status") == "parsed":
                sale_row = {r["Brand"]: r for r in sales["tables"][0]}.get(brand)
                check(f"demand_vs_sales_{brand}", sale_row is not None and net == _num(sale_row.get("Net Demand","")),
                      "Demand and Sales must agree on brand net demand")
    missing = [name for name in REPORT_FILES if name not in parsed]
    unusable = [name for name, item in parsed.items() if item["status"] != "parsed"]
    return {"schema": "marketplace-sim/saved-html-audit@1", "reports": parsed,
            "checks": checks, "pass_count": sum(x["status"] == "pass" for x in checks),
            "fail_count": sum(x["status"] == "fail" for x in checks),
            "missing_files": missing, "unusable_files": unusable,
            "note": "Selected UI quarter is not settled-performance quarter; infer only from a dated report header."}


def audit_html_directory(directory: Path) -> dict[str, Any]:
    return audit_saved_reports({name: (directory / name).read_text(encoding="utf-8", errors="replace")
                                for name in REPORT_FILES if (directory / name).is_file()})

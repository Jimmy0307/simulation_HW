# Saved HTML performance-report intake

Browser-saved Marketplace performance pages are snapshots, not live game data. This workflow ingests the pages locally and checks the underlying HTML **heading and data tables** rather than trusting the filename.

## Usage

```bash
mpsim snapshot-intake --dir evidence/private/q3_saved_pages --out evidence/private/q3_snapshot_audit.json
```

The output contains private brand, sales, and balance sheet amounts. Keep **both the saved HTML and JSON under a `private` path**. Do not commit them, session identifiers, HAR/REA, credentials, game company names, or private parameter packs to a public repository. The importer uses the Python standard library and performs no network requests.

## Evidence and quality gates

- `wrong_page`: the actual H1 page title differs from the expected report. A saved filename alone is not evidence.
- `missing_data`: the correct page heading exists, but the expected data headers are absent; **missing is not zero**.
- `parsed`: the report has the expected heading and tables, but accounting checks are still required.
- A game screen may show **Quarter 4 navigation** while stating that the results are for **the previous quarter, Quarter 3**. The importer stores both `selected_ui_quarter` and `settled_quarter` from an explicit report caption or historical quarter columns. It does not promote navigation quarter to settled actuals.

If present, checks include:

1. Balance Sheet equality for historical quarter columns
2. Sales: net demand less stockouts equals units sold (per brand)
3. Sales: revenue less rebates and COGS equals gross margin (per brand)
4. Store plus web equals total company Sales, subject to small currency rounding
5. Demand and Ill Will: generated demand less penalty equals net demand
6. Demand and Sales net demand agrees across reports

A cross-report **PASS** is a consistency result for available columns, **not** a held-out simulation accuracy result. Do not confuse actual sales with market's generated demand, and do not infer factory capacity/OT or product price elasticities from sales outcomes alone.

## Q3 actuals → Q4

Use this import as the first step for Q3 actuals observed from Q4 reports. For a true Q3 backtest, also obtain the **exact submitted Q3 decisions, previous quarter's state, full Income Statement, Cash Flow, Market Share, and factory cost/OT output**. The existing `mpsim reconcile` command still requires game view data from REA/HAR and a submitted plan.

The model's initial fixed capacity must be reloaded from the current period; do not carry Q2's two-printer / 16-units-per-day assumption into Q4.

## Development and release checks

```bash
pytest -q tests/test_saved_report_intake.py
pytest -q
python scripts/publication_gate.py
```

Only the isolated snapshot-intake tests have been run in the local validation environment. The full repository test suite, GitHub CI and public-release checks must pass before promotion to the default branch. Synthetic HTML alone is committed; real report pages are **not** included.

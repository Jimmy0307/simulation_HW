# Q4 investment planning: finance and production guardrails

This module supports decision rehearsal, not game writes, a reverse-engineered PHP implementation, or a forecast of the game's scorecard.

Bank cash, certificates of deposit, and expected investor equity are separate resources. Do not spend expected equity before Finance confirms it was received. A commitment envelope retains both a minimum bank balance and a separate downside operating buffer. It is **not** a substitute for the game's 25% / 50% / 100% official Pro Forma cash simulation.

## Public functions

The standard-library module marketplace_sim.q4_investment provides:
- funding_envelope(Funding): commitment ceiling excluding CD and unconfirmed equity
- evaluate_commitments(...): compare operator-supplied category budgets with confirmed and prospective funding
- capital_bridge(...): check prior net assets + purchases - depreciation = later net assets; this does NOT prove printer count or activation
- capacity_scenarios(...): forecast regular-hours capacity using activated printers, daily output, working days, worker productivity, and an optional buffer; this is not the overtime/cost optimizer

Use existing mpsim factory and private observed OperatingCapacity points to compare production costs and actual overtime. Use official Production Simulation to validate the decision.

## Private local run

Save your own input as evidence/private/q4_investment_input.json and run:

    python -m marketplace_sim.q4_investment --input evidence/private/q4_investment_input.json --out evidence/private/q4_investment_assessment.json

Illustrative SYNTHETIC data only (not a real company's finances):

    {
      "funding": {
        "bank_cash": 100000, "locked_deposit": 10000,
        "expected_new_equity": 250000, "equity_received": false,
        "minimum_cash": 20000, "downside_operating_buffer": 30000
      },
      "factory": {
        "printers_owned": 2, "daily_capacity_per_printer": 8,
        "workdays": 65, "productivity_fraction": 0.7,
        "buffer_fraction": 0.1
      },
      "scenarios": {"base": 400, "growth": 600},
      "allocations": {"research": 45000, "distribution": 30000}
    }

The equity_received field is a required boolean. Expected equity remains scenario-only until actually received. Private packs, report captures, credentials, proprietary costs, actual financial estimates, and team decision values belong in ignored private folders only, never in the public repository.

## Plan approval conditions

1. Check ACTIVE printer count and fixed capacity. A purchase in one quarter does not necessarily mean the equipment is activated immediately.
2. Check Sales demand, worker productivity percent, and regular-hour capacity at several scenarios. A manufacturing productivity SCORE is not a production labor percent.
3. Use the official Production Simulation for overtime (0–4h authorization), paid overtime actually worked, idle cost and lost sales.
4. Use ONLY purchases and marketing options offered by the game's current Q4 menus, honoring advertising, outlet, staffing and capex limits. Capitalizable equipment and expensed R&D have different P&L effects.
5. Confirm the 25% / 50% / 100% Pro Forma bank cash and no emergency borrowing before approving capital commitments.
6. Do not claim a scorecard improvement or ROI from higher spending alone. Reconcile after settlement.

Run the synthetic tests with pytest -q tests/test_q4_investment.py. The complete repository test suite and the publication/security gate must pass before merging.

"""Evidence-bound investment envelope and production-capacity planning.

Pure standard-library planning: never reads Marketplace PHP or mutates game data.
The caller controls verified funding, printer inventory, and operating assumptions.
Do not commit company-specific plan inputs or outputs to a public repository.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping


def _money(value: Any, name: str) -> Decimal:
    try:
        v = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as e:
        raise ValueError(f"{name}: invalid money amount") from e
    if not v.is_finite() or v < 0:
        raise ValueError(f"{name}: finite nonnegative amount required")
    return v


def _positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name}: positive integer required")
    return value


@dataclass(frozen=True)
class Funding:
    bank_cash: Decimal
    locked_deposit: Decimal
    expected_new_equity: Decimal
    equity_received: bool
    minimum_cash: Decimal
    downside_operating_buffer: Decimal

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "Funding":
        flag = raw["equity_received"]
        if not isinstance(flag, bool):
            raise ValueError("equity_received must be a boolean (not a guess)")
        return cls(*(_money(raw[key], key) for key in (
            "bank_cash", "locked_deposit", "expected_new_equity")),
            flag, _money(raw["minimum_cash"], "minimum_cash"),
            _money(raw["downside_operating_buffer"], "downside_operating_buffer"))


def funding_envelope(funding: Funding) -> dict[str, str | bool]:
    """An *upper bound* for new commitments, not an official Pro Forma result.

    Locked certificates of deposit cannot silently fund immediate expenses.
    Expected equity must be explicitly confirmed to be spendable.
    """
    protected = funding.minimum_cash + funding.downside_operating_buffer
    confirmed = funding.expected_new_equity if funding.equity_received else Decimal(0)
    spendable = max(Decimal(0), funding.bank_cash + confirmed - protected)
    prospective = max(Decimal(0), funding.bank_cash + funding.expected_new_equity - protected)
    return {
        "bank_cash_before": str(funding.bank_cash),
        "locked_deposit_excluded": str(funding.locked_deposit),
        "protected_cash": str(protected),
        "equity_confirmed": funding.equity_received,
        "max_new_commitments_now": str(spendable),
        "max_new_commitments_if_equity_received": str(prospective),
        "scenario_only_not_official_pro_forma": True,
    }


def capacity_scenarios(
    demand_by_scenario: Mapping[str, int], *, printers_owned: int,
    daily_capacity_per_printer: int, workdays: int, productivity_fraction: float,
    buffer_fraction: float = 0.0,
) -> list[dict[str, Any]]:
    """Regular-hour demand check. OT is *not* assumed free or mechanically fixed.

    Inputs must reflect *activated* printers, not equipment merely ordered.
    """
    _positive_int(printers_owned, "printers_owned")
    _positive_int(daily_capacity_per_printer, "daily_capacity_per_printer")
    _positive_int(workdays, "workdays")
    if not (0 < productivity_fraction <= 1) or not math.isfinite(productivity_fraction):
        raise ValueError("productivity_fraction must be (0, 1]")
    if not (0 <= buffer_fraction < 1) or not math.isfinite(buffer_fraction):
        raise ValueError("buffer_fraction must be [0, 1)")
    fixed_daily = printers_owned * daily_capacity_per_printer
    out = []
    for label, demand in demand_by_scenario.items():
        if isinstance(demand, bool) or not isinstance(demand, int) or demand < 0:
            raise ValueError(f"{label}: integer nonnegative demand required")
        target = demand * (1 + buffer_fraction)
        required_daily = math.ceil((target - 1e-10) / (workdays * productivity_fraction))
        scheduled_daily = min(required_daily, fixed_daily)
        regular_capacity = scheduled_daily * workdays * productivity_fraction
        out.append({
            "scenario": str(label), "forecast_units": demand,
            "buffered_target_units": round(target, 2),
            "owned_fixed_daily_units": fixed_daily,
            "required_daily_no_ot": required_daily,
            "scheduled_daily_within_owned_capacity": scheduled_daily,
            "regular_output_units_at_scheduled_daily": round(regular_capacity, 1),
            "regular_shortfall_at_fixed_max": round(max(0, target-fixed_daily*workdays*productivity_fraction), 1),
            "new_printers_needed_for_no_ot": max(0, math.ceil(required_daily/daily_capacity_per_printer) - printers_owned),
            "overtime_or_extra_equipment_may_be_needed": required_daily > fixed_daily,
            "not_an_official_demand_forecast": True,
        })
    return out


def capital_bridge(prior_net_assets: Any, later_net_assets: Any,
                   purchase_spending: Any, depreciation: Any) -> dict[str, str | bool]:
    """Asset roll-forward plausibility; does not prove number of printers or activation."""
    old = _money(prior_net_assets, "prior_net_assets")
    new = _money(later_net_assets, "later_net_assets")
    purchases = _money(purchase_spending, "purchase_spending")
    dep = _money(depreciation, "depreciation")
    residual = old + purchases - dep - new
    return {"expected_net_assets": str(old+purchases-dep),
            "observed_net_assets": str(new), "unexplained_difference": str(residual),
            "matches_rollforward": abs(residual) <= Decimal("1")}


def evaluate_commitments(funding: Funding, allocations: Mapping[str, Any]) -> dict[str, Any]:
    limits = funding_envelope(funding)
    amounts = {name: _money(amount, name) for name, amount in allocations.items()}
    total = sum(amounts.values(), Decimal(0))
    max_now = Decimal(str(limits["max_new_commitments_now"]))
    max_after = Decimal(str(limits["max_new_commitments_if_equity_received"]))
    return {"total_new_investment_commitments": str(total),
            "can_authorize_now": total <= max_now,
            "can_authorize_if_equity_received": total <= max_after,
            "unfunded_today": str(max(Decimal(0), total-max_now)),
            "protected_bank_cash_not_spent": limits["protected_cash"],
            "official_pro_forma_still_required": True}


def evaluate_document(raw: Mapping[str, Any]) -> dict[str, Any]:
    funding = Funding.from_mapping(raw["funding"])
    factory = raw["factory"]
    return {
        "schema": "marketplace-sim/q4-investment-assessment@1",
        "funding": funding_envelope(funding),
        "capacity": capacity_scenarios(raw["scenarios"],
            printers_owned=factory["printers_owned"],
            daily_capacity_per_printer=factory["daily_capacity_per_printer"],
            workdays=factory["workdays"],
            productivity_fraction=factory["productivity_fraction"],
            buffer_fraction=factory.get("buffer_fraction", 0.0)),
        "investment": evaluate_commitments(funding, raw.get("allocations", {})),
        "limits": ["Input must use actually activated equipment and confirmed funding",
                   "A production simulation must estimate overtime and idle capacity cost",
                   "Official cash-flow stress tests at 25/50/100% demand are required",
                   "No server writes, scorecard score forecast or causal ROI claim"],
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluate a private investment envelope and regular-hour capacity")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if "private" not in args.input.resolve().parts or "private" not in args.out.resolve().parts:
        parser.error("real game inputs and results must be kept under a 'private' directory")
    data = json.loads(args.input.read_text(encoding="utf-8"))
    result = evaluate_document(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Q4 investment assessment saved to private directory; official Pro Forma is still required")


if __name__ == "__main__":
    main()

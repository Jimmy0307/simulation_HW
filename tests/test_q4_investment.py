"""Synthetic tests; no company data, captured Marketplace data, or secrets."""
import pytest
from decimal import Decimal

from marketplace_sim.q4_investment import (
    Funding, funding_envelope, evaluate_commitments, capacity_scenarios,
    capital_bridge, evaluate_document,
)


def _funding(confirmed=False):
    return Funding.from_mapping(dict(bank_cash=1000, locked_deposit=100,
        expected_new_equity=2000, equity_received=confirmed,
        minimum_cash=300, downside_operating_buffer=200))


def test_funding_not_counted_before_confirmed():
    a=funding_envelope(_funding(False))
    assert Decimal(a['max_new_commitments_now']) == 500
    assert Decimal(a['max_new_commitments_if_equity_received']) == 2500
    assert a['locked_deposit_excluded'] == '100'


def test_funding_enabled_only_after_confirmation():
    a=funding_envelope(_funding(True))
    assert Decimal(a['max_new_commitments_now']) == 2500
    assert a['equity_confirmed'] is True


def test_commitments_fail_closed():
    no=evaluate_commitments(_funding(False), {'rd':600,'sales':100})
    yes=evaluate_commitments(_funding(True), {'rd':600,'sales':100})
    assert not no['can_authorize_now']
    assert yes['can_authorize_now']
    assert no['official_pro_forma_still_required']


def test_capacity_non_linear_equipment_constraint():
    a=capacity_scenarios({'low':200,'high':750},printers_owned=2,
        daily_capacity_per_printer=8,workdays=65,productivity_fraction=.7)
    assert a[0]['required_daily_no_ot']==5
    assert a[1]['owned_fixed_daily_units']==16
    assert a[1]['required_daily_no_ot']==17
    assert a[1]['new_printers_needed_for_no_ot']==1
    assert a[1]['overtime_or_extra_equipment_may_be_needed']


def test_buffer_increases_required_daily():
    a=capacity_scenarios({'base':260},printers_owned=2,
        daily_capacity_per_printer=8,workdays=65,productivity_fraction=.7,buffer_fraction=.2)
    assert a[0]['required_daily_no_ot']==7


def test_asset_bridge_is_only_plausibility():
    a=capital_bridge(1000, 1600, 700, 100)
    assert a['matches_rollforward']
    assert not capital_bridge(1000, 1400, 700, 100)['matches_rollforward']


def test_bad_inputs_rejected():
    with pytest.raises(ValueError):
        Funding.from_mapping(dict(bank_cash=100, locked_deposit=0,expected_new_equity=200,
               equity_received='yes',minimum_cash=20,downside_operating_buffer=10))
    with pytest.raises(ValueError):
        capacity_scenarios({'x':-1},printers_owned=2,daily_capacity_per_printer=8,
             workdays=65,productivity_fraction=.7)
    with pytest.raises(ValueError):
        capacity_scenarios({'x':10},printers_owned=2,daily_capacity_per_printer=8,
             workdays=65,productivity_fraction=1.2)


def test_evaluate_document():
    inp={'funding':{'bank_cash':500,'locked_deposit':20,'expected_new_equity':300,
        'equity_received':False,'minimum_cash':200,'downside_operating_buffer':100},
        'factory':{'printers_owned':2,'daily_capacity_per_printer':8,'workdays':65,
                   'productivity_fraction':.7},
        'scenarios':{'baseline':300},'allocations':{'project':180}}
    got=evaluate_document(inp)
    assert got['funding']['max_new_commitments_now']=='200'
    assert got['investment']['can_authorize_now']
    assert got['capacity'][0]['forecast_units']==300

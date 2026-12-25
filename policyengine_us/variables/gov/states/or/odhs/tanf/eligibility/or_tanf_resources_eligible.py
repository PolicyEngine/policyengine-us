from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.or.odhs.tanf.eligibility._financial_group import (
    excluded_from_financial_group,
)


class or_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=316195",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=311600",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0360.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/rules/461-110-0530.pdf#page=3",
        # PDF pages 14-15
        "https://ch461rules.odhs.oregon.gov/historical/461-110-0530_history.pdf#page=14",
        "https://ch461rules.odhs.oregon.gov/rules/461-140-0020.pdf#page=1",
    )
    documentation = (
        "From October 2017, supply spm_unit_cash_assets as available cash "
        "for the financial group if overriding individual balances."
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf.resources.limit
        # Count explicitly modeled liquid financial assets.
        countable_resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return countable_resources <= p.amount

    def formula_2017_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf.resources
        qualifies = spm_unit("or_tanf_qualifies_for_higher_resource_limit", period)
        limit = where(qualifies, p.limit.amount, p.limit.lower_amount)
        return _countable_resources(spm_unit, period, p) <= limit

    def formula_2023_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf.resources
        return _countable_resources(spm_unit, period, p) <= p.limit.amount


def _countable_resources(spm_unit, period, resources):
    cash_assets = _available_cash(spm_unit, period)
    vehicle_equity = spm_unit("or_tanf_financial_group_vehicle_equity", period)
    countable_vehicle_equity = max_(
        vehicle_equity - resources.vehicle_equity_exclusion, 0
    )
    return cash_assets + countable_vehicle_equity


def _available_cash(spm_unit, period):
    year = period.this_year
    if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
        return max_(spm_unit("spm_unit_cash_assets", year), 0)

    person = spm_unit.members
    excluded = excluded_from_financial_group(person, period)
    # A negative balance cannot reduce another available asset.
    balances = (
        max_(person("bank_account_assets", year), 0)
        + max_(person("stock_assets", year), 0)
        + max_(person("bond_assets", year), 0)
    )
    return spm_unit.sum(where(excluded, 0, balances))

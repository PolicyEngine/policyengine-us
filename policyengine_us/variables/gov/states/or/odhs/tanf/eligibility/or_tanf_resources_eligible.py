from policyengine_us.model_api import *


class or_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=316195",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=311600",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0360.pdf#page=1",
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
    cash_assets = max_(spm_unit("spm_unit_cash_assets", period.this_year), 0)
    vehicle_equity = spm_unit("or_tanf_financial_group_vehicle_equity", period)
    countable_vehicle_equity = max_(
        vehicle_equity - resources.vehicle_equity_exclusion, 0
    )
    return cash_assets + countable_vehicle_equity

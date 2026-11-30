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

    def formula_2026(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        vehicle_equity = spm_unit.household(
            "household_vehicles_equity", period.this_year
        )
        countable_vehicle_equity = max_(vehicle_equity - p.vehicle_equity_exclusion, 0)
        return cash_assets + countable_vehicle_equity <= p.limit.amount

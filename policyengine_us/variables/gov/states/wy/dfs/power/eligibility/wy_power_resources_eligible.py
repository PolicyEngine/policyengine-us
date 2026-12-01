from policyengine_us.model_api import *


class wy_power_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER resources eligible"
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",
        "https://dfs.wyo.gov/assistance-programs/cash-assistance/cash-assistance-income-and-resource-requirements/",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wy.dfs.power.resources
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        countable_equity = where(
            p.count_other_real_estate_equity, max_(real_estate_equity, 0), 0
        )
        return cash_assets + countable_equity <= p.limit

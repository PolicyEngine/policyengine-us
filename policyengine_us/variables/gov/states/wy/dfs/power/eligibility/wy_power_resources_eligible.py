from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.eligibility.wy_power_countable_real_estate_equity import (
    countable_real_estate_equity,
)


class wy_power_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER resources eligible"
    definition_period = MONTH
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=26",  # W.S. 42-2-202(d)(v)
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wy.dfs.power.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        cash_input = "wy_power_reported_cash_assets"
        if has_input_for_period(spm_unit.simulation, cash_input, period):
            reported_cash_assets = spm_unit(cash_input, period)
            cash_assets = where(
                reported_cash_assets >= 0, reported_cash_assets, cash_assets
            )
        countable_equity = countable_real_estate_equity(spm_unit, period)
        # Round the combined balance to cents to absorb floating-point error.
        resources = np.round(cash_assets + countable_equity, 2)
        return resources <= p.limit

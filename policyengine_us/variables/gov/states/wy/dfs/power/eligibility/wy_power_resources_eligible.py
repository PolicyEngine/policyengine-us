from policyengine_us.model_api import *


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
        real_estate_equity = spm_unit("wy_power_countable_real_estate_equity", period)
        countable_equity = max_(real_estate_equity, 0)
        # Round the combined balance to cents to absorb floating-point error.
        resources = np.round(cash_assets.astype(np.float64) + countable_equity, 2)
        return resources <= p.limit

from policyengine_us.model_api import *


class nd_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF due to resources"
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.resources.limit
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        real_estate_equity = spm_unit(
            "nd_tanf_countable_real_estate_equity", period.this_year
        )
        # Compare in cents to remove floating-point error at the inclusive limit.
        resources = np.round(
            cash_assets.astype(np.float64) + max_(real_estate_equity, 0), 2
        )
        unit_size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(unit_size, 2)
        base_limit = p.base[capped_size]
        additional = max_(unit_size - 2, 0) * p.increment
        return resources <= base_limit + additional

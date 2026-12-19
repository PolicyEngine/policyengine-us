from policyengine_us.model_api import *


class sd_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A03.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A04.html",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.tanf.resources
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= p.limit

    def formula_1997_09_01(spm_unit, period, parameters):
        limit = parameters(period).gov.states.sd.dss.tanf.resources.limit
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        resources = cash_assets + real_estate_equity
        # Round the total to cents before comparing with the limit.
        return np.round(resources.astype(np.float64), 2) <= limit

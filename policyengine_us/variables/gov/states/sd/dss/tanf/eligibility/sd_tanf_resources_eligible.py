from policyengine_us.model_api import *
from policyengine_us.tools.shared_household_amounts import (
    share_positive_household_amount,
)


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

    def formula_1997_09_01(spm_unit, period, parameters):
        limit = parameters(period).gov.states.sd.dss.tanf.resources.limit
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        # Exclude the home and omit land held in trust by the U.S. government
        # for a unit member from the equity input (ARSD 67:10:04:04(9)).
        equity = spm_unit.household("household_other_real_estate_equity", year)
        resources = cash_assets + share_positive_household_amount(spm_unit, equity)
        # Compare the combined amount to the limit in whole cents.
        return np.round(resources, 2) <= limit

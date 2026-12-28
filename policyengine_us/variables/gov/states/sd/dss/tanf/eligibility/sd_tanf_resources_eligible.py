from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.eligibility.sd_tanf_reported_real_estate_equity import (
    latest_reported_real_estate_equity,
)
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
        reported = latest_reported_real_estate_equity(spm_unit, period)
        equity = spm_unit.household("household_other_real_estate_equity", year)
        share = share_positive_household_amount(spm_unit, equity)
        no_parent = spm_unit("sd_tanf_no_parent_in_unit", year)
        countable = where(reported >= 0, reported, where(no_parent, 0, share))
        resources = cash_assets + countable
        # Compare the combined amount to the limit in whole cents.
        return np.round(resources, 2) <= limit

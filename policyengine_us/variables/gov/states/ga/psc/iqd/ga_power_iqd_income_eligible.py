from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_power_iqd_income_eligible(Variable):
    value_type = bool
    entity = Household
    definition_period = MONTH
    label = "Georgia Power IQD income eligible"
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf",
        "https://www.georgiapower.com/residential/assistance/income-qualified-discount.html",
    )
    defined_for = StateCode.GA

    def formula(household, period, parameters):
        p = parameters(period).gov.states.ga.psc.iqd.eligibility
        # Annual income is compared with the annual guideline in effect in the
        # month, which is the same test as the monthly amounts.
        annual_income = household("ga_power_iqd_countable_income", period.this_year)
        size = household("household_size", period.this_year)
        state_group = household("state_group_str", period.this_year)
        annual_limit = fpg(size, state_group, period, parameters) * p.fpg_limit
        return annual_income <= annual_limit

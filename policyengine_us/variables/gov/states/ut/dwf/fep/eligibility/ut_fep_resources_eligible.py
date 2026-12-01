from policyengine_us.model_api import *


class ut_fep_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah Family Employment Program due to resources"
    definition_period = MONTH
    # PDF pages 209-210
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=209"
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.resources
        # Count reported non-homestead equity as available nonexempt property.
        assets = spm_unit("spm_unit_cash_assets", period.this_year)
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        countable_equity = where(p.count_real_estate, max_(real_estate_equity, 0), 0)
        return assets + countable_equity <= p.limit.amount

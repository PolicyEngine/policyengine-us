from policyengine_us.model_api import *


class ut_fep_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah Family Employment Program due to resources"
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20040215.pdf#page=39",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=209",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        limit = parameters(period).gov.states.ut.dwf.fep.resources.limit.amount
        entry = spm_unit("ut_fep_cash_assets", period)
        assets = where(
            entry >= 0, entry, spm_unit("spm_unit_cash_assets", period.this_year)
        )
        equity = spm_unit("ut_fep_available_real_estate_equity", period)
        exempt_equity = spm_unit("ut_fep_exempt_real_estate_equity", period)
        countable_equity = max_(equity - max_(exempt_equity, 0), 0)
        # Compare the combined balance to the cap at cent precision.
        total = np.round(assets.astype(np.float64) + countable_equity, 2)
        return total <= limit

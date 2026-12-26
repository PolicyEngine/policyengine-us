from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    storage_error,
)


class mi_fip_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan FIP based on income"
    definition_period = MONTH
    reference = (
        # PDF pages 2-5
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/518.pdf#page=2",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/520.pdf#page=3",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        # BEM 518: Financial need exists when the group passes the Issuance
        # Deficit Test and, at application, the Qualifying Deficit Test.
        p = parameters(period).gov.states.mi.mdhhs.fip
        enrolled = spm_unit("is_tanf_enrolled", period)
        payment_standard = spm_unit("mi_fip_payment_standard", period).astype(
            np.float64
        )
        # Allow for the error of stored amounts, and round nothing up to a
        # minimum: a deficit of $9.995833 isn't $10.
        error = storage_error(payment_standard)

        # New applicants: Use Qualifying Deficit Test (BEM 520 Section C)
        # - Uses 20% deduction rate
        # - BEM 518: the deficit must be at least $1
        countable_income_for_eligibility = spm_unit(
            "mi_fip_countable_income_for_eligibility", period
        )
        qualifying_deficit = payment_standard - countable_income_for_eligibility
        passes_qualifying_test = (qualifying_deficit > error) & (
            qualifying_deficit >= p.minimum_qualifying_deficit - error
        )

        # All groups: Issuance Deficit Test (BEM 520 Section D)
        # - Uses 50% deduction rate (more generous)
        # - BEM 518: the deficit must be at least $10
        countable_income_for_benefit = spm_unit(
            "mi_fip_countable_income_for_benefit", period
        )
        issuance_deficit = payment_standard - countable_income_for_benefit
        passes_issuance_test = issuance_deficit >= p.minimum_payment - error

        # Applicants must pass both tests; enrolled recipients only the
        # Issuance Deficit Test.
        return passes_issuance_test & (enrolled | passes_qualifying_test)

from policyengine_us.model_api import *


class sc_medicaid_ltss_continuing_averaged_monthly_income(Variable):
    value_type = float
    entity = Person
    label = "South Carolina continuing variable-income monthly average"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional state-budgeted monthly average gross income for a "
        "continuing South Carolina institutional Medicaid LTSS beneficiary "
        "(medicaid_ltss_is_initial_eligibility_determination = False) with "
        "variable income under S.C. Code Ann. Regs. 126-365(H)(4). When "
        "non-negative on a continuing determination, this averaged gross "
        "monthly amount replaces raw monthly/annual income receipts before "
        "applying QIT deposits and federal exclusions. A sentinel of -1 "
        "defers to standard monthly/annual receipts. Defaults to -1."
    )
    reference = "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=11"

    def formula(person, period, parameters):
        # A formula stops a one-month override from carrying into later months.
        return -1

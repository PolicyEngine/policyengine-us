from policyengine_us.model_api import *


class ma_medicaid_ltss_six_month_deductible_bills(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Massachusetts MassHealth LTSS verified 6-month deductible medical bills"
    documentation = (
        "Total verified allowable unpaid or deductible-period paid medical and "
        "remedial-care bills (including private-pay nursing facility charges) "
        "submitted to meet the 6-month MassHealth long-term-care deductible "
        "under 130 CMR 520.032-.033. Non-carryover monthly input (defaults to "
        "0.0 in unspecified months)."
    )
    reference = (
        "https://www.mass.gov/doc/130-cmr-520000-masshealth-financial-eligibility-0/download#page=50",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)

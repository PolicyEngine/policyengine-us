from policyengine_us.model_api import *


class ma_eaedc_allowable_dependent_care_deduction(Variable):
    value_type = float
    entity = Person
    label = (
        "Allowable dependent-care deduction for a Massachusetts EAEDC caregiver case"
    )
    documentation = (
        "Monthly deduction for the worker paying for dependent care, after "
        "applying the expense limits and restrictions in 106 CMR 704.275. "
        "Enter zero if the worker has no allowable deduction."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=19"

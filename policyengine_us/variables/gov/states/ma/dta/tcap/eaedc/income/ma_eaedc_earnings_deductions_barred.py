from policyengine_us.model_api import *


class ma_eaedc_earnings_deductions_barred(Variable):
    value_type = bool
    entity = Person
    label = "Barred from Massachusetts EAEDC work and earnings deductions"
    documentation = (
        "Set for a month when 106 CMR 704.286(C) applies, such as when the "
        "person failed to report income on time without good cause. This "
        "bars the work expense deduction and earnings disregards."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=18",
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=21",
    )

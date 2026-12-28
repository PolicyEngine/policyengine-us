from policyengine_us.model_api import *


class ma_eaedc_earnings_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of Massachusetts EAEDC receipt for the individual-case disregard"
    documentation = (
        "For the applicant or care recipient, enter the consecutive benefit "
        "receipt month, starting at one. Omit for calendar months. Enter zero for "
        "no receipt, or the restart waiting period. Report a restriction under "
        "106 CMR 704.286(C) in ma_eaedc_earnings_deductions_barred."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=21"

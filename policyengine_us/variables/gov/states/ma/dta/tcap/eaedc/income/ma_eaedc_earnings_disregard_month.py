from policyengine_us.model_api import *


class ma_eaedc_earnings_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of Massachusetts EAEDC receipt for the caregiver-case disregard"
    documentation = (
        "For the applicant or care recipient, enter the consecutive benefit "
        "receipt month, starting at one. Enter zero for unknown history, "
        "no receipt, or a statutory restriction that bars the disregard, "
        "including the restart waiting period."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=21"

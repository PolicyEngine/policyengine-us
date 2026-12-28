from policyengine_us.model_api import *


class ma_eaedc_receives_ssp_or_temporary_ssi(Variable):
    value_type = bool
    entity = Person
    label = (
        "Receives State Supplement or a temporary SSI payment for Massachusetts EAEDC"
    )
    documentation = (
        "Set for a month of actual State Supplement Program receipt, an "
        "SSI emergency advance or a one-time payment pending an SSI "
        "eligibility determination. Use receives_ssi for regular SSI."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=16"

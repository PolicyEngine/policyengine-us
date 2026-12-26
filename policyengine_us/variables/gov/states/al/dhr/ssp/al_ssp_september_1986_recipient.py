from policyengine_us.model_api import *


class al_ssp_september_1986_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP continuing September 1986 home care recipient"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=98"
    documentation = (
        "Enter true for a recipient paid for independent homelife care on "
        "September 30, 1986 who still meets the original care and provider "
        "requirements and has had no break in eligibility."
    )

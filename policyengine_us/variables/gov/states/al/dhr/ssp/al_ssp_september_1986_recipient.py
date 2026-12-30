from policyengine_us.model_api import *


class al_ssp_september_1986_recipient(Variable):
    value_type = int
    default_value = -1
    entity = Person
    label = "Alabama SSP continuing September 1986 home care recipient"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=98"
    documentation = (
        "Enter 0 for March-only membership. Omission (-1) preserves the "
        "legacy grandfathered flag for SSI home care. Enter 1 for verified "
        "recipients paid for independent homelife care on "
        "September 30, 1986 who still meet the original care and provider "
        "requirements and have had no break in eligibility."
    )

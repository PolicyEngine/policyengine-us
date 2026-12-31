from policyengine_us.model_api import *


class al_ssp_ssi_payment_suspended(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP recipient with SSI administratively withheld"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-3-Public-Assistance-Payment-Manual.pdf#page=3"
    documentation = (
        "Enter true for a person determined eligible for SSI whose payment is "
        "temporarily withheld for a reason other than ineligibility."
    )

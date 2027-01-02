from policyengine_us.model_api import *


class al_ssp_1973_non_ssi_nursing_award(Variable):
    value_type = float
    entity = Person
    label = "Alabama SSP non-SSI nursing award determined under 1973 rules"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=104"
    documentation = (
        "Enter the monthly mandatory amount determined by the Family Assistance "
        "Division under its 1973 procedures, or zero if it made no award."
    )

from policyengine_us.model_api import *


class nm_eitc_has_unrestricted_ssn(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has an unrestricted SSN card for the New Mexico EITC"
    documentation = (
        "Set this input for a person with an unrestricted Social Security card "
        "recorded as OTHER_NON_CITIZEN in ssn_card_type."
    )
    reference = "https://www.ssa.gov/ssnumber/cards.htm"

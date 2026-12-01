from policyengine_us.model_api import *


class ky_ccap_is_applicant_or_responsible_adult(Variable):
    value_type = int
    default_value = -1
    entity = Person
    label = "Kentucky CCAP applicant or responsible adult"
    definition_period = MONTH
    defined_for = StateCode.KY
    documentation = (
        "For the CCAP income calculation, set this to true for the applicant "
        "or another resident natural parent, adoptive parent, stepparent, or "
        "spouse of a caregiver acting in loco parentis. Set it to false for "
        "other members. True and false are stored as 1 and 0. An omitted role "
        "(-1) is estimated individually. The estimate includes tax unit heads "
        "and spouses, and adults and known parents in units with a CCAP-eligible "
        "child. Supply roles when this estimate differs from the CCAP family."
    )
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=3"

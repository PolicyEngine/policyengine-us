from policyengine_us.model_api import *


class sd_cca_care_continues_at_13(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "South Dakota CCA care continues after the 13th birthday"
    documentation = (
        "The child was under 13 when the family's current certification began "
        "and has turned 13 since. Enter yes for each month through the end of "
        "that certification or until the child turns 14, whichever comes first. "
        "Leave this out after renewal."
    )
    reference = (
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=18",
        "https://www.law.cornell.edu/cfr/text/45/98.21",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        return False

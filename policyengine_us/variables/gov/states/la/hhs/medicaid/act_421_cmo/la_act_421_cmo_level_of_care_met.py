from policyengine_us.model_api import *


class la_act_421_cmo_level_of_care_met(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.LA
    label = "Louisiana Act 421 institutional level of care confirmed"
    documentation = (
        "Report a current annual assessment under section III-2331(D) "
        "confirming hospital, nursing facility or ICF/IID level of care. "
        "Actual institutional residence is not required."
    )
    reference = "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331"

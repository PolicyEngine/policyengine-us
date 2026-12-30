from policyengine_us.model_api import *


class la_act_421_cmo_cost_effective(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.LA
    label = "Louisiana Act 421 home care costs less than institutional care"
    documentation = (
        "Report the annual section III-2331(E) determination that home "
        "and community care costs less than the average institutional cost "
        "for the child's assessed level of care. Equal cost does not qualify."
    )
    reference = "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331"

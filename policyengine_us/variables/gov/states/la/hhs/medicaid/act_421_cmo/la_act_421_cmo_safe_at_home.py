from policyengine_us.model_api import *


class la_act_421_cmo_safe_at_home(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.LA
    label = "Louisiana Act 421 child's care needs are safely met at home"
    documentation = (
        "Report a positive home care safety determination under section III-2331(C)(8)."
    )
    reference = "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331"

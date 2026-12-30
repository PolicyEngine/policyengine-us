from policyengine_us.model_api import *


class la_act_421_cmo_resources(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.LA
    default_value = -1
    unit = USD
    label = "Louisiana Act 421 child's countable resources at assessment"
    documentation = (
        "Enter the verified resources of the child alone under section "
        "III-2331(C)(4). A negative amount means resources are unknown."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331",
        "https://www.law.cornell.edu/cfr/text/20/416.1205",
    )

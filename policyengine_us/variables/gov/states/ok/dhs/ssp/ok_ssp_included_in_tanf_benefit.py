from policyengine_us.model_api import *


class ok_ssp_included_in_tanf_benefit(Variable):
    value_type = bool
    entity = Person
    label = "Person's needs are included in a TANF benefit for Oklahoma SSP"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Model-calculated TANF does not trigger this rule. Enter "
        "ok_ssp_included_in_tanf_benefit for each person in the grant. "
        "That person cannot receive Oklahoma SSP. An eligible spouse uses "
        "the individual standard without counting this person's income. "
        "This entry also excludes a child from both the Oklahoma SSP "
        "and federal SSI child allocations."
    )
    reference = (
        # OAC 340:15-1-5(c)(4)(B)(ii), (c)(5)(B)(i) and (d).
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5",
        # OAC 340:15-1-4(8).
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-4",
    )

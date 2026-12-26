from policyengine_us.model_api import *


class ok_ssp_included_in_tanf_benefit(Variable):
    value_type = bool
    entity = Person
    label = "Person's needs are included in a TANF benefit for Oklahoma SSP"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Report inclusion for each person whose needs are in the TANF benefit. "
        "That person cannot receive Oklahoma SSP. An eligible spouse uses "
        "the individual standard without counting this person's income."
    )
    reference = (
        # OAC 340:15-1-5(c)(4)(B)(ii), (c)(5)(B)(i) and (d).
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5",
        # OAC 340:15-1-4(8).
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-4",
    )

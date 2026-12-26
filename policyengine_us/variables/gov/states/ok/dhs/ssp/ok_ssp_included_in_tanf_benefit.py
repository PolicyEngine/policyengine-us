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
        "A person without an entry is assumed to be outside any grant, "
        "which is the usual case. "
        "That person cannot receive Oklahoma SSP. An eligible spouse uses "
        "the individual standard without counting this person's income. "
        "Count the lesser of SSI paid to the claimant and individual SSI "
        "calculated using the claimant's own federal countable income. "
        "Reporting a claimant or spouse can change payments before 2026 too. "
        "For children alone in the grant, this entry changes nothing: the "
        "model counts spouse income as usual because it lacks the amount "
        "used for TANF."
    )
    reference = (
        # OAC 340:15-1-5(c)(4)(B)(ii), (c)(5)(B)(i)-(ii) and (d).
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5",
        # OAC 340:15-1-4(8).
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-4",
    )

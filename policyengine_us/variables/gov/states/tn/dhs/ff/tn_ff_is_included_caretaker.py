from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import is_caretaker


class tn_ff_is_included_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Included Tennessee Families First caretaker for differential grants"
    definition_period = MONTH
    defined_for = StateCode.TN
    reference = (
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.18%20Families%20First%20Authorization%20And%20Case%20Management.pdf#page=2",
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.03%20Families%20First%20Technical%20Eligibility.pdf#page=2",
    )
    documentation = (
        "Supply actual caretaker inclusion when known. Otherwise use identified "
        "parents, or adult relatives by proxy when parent information is missing. "
        "Secondary enrollment proxies for expected graduation before age 19."
    )

    def formula(person, period, parameters):
        member = person("tn_ff_is_assistance_unit_member", period)
        return member & is_caretaker(person, period, parameters)

from policyengine_us.model_api import *


class ok_tanf_child_meets_school_requirement(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the Oklahoma TANF school requirement to extend child eligibility"
    documentation = (
        "A full-time secondary student must expect to graduate by the end of "
        "the month they turn 19. Supply this status when attendance and "
        "graduation timing are known. Otherwise secondary school enrollment "
        "stands in for full-time attendance and timely graduation."
    )
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/340-10%20Circulation%20AFS%20TANF%20Perm.pdf#page=55"
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        return person("is_in_secondary_school", period.this_year)

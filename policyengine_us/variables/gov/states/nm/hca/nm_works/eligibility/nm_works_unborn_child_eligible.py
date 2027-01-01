from policyengine_us.model_api import *


class nm_works_unborn_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child would live with the applicant and qualify if born"
    definition_period = MONTH
    defined_for = StateCode.NM
    documentation = "Whether the child, if born, would live with the pregnant applicant and qualify for New Mexico Works this month."
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"

from policyengine_us.model_api import *


class nm_works_is_unborn_child_father(Variable):
    value_type = bool
    entity = Person
    label = "Co-resident father of the unborn child for New Mexico Works"
    definition_period = MONTH
    defined_for = StateCode.NM
    documentation = "Whether this person lives with the pregnant applicant in the same benefit group and both have attested to paternity by sworn statement."
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"

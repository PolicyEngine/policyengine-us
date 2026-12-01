from policyengine_us.model_api import *


class nm_works_benefit_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the modeled New Mexico Works benefit group"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    documentation = (
        "The SPM unit represents a single benefit group. A pregnancy-only "
        "group includes the applicant and the co-resident, attested father "
        "of the unborn child when he is present in the SPM unit."
    )

    def formula(person, period):
        pregnancy_only = person.spm_unit("nm_works_pregnancy_only", period)
        pregnancy_member = person("nm_works_qualifying_pregnancy", period) | person(
            "nm_works_is_unborn_child_father", period
        )
        return ~pregnancy_only | pregnancy_member

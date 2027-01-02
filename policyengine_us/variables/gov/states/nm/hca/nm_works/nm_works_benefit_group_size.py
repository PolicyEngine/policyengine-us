from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    case_member,
)


class nm_works_benefit_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "New Mexico Works benefit group size for payment and income standards"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=16",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=19",
    )

    def formula(spm_unit, period):
        # The plan counts only benefit group members for the standard of
        # need. Income and resources have separate attribution rules.
        person = spm_unit.members
        member = case_member(person, period)
        eligible = person("nm_works_eligible_group_member", period)
        # Respect a supplied SPM size unless the roster excludes someone.
        size = spm_unit("spm_unit_size", period.this_year)
        size = where(spm_unit.all(member), size, spm_unit.sum(member))
        return max_(0, size - spm_unit.sum(member & ~eligible))

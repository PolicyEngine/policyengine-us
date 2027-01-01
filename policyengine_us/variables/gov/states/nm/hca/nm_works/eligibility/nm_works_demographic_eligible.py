from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    has_eligible_status,
)


class nm_works_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works demographic eligibility"
    definition_period = MONTH
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0400.html",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=14",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=16",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        # Before the state child and pregnancy formulas start in July 2024,
        # TANF supplies the age, school and pregnancy tests. Apply 8.102.400.9(C)
        # and 8.102.410.10(A) to the person who qualifies the group.
        person = spm_unit.members
        status = has_eligible_status(person, period.this_year, parameters)
        demographic = spm_unit("is_demographic_tanf_eligible", period)
        qualifying = person("is_person_demographic_tanf_eligible", period)
        tanf = demographic & (spm_unit.all(status) | spm_unit.any(qualifying & status))
        child = person("nm_works_dependent_child_eligible", period) & status
        return tanf | spm_unit.any(
            child | person("nm_works_qualifying_pregnancy", period)
        )

    def formula_2024_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        # State plan 9.3 and 9.4, 8.102.400.8 and 8.102.400.9(C) NMAC. The group
        # includes a dependent child, and a person without a qualifying status
        # can't be included in it.
        child = person(
            "nm_works_dependent_child_eligible", period
        ) & has_eligible_status(person, period.this_year, parameters)
        return spm_unit.any(child | person("nm_works_qualifying_pregnancy", period))

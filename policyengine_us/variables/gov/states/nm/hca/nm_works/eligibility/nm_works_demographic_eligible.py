from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    has_eligible_status,
)


class nm_works_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works demographic eligibility"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_2024_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        # 8.102.400.8 and 8.102.400.9(C) NMAC. The group includes a child who
        # meets the individual requirements, among them the one on status.
        child = person(
            "nm_works_dependent_child_eligible", period
        ) & has_eligible_status(person, period.this_year, parameters)
        return spm_unit.any(child | person("nm_works_qualifying_pregnancy", period))

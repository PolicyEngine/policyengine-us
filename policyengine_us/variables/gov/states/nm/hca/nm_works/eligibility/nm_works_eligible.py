from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    case_member,
    has_eligible_status,
)


class nm_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works eligible"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("nm_works_demographic_eligible", period)
        person = spm_unit.members
        member = case_member(person, period)
        status = has_eligible_status(person, period.this_year, parameters)
        immigration_eligible = spm_unit.any(member & status)
        if period.start < (2024, 7, 1):
            # 8.102.400.9(C) and 8.102.410.10(A) NMAC. Before the state
            # child and pregnancy formulas start, TANF supplies the age,
            # student and pregnancy tests. A citizen adult alone cannot
            # qualify the group through an ineligible child.
            qualifying = person("is_person_demographic_tanf_eligible", period) | person(
                "nm_works_dependent_child_eligible", period
            )
            pregnancy = person("nm_works_qualifying_pregnancy", period)
            immigration_eligible = immigration_eligible & (
                spm_unit.all(status) | spm_unit.any((qualifying & status) | pregnancy)
            )
        resources_eligible = spm_unit("nm_works_resources_eligible", period)
        gross_income_eligible = spm_unit("nm_works_gross_income_eligible", period)
        net_income_eligible = spm_unit("nm_works_net_income_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & resources_eligible
            & gross_income_eligible
            & net_income_eligible
        )

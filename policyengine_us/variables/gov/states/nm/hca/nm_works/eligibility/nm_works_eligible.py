from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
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
        member = person("nm_works_benefit_group_member", period)
        immigration_eligible = spm_unit.any(
            member & has_eligible_status(person, period.this_year, parameters)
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

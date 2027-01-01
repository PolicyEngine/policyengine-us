from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    support_through_noncitizen,
)


class nm_works_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("nm_works_eligible_group_member", period)
        gross_unearned = spm_unit.sum(
            where(
                member,
                person("tanf_gross_unearned_income", period),
                support_through_noncitizen(person, period, parameters),
            )
        )
        child_support_deduction = spm_unit("nm_works_child_support_deduction", period)
        return max_(gross_unearned - child_support_deduction, 0)

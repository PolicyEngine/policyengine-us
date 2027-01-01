from policyengine_us.model_api import *


class nm_works_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("nm_works_eligible_group_member", period)
        gross_earned = person("nm_works_earned_income_person", period)
        earned_deduction = person("nm_works_earned_income_deduction_person", period)
        net_earned = spm_unit.sum(where(member, gross_earned, 0)) - spm_unit.sum(
            where(member, earned_deduction, 0)
        )
        childcare_deduction = spm_unit("nm_works_childcare_deduction", period)
        return max_(net_earned - childcare_deduction, 0)

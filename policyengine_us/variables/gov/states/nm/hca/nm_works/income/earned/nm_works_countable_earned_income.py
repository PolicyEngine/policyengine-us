from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.income.nm_works_gross_income import (
    annual_earned_cents,
    source_cents,
)


class nm_works_countable_earned_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "New Mexico Works countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("nm_works_eligible_group_member", period)
        gross_earned = annual_earned_cents(person, period, parameters)
        earned_deduction = person("nm_works_earned_income_deduction_person", period)
        # The 50% deduction can leave half a yearly cent. Recover it only
        # when it gives exactly the stored monthly deduction.
        scale = 100 * MONTHS_IN_YEAR
        annual = earned_deduction * scale
        nearest = np.rint(annual * 2) / 2
        deduction = where(nearest / scale == earned_deduction, nearest, annual)
        net_earned = spm_unit.sum(where(member, gross_earned - deduction, 0))
        childcare_deduction = spm_unit("nm_works_childcare_deduction", period)
        childcare = source_cents(childcare_deduction) * MONTHS_IN_YEAR
        return max_(net_earned - childcare, 0) / scale

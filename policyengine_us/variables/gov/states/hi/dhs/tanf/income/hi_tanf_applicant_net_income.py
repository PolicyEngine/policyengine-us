from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf.income.earned.hi_tanf_countable_earned_income_person import (
    net_earned_income,
)


class hi_tanf_applicant_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF net income for initial eligibility"
    unit = USD
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36"
    defined_for = StateCode.HI

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        gross_earned = spm_unit.members("hi_tanf_gross_earned_income_person", period)
        earned = spm_unit.sum(net_earned_income(gross_earned, p, p.applicant_eidr_rate))
        care = spm_unit("hi_tanf_dependent_care_deduction", period)
        unearned = add(spm_unit, period, ["hi_tanf_gross_unearned_income_person"])
        return max_(earned - care, 0) + unearned

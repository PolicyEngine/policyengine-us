from policyengine_us.model_api import *


class hi_tanf_applicant_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF net income for initial eligibility"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR 17-676-50 and 17-676-54.1(b)-(c), PDF pages 31, 36.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31",
    )
    defined_for = StateCode.HI

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions
        person = spm_unit.members
        gross_earned = person("hi_tanf_gross_earned_income_person", period)
        gross_earned = np.floor(gross_earned.astype(float))
        standard_deduction = np.floor(gross_earned * p.standard_rate)
        after_flat = max_(gross_earned - standard_deduction - p.flat_amount, 0)
        disregard = np.floor(after_flat * p.applicant_eidr_rate)
        earned = spm_unit.sum(after_flat - disregard)
        care = np.floor(spm_unit("hi_tanf_dependent_care_deduction", period))
        unearned = spm_unit.sum(np.floor(person("tanf_gross_unearned_income", period)))
        return max_(earned - care, 0) + unearned

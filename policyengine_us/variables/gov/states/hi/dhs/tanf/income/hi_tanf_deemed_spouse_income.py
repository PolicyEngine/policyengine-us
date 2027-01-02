from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf.eligibility.hi_tanf_deeming_spouse import (
    spouse_income_for_applicant,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    full_standard_of_assistance,
    standard_of_need,
)


class hi_tanf_deemed_spouse_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF income deemed from a pregnant applicant's spouse"
    unit = USD
    definition_period = MONTH
    # HAR 17-676, deeming from a spouse who doesn't receive assistance. PDF
    # pages 27-28
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=27"
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf
        person = spm_unit.members
        earned = person("hi_tanf_gross_earned_income_person", period)
        deduction = np.floor(np.round(earned * p.deductions.standard_rate, 2))
        unearned = person("hi_tanf_gross_unearned_income_person", period)
        available = spouse_income_for_applicant(
            spm_unit, period, earned - deduction + unearned
        )
        # The spouse keeps the difference between the standards for two and one.
        one = np.ones(spm_unit.count, dtype=int)
        alone, couple = (
            full_standard_of_assistance(
                standard_of_need(size, p.standard_of_need), p.standard_of_assistance
            )
            for size in (one, 2 * one)
        )
        # A pregnancy-only unit is one person. Apply the same work
        # reduction to both standards before rounding (HAR 17-678-5).
        payment = spm_unit("hi_tanf_payment_standard", period)
        assistance = p.standard_of_assistance
        reduced_rate = assistance.rate * (1 - assistance.mandatory_work_reduction)
        reduced_couple = np.floor(
            np.round(standard_of_need(2 * one, p.standard_of_need) * reduced_rate, 2)
        )
        allowance = where(payment < alone, reduced_couple - payment, couple - alone)
        return max_(available - allowance, 0)

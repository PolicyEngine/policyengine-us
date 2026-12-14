from policyengine_us.model_api import *


class ma_eaedc_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-500",  # (B) step 2
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275",  # (B)(3)
    )

    def formula(spm_unit, period, parameters):
        # Before April 2025 both earnings and care costs cover the full SPM unit.
        return _countable_earned_income(spm_unit, period, parameters, True)

    def formula_2025_04_01(spm_unit, period, parameters):
        member = spm_unit.members("ma_eaedc_assistance_unit_member", period)
        return _countable_earned_income(spm_unit, period, parameters, member)


def _countable_earned_income(spm_unit, period, parameters, member):
    person = spm_unit.members
    earned_income_after_disregard = where(
        member, person("ma_eaedc_earned_income_after_disregard_person", period), 0
    )
    total_earned_income_after_disregard = spm_unit.sum(earned_income_after_disregard)
    dependent_care_deduction = spm_unit.sum(
        where(member, person("ma_eaedc_dependent_care_deduction_person", period), 0)
    )
    # Per 106 CMR 704.275(B)(3), the dependent care deduction is not
    # applied to income from a renter, roomer, or boarder. It reduces only
    # each member's other earned income after the work-related expense
    # deduction and the disregards. The work-related expense deduction and
    # the flat disregard come off the other earned income first, so the
    # part of the member's income after disregard that comes from roomers
    # and boarders is that income after the percentage disregard (applied
    # in the same months as in ma_eaedc_earned_income_after_disregard_person),
    # up to the member's total.
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.deductions.income_disregard
    roomer_and_boarder_income = person("ma_tcap_roomer_and_boarder_income", period)
    if period.start.month <= p.percentage.months:
        roomer_and_boarder_income = roomer_and_boarder_income * (1 - p.percentage.rate)
    countable_roomer_and_boarder_income = min_(
        earned_income_after_disregard, roomer_and_boarder_income
    )
    deductible_earned_income = spm_unit.sum(
        earned_income_after_disregard - countable_roomer_and_boarder_income
    )
    applied_dependent_care_deduction = min_(
        dependent_care_deduction, deductible_earned_income
    )
    return max_(
        total_earned_income_after_disregard - applied_dependent_care_deduction, 0
    )

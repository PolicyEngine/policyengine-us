from policyengine_us.model_api import *


class ma_tafdc_earned_income_after_deductions(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) earned income after deductions"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-280",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275",  # (B)(3)
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # The 50% disregard only applies the unit has received TAFDC in the past 4 months and
        # is re-applying due to temporary ineligibility
        gross_earned_income = add(spm_unit, period, ["ma_tcap_gross_earned_income"])
        work_related_expense_deduction = add(
            spm_unit, period, ["ma_tafdc_work_related_expense_deduction"]
        )
        dependent_care_deduction = add(
            spm_unit, period, ["ma_tafdc_dependent_care_deduction"]
        )
        # Per 106 CMR 704.275(B)(3), the dependent care deduction is not
        # applied to income from a renter, roomer, or boarder. It reduces only
        # the members' other earned income, after each member's work-related
        # expense deduction.
        person = spm_unit.members
        other_earned_income = person("ma_tcap_gross_earned_income", period) - person(
            "ma_tcap_roomer_and_boarder_income", period
        )
        deductible_earned_income = spm_unit.sum(
            max_(
                other_earned_income
                - person("ma_tafdc_work_related_expense_deduction", period),
                0,
            )
        )
        applied_dependent_care_deduction = min_(
            dependent_care_deduction, deductible_earned_income
        )
        return max_(
            gross_earned_income
            - work_related_expense_deduction
            - applied_dependent_care_deduction,
            0,
        )

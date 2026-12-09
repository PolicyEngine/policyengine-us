from policyengine_us.model_api import *


class ma_tafdc_earned_income_after_deductions(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) earned income after deductions"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-280",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275",  # (B)(3)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # The 50% disregard only applies the unit has received TAFDC in the past 4 months and
        # is re-applying due to temporary ineligibility
        # Earnings and deductions are the year's amounts, spread evenly over its
        # months. Only membership changes from month to month: per 106 CMR
        # 704.236, the earned income of a teen parent's parents and their other
        # dependents is not counted in the months the teen parent has their own
        # assistance unit.
        year = period.this_year
        person = spm_unit.members
        in_unit = ~person("ma_tafdc_excluded_from_teen_parent_unit", period)
        gross_earned_income = person("ma_tcap_gross_earned_income", year, options=[ADD])
        work_related_expense_deduction = person(
            "ma_tafdc_work_related_expense_deduction", year, options=[ADD]
        )
        # Per 106 CMR 704.275(A), the dependent or incapacitated individual must
        # be a member of the assistance unit. The deduction for each person
        # (ma_tafdc_dependent_care_deduction_person) is already zero for anyone
        # left out of a teen parent's unit, so the unit total covers only its
        # members.
        dependent_care_deduction = add(
            spm_unit, year, ["ma_tafdc_dependent_care_deduction"]
        )
        # Per 106 CMR 704.275(B)(3), the dependent care deduction is not
        # applied to income from a renter, roomer, or boarder. It reduces only
        # the unit members' other earned income, after each member's
        # work-related expense deduction.
        other_earned_income = gross_earned_income - person(
            "ma_tcap_roomer_and_boarder_income", year, options=[ADD]
        )
        deductible_earned_income = spm_unit.sum(
            max_(other_earned_income - work_related_expense_deduction, 0) * in_unit
        )
        applied_dependent_care_deduction = min_(
            dependent_care_deduction, deductible_earned_income
        )
        annual_amount = max_(
            spm_unit.sum(gross_earned_income * in_unit)
            - spm_unit.sum(work_related_expense_deduction * in_unit)
            - applied_dependent_care_deduction,
            0,
        )
        return annual_amount / MONTHS_IN_YEAR

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.tafdc.income.earned.ma_tafdc_partially_disregarded_earned_income import (
    gross_earnings,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.tafdc.income.deductions.ma_tafdc_dependent_care_payer import (
    care_payers,
)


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
        # Earnings and deductions are the month's amounts, for the members in
        # that month's unit: per 106 CMR 704.236, the earned income of a teen
        # parent's parents and their other dependents is not counted in the
        # months the teen parent has their own assistance unit. An unrelated
        # child's is not counted in the months the child is outside the unit.
        person = spm_unit.members
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        gross_earned_income = gross_earnings(person, period, parameters)
        work_related_expense_deduction = person(
            "ma_tafdc_work_related_expense_deduction", period
        )
        # Per 106 CMR 704.275(A), the dependent or incapacitated individual must
        # be a member of the assistance unit. The deduction for each person
        # (ma_tafdc_dependent_care_deduction_person) is zero for anyone left out
        # of a teen parent's unit in the month, so the unit total covers only
        # that month's members.
        dependent_care_deduction = spm_unit("ma_tafdc_dependent_care_deduction", period)
        # Per 106 CMR 704.275(B)(3), the dependent care deduction is not
        # applied to income from a renter, roomer, or boarder. It reduces only
        # each payer's other earnings after their work expense. As in the
        # grant, named co-payers share the bill equally.
        other_earned_income = gross_earned_income - person(
            "ma_tcap_roomer_and_boarder_income", period
        )
        payer = care_payers(person, period)
        per_payer = dependent_care_deduction / max_(1, spm_unit.sum(payer))
        available = max_(other_earned_income - work_related_expense_deduction, 0)
        applied_dependent_care_deduction = spm_unit.sum(
            min_(spm_unit.project(per_payer), available) * payer
        )
        return max_(
            spm_unit.sum(gross_earned_income * in_unit)
            - spm_unit.sum(work_related_expense_deduction * in_unit)
            - applied_dependent_care_deduction,
            0,
        )

from policyengine_us.model_api import *


def case_countable_income(earned_after_disregards, care, unearned, support_paid=0):
    """Countable income of one case, for the grant and to compare possible cases.

    Care costs come off the earnings. Child support paid by a member of the case
    comes off all income (ARM 37.78.406(2) and (3)).
    """
    earned_after_deductions = max_(earned_after_disregards - care, 0)
    return max_(earned_after_deductions + unearned - support_paid, 0)


def _income_before_child_support(spm_unit, period):
    return (
        spm_unit("mt_tanf_countable_earned_income", period),
        spm_unit("mt_tanf_dependent_care_deduction", period),
        spm_unit("mt_tanf_gross_unearned_income", period),
    )


class mt_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Montana Temporary Assistance for Needy Families (TANF) countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=37.78.406",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        return case_countable_income(*_income_before_child_support(spm_unit, period))

    def formula_2003_07_01(spm_unit, period, parameters):
        from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
            case_support_paid,
        )

        person = spm_unit.members
        in_assistance_unit = person("mt_tanf_payment_eligible_parent", period) | person(
            "mt_tanf_payment_eligible_child", period
        )
        support = max_(person("mt_tanf_qualifying_child_support", period), 0)
        income = person(
            "mt_tanf_earned_income_after_disregard_person", period
        ) + person("mt_tanf_gross_unearned_income_person", period)
        monthly_support = case_support_paid(
            spm_unit, period, in_assistance_unit * support, in_assistance_unit * income
        )
        return case_countable_income(
            *_income_before_child_support(spm_unit, period), monthly_support
        )

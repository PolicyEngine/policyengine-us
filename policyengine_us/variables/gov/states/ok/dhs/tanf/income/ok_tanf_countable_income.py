from policyengine_us.model_api import *


def _unearned_income(person, period):
    gross = person("tanf_gross_unearned_income", period)
    if period.start.date < date(2015, 10, 1):
        return gross
    return gross + (
        person("tanf_child_support_income", period)
        - person("child_support_received", period)
    )


class ok_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
        # PDF pages 564-565
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=564",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-39: Unearned income counted at gross amount
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unearned_income = spm_unit.sum(member * _unearned_income(person, period))
        earned_income = spm_unit("ok_tanf_countable_earned_income", period)
        # OAC 340:10-3-33(b) exempts dependent care expenses from earnings.
        dependent_care = spm_unit("ok_tanf_dependent_care_deduction", period)
        earned_after_care = max_(earned_income - dependent_care, 0)
        return max_(earned_after_care + unearned_income, 0)

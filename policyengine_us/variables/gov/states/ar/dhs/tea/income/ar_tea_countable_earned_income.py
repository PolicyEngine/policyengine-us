from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea.income._ar_tea_income import (
    countable_gross_earned_income,
)


class ar_tea_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52672&subChapterID=230&subPartID=7993&titleID=20",
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52682&subChapterID=230&subPartID=7993&titleID=20",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        income = parameters(period).gov.states.ar.dhs.tea.income
        p = income.work_deduction
        gross_earned = countable_gross_earned_income(spm_unit, period, income)

        # Step 1: Apply 20% work expense deduction (applies to all)
        after_work_expense = gross_earned * (1 - p.expense_rate)

        # Step 2: Apply 60% work incentive deduction (only for ongoing recipients)
        is_enrolled = spm_unit("is_tanf_enrolled", period)

        # For initial applicants: only 20% work expense deduction
        # For ongoing recipients: 20% work expense + 60% work incentive
        return where(
            is_enrolled,
            after_work_expense * (1 - p.incentive_rate),
            after_work_expense,
        )

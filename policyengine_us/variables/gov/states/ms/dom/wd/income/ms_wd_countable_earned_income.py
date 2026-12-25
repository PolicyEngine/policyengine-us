from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dom.wd.income._ms_wd_marital_income import (
    ms_wd_marital_income,
)


class ms_wd_countable_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi Working Disabled countable earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Countable earned income for Mississippi's Working Disabled program. "
        "This applies the remaining general income exclusion, the flat earned "
        "income exclusion, and the one-half earned-income remainder exclusion. "
        "Student earned income, impairment-related work expenses, blind work "
        "expenses, and PASS exclusions are not modeled."
    )
    reference = (
        "https://medicaid.ms.gov/wp-content/uploads/2025/07/Chapter-400-ABD-and-MAGI-Eligibility-Criteria-and-Budgeting.-Revised-July-2025v2.pdf#page=32",
        "https://www.medicaid.ms.gov/wp-content/uploads/2014/01/Admin-Code-Part-104.pdf#page=23",
        "https://www.medicaid.ms.gov/wp-content/uploads/2014/01/Admin-Code-Part-104.pdf#page=24",
        # Income an ineligible spouse uses for court-ordered support is excluded
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=48",
        # Allocations to ineligible children come off an ineligible spouse's income
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=52",
    )
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dom.wd.eligibility.income.exclusions
        unearned_income, earned_income = ms_wd_marital_income(person, period)
        unearned_income = max_(unearned_income, 0)
        remaining_general_exclusion = max_(p.general - unearned_income, 0)
        earned_after_general = max_(earned_income - remaining_general_exclusion, 0)
        earned_after_flat = max_(earned_after_general - p.earned.amount, 0)
        return earned_after_flat * (1 - p.earned.remainder_disregard)

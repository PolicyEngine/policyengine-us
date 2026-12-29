from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dom.wd.income._ms_wd_marital_income import (
    ms_wd_marital_income,
)


class ms_wd_countable_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi Working Disabled countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://medicaid.ms.gov/wp-content/uploads/2025/07/Chapter-400-ABD-and-MAGI-Eligibility-Criteria-and-Budgeting.-Revised-July-2025v2.pdf#page=32",
        # Income an ineligible spouse uses for court-ordered support is excluded
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=48",
        # Allocations to ineligible children come off an ineligible spouse's income
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=52",
    )
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dom.wd.eligibility.income
        unearned_income, _ = ms_wd_marital_income(person, period)
        return max_(unearned_income - p.exclusions.general, 0)

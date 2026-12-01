from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.aabd.income.earned.il_aabd_earned_income_after_exemption_person import (
    earned_income_after_disregards,
)


class il_hbi_senior_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Illinois HBIS countable income using AABD methodology"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=161600",
        "https://www.dhs.state.il.us/page.aspx?item=16387",
        "https://www.dhs.state.il.us/page.aspx?item=16390",
        "https://www.dhs.state.il.us/page.aspx?item=16394",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        unearned_income = person("il_aabd_gross_unearned_income", period) - person(
            "ssi", period
        )
        contributions = add(person, period, ["alimony_income"])
        unearned_disregard = min_(max_(unearned_income - contributions, 0), p.flat)
        countable_unearned_income = max_(unearned_income - unearned_disregard, 0)

        earned_income = person("il_aabd_gross_earned_income", period)
        expenses = person("il_aabd_expense_exemption_person", period)
        countable_earned_income = earned_income_after_disregards(
            earned_income - expenses,
            p.flat - unearned_disregard,
            person("is_blind", period),
            p,
        )
        return countable_earned_income + countable_unearned_income

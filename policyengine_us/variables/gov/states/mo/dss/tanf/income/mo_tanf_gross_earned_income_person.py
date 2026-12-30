from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class mo_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Missouri TANF gross earned income for one earner"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Earnings with each source counted at no less than zero. Losses are "
        "added back to tanf_gross_earned_income, so when that total is entered "
        "directly, do not also enter a loss for the same person."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-25/"
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        return max_(person("tanf_gross_earned_income", period), 0)

    # The list of earnings sources starts in July 2010.
    def formula_2010_07_01(person, period, parameters):
        # DSS Manual 0210.015.25: "In no case may the expenses of producing
        # income from a given source exceed income from that source."
        total = person("tanf_gross_earned_income", period)
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
        losses = np.zeros(person.count)
        for source in sources:
            losses += max_(-person(source, period), 0)
        profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
        return max_(total + losses, 0) + profit

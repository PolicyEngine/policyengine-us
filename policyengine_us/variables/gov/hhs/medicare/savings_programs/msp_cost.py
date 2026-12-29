from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def _msp_cost_for_month(person, month):
    cost = person("msp_benefit_value", month) + person("qmb_cost_sharing", month)
    if not cost.any():
        return cost
    enrolled = person("medicaid_enrolled", month.this_year)
    if not (enrolled & (cost != 0)).any():
        return cost
    # Before the model's parameter history only annual enrollment is available.
    if month.start.year >= FIRST_MODELED_YEAR:
        enrolled = enrolled & person("medicaid_covered_in_month_if_enrolled", month)
    return where(enrolled, 0, cost)


class msp_cost(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Savings Program cost"
    definition_period = YEAR
    reference = (
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E",
        "https://www.law.cornell.edu/uscode/text/42/1396d#p_3",
    )
    documentation = (
        "Annual limited-benefit Medicare Savings Program cost. Exclude months "
        "with full Medicaid coverage to avoid double counting those benefits."
    )

    def formula(person, period, parameters):
        return sum(
            _msp_cost_for_month(person, month) for month in period.get_subperiods(MONTH)
        )

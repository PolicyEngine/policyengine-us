from policyengine_us.model_api import *


class in_ui_weekly_payable(Variable):
    """Weekly payment after the earnings test and disregard.

    IC 22-4-3-2 sets the gross earnings limit. IC 22-4-2-2, 22-4-5-1
    and 22-4-15-4 determine the reduction for earnings above the disregard.
    """

    value_type = float
    entity = Person
    label = "Indiana UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "in_ui_monetarily_eligible"
    reference = (
        "https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_2.pdf#page=2",
        "https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_3.pdf#page=1",
        "https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_5.pdf#page=1",
        "https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_15.pdf#page=7",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states["in"].dwd.unemployment_insurance.partial
        weekly_benefit_amount = person("in_ui_weekly_benefit_amount", period)
        earnings = person("in_ui_gross_weekly_earnings", period)
        earnings_reduction = max_(earnings - p.disregard, 0)
        return where(
            earnings < weekly_benefit_amount,
            weekly_benefit_amount - earnings_reduction,
            0,
        )

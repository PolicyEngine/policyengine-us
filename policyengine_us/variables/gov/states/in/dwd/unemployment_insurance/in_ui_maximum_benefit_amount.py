from policyengine_us.model_api import *


class in_ui_maximum_benefit_amount(Variable):
    """Regular benefit-year dollar cap (IC 22-4-12-4(a))."""

    value_type = float
    entity = Person
    label = "Indiana UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "in_ui_monetarily_eligible"
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_12.pdf#page=3",)

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states["in"].dwd.unemployment_insurance.mba
        weekly_benefit_amount = person("in_ui_weekly_benefit_amount", period)
        base_period_wages = person("in_ui_base_period_wages", period)
        return np.floor(
            min_(
                weekly_benefit_amount * p.max_weeks,
                base_period_wages * p.base_period_wages_share,
            )
        )

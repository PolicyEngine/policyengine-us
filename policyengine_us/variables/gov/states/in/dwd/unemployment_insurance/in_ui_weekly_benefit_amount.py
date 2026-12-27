from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class in_ui_weekly_benefit_amount(Variable):
    """Full weekly benefit rate based on wage credits (IC 22-4-12-2).

    The $4,200 minimum qualifying base-period wages yield a $37 minimum
    payable weekly rate for regular claims.
    """

    value_type = float
    entity = Person
    label = "Indiana UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_12.pdf#page=2",)

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states["in"].dwd.unemployment_insurance.wba
        base_period_wages = person("in_ui_base_period_wages", period)
        # Work in whole cents before taking a percentage and rounding down.
        wages_cents = whole_cents(base_period_wages)
        replaced_cents = np.round(wages_cents * p.replacement_rate, 6)
        weekly_benefit = np.floor(replaced_cents / (p.base_period_weeks * 100))
        return clip(weekly_benefit, 0, p.max_amount)

from policyengine_us.model_api import *


class fl_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Florida UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.FL
    reference = ("https://www.flsenate.gov/Laws/Statutes/2026/443.111",)

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance.mba
        base_period_wages = max_(person("fl_ui_base_period_wages", period), 0)
        wba = person("fl_ui_weekly_benefit_amount", period)
        max_weeks = person("fl_ui_max_weeks", period)
        # § 443.111(5)(b): the lesser of 25% of base period wages, the
        # statewide dollar cap, and WBA times maximum weeks, rounded down.
        return np.floor(
            min_(
                min_(base_period_wages * p.base_period_wages_share, p.max_amount),
                wba * max_weeks,
            )
        )

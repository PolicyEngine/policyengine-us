from policyengine_us.model_api import *


class co_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Colorado Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = "https://olls.info/crs/crs2026-title-08.pdf#page=1333"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.eligibility
        base_period_wages = person("co_ui_base_period_wages", period)
        wba = person("co_ui_weekly_benefit_amount", period)
        # § 8-73-107(1)(e): the greater of the wage floor and 40 times WBA.
        return base_period_wages >= max_(
            p.min_base_period_wages, p.wba_multiplier * wba
        )

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.dol.unemployment_insurance.ny_ui_benefit_week_start_day import (
    ny_ui_maximum_benefit_rate,
)


class ny_ui_weekly_benefit_rate(Variable):
    value_type = float
    entity = Person
    label = "New York unemployment insurance weekly benefit rate"
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/LAB/590"
    defined_for = StateCode.NY

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance.benefit
        raw_weekly_benefit_rate = person("ny_ui_raw_weekly_benefit_rate", period)
        # § 590(5)(a): the maximum increases on the first Monday of October
        # 2025, including for existing claims (NYSDOL maximum benefit rate FAQ).
        maximum = ny_ui_maximum_benefit_rate(person, period, parameters)
        return where(
            raw_weekly_benefit_rate > 0,
            min_(max_(raw_weekly_benefit_rate, p.min_amount), maximum),
            0,
        )

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
)


class ky_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243"

    def formula(person, period, parameters):
        wages = person("ky_ui_base_period_wages", period)

        def weekly_amount(q):
            p = q.gov.states.ky.elc.unemployment_insurance.wba
            # The statute does not specify WBA rounding. The Kentucky Career Center
            # benefits calculator rounds half up to the nearest dollar, then applies
            # the minimum and maximum:
            # https://kcc.ky.gov/Style%20Library/UICalculator.js
            # Wages are held in single precision, so go back to whole cents before
            # taking a percentage and rounding.
            wages_cents = whole_cents(wages)
            calculated_cents = np.round(wages_cents * p.base_period_wages_rate, 6)
            calculated = np.floor((calculated_cents + 50) / 100)
            return min_(max_(calculated, p.min_amount), p.max_amount)

        return read_at_benefit_year_start(person, period, parameters, weekly_amount)

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
)


class wy_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Wyoming UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=37",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.wba
        # W.S. 27-3-303(a): the minimum and maximum apply "only to the benefit
        # year beginning on or after July 1", so they are read on the day the
        # claimant's benefit year begins.
        min_amount = read_at_benefit_year_start(
            person,
            period,
            parameters,
            lambda q: q.gov.states.wy.dws.unemployment_insurance.wba.min_amount,
        )
        max_amount = read_at_benefit_year_start(
            person,
            period,
            parameters,
            lambda q: q.gov.states.wy.dws.unemployment_insurance.wba.max_amount,
        )
        high_quarter_wages = max_(person("wy_ui_high_quarter_wages", period), 0)
        unbounded_amount = np.floor(high_quarter_wages * p.high_quarter_rate)
        return min_(max_(unbounded_amount, min_amount), max_amount)

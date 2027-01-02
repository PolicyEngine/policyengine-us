from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class wy_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Wyoming UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=38",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.mba
        weekly_benefit_amount = person("wy_ui_weekly_benefit_amount", period)
        base_period_wages = max_(
            claim_wages(person)("wy_ui_base_period_wages", period), 0
        )
        # Take the exact share of whole cents. The rounding to a millionth of a cent
        # only removes float64 error, so that an exact WBA multiple stays put.
        wage_limit_cents = np.round(
            whole_cents(base_period_wages) * p.base_period_wage_rate, 6
        )
        wba_cents = whole_cents(weekly_benefit_amount)
        lower_limit_cents = min_(wage_limit_cents, wba_cents * p.max_weeks)
        # W.S. 27-3-304: the lesser limit is "computed to the next higher multiple
        # of his weekly benefit", with no rounding to cents before that.
        return np.ceil(lower_limit_cents / wba_cents) * weekly_benefit_amount

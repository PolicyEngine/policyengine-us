from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states.unemployment_insurance_benefits_already_paid import (
    read_for_known_balance,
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
        # Whole cents, as the eligibility tests read these wages.
        # The rounding to a millionth of a cent only removes float64 error.
        high_quarter_cents = whole_cents(
            max_(claim_wages(person)("wy_ui_high_quarter_wages", period), 0)
        )
        unbounded_amount = np.floor(
            np.round(high_quarter_cents * p.high_quarter_rate, 6) / 100
        )

        # W.S. 27-3-303(a): the minimum and maximum apply "only to the benefit
        # year beginning on or after July 1", so they are read on the day the
        # claimant's benefit year begins.
        def bounded_amount(q):
            limits = q.gov.states.wy.dws.unemployment_insurance.wba
            return min_(max_(unbounded_amount, limits.min_amount), limits.max_amount)

        return read_for_known_balance(
            person, period, parameters, "2023-07-02", bounded_amount
        )

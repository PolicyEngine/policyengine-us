from policyengine_us.model_api import *


class al_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-72"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.wba
        # Section 25-4-72(b): use integer cents and round dollar ties down.
        wage_cents = np.round(
            (
                person("al_ui_high_quarter_wages", period)
                + person("al_ui_second_high_quarter_wages", period)
            )
            * 100
        ).astype(int)
        raw_cents = wage_cents / p.divisor
        # One precision unit less than 50 cents preserves the exact-tie drop.
        rounded_dollars = np.floor(
            (wage_cents + p.divisor * 50 - 1) / (p.divisor * 100)
        )
        return where(
            raw_cents <= p.minimum_raw_amount * 100,
            0,
            min_(rounded_dollars, p.max_amount),
        )

from policyengine_us.model_api import *


class al_ui_weekly_benefit_amount(Variable):
    """Weekly benefit amount under Ala. Code § 25-4-72(b): "one twenty-sixth
    of the average of the wages for insured work paid to the individual
    during the two quarters of his or her base period in which the total
    wages were the highest", which is their sum divided by 52. An amount "not
    in excess of" $44.50 before rounding gives no weekly benefit amount
    ((b)(2)); otherwise a fraction above 50 cents rounds up and 50 cents or
    less is dropped ((b)(1)), and the result is capped at $275 ((b)(5)).
    Computed in whole cents. The amount shows whether or not the claimant
    meets § 25-4-77(a)(6); al_ui pays only when it does.
    """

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
        # The raw amount is wage_cents / (divisor x 100) dollars. Adding
        # divisor x 50 - 1 before the floor rounds a fraction above 50 cents
        # up and drops a fraction of 50 cents or less.
        rounded_dollars = np.floor(
            (wage_cents + p.divisor * 50 - 1) / (p.divisor * 100)
        )
        return where(
            raw_cents <= p.minimum_raw_amount * 100,
            0,
            min_(rounded_dollars, p.max_amount),
        )

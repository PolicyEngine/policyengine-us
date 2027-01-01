from policyengine_us.model_api import *


class al_ui_weekly_payable(Variable):
    """Benefit payable for one claimed week under Ala. Code § 25-4-73(a): the
    weekly benefit amount "less that part of the wages, if any, payable to him
    or her with respect to such week which is in excess of one third of the
    weekly benefit amount", computed to the nearest dollar.

    Under § 25-4-71 an individual is partially unemployed only in a week of
    less than full-time work with wages payable below the weekly benefit
    amount, so wages at or above the weekly benefit amount pay nothing. The
    formula does not test hours; weeks_unemployed carries the § 25-4-71
    definition. Amounts are computed in whole cents, and an exact 50 cents
    rounds up because the section names no tie rule (with a $150 weekly
    benefit amount, wages of $100.50 leave $99.50, which pays $100). Ala.
    Admin. Code r. 480-4-3-.33 still prints a $15 disregard; the model
    applies the statute's one third (source-conflict candidate
    us-al:ui-partial-earnings-disregard).
    """

    value_type = float
    entity = Person
    label = "Alabama UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "al_ui_monetarily_eligible"
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-71",
        "https://alaleg.gov/code-of-alabama?section=25-4-73",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.partial
        wba = person("al_ui_weekly_benefit_amount", period)
        earnings = max_(person("al_ui_gross_weekly_earnings", period), 0)
        wba_cents = np.round(wba.astype(np.float64) * 100)
        earnings_cents = np.round(earnings.astype(np.float64) * 100)
        # Candidate: us-al:ui-partial-earnings-disregard
        excess_cents = max_(earnings_cents - p.disregard_rate * wba_cents, 0)
        benefit_cents = wba_cents - excess_cents
        # § 25-4-73(a): nearest multiple of one dollar, an exact 50 cents up.
        benefit = np.floor((benefit_cents + 50) / 100)
        # § 25-4-71: wages at or above the weekly benefit amount end partial
        # unemployment for the week.
        return where(earnings_cents < wba_cents, benefit, 0)

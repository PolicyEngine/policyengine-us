from policyengine_us.model_api import *


class ok_ui_weekly_payable(Variable):
    """Oklahoma UI payment for one claimed week under 40 O.S. 2-105: the
    weekly benefit amount less the week's wages in excess of $100, rounded
    down to the dollar under 2-102. Under 1-217(B)(1) and (C), a week of
    less than full-time work counts as unemployment only while wages are
    less than the weekly benefit amount plus $100, so a week at or above
    that line pays nothing.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ok_ui_monetarily_eligible"
    reference = (
        # PDF pages 45, 54, 56
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=45",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.partial
        wba_cents = np.round(
            person("ok_ui_weekly_benefit_amount", period) * 100
        ).astype(int)
        earnings_cents = np.round(
            person("ok_ui_gross_weekly_earnings", period) * 100
        ).astype(int)
        disregard_cents = int(p.disregard * 100)
        reduction = max_(earnings_cents - disregard_cents, 0)
        payable_cents = max_(wba_cents - reduction, 0)
        # 40 O.S. 2-102 rounds a payment down to the next lower dollar.
        return (payable_cents // 100) * (earnings_cents < wba_cents + disregard_cents)

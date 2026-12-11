from policyengine_us.model_api import *


class wi_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "wi_ui_monetarily_eligible"
    reference = (
        # PDF pages 23-24
        "https://docs.legis.wisconsin.gov/statutes/statutes/108.pdf#page=23",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance.partial
        weekly_rate = person("wi_ui_weekly_benefit_amount", period)
        earnings = person("wi_ui_gross_weekly_earnings", period).astype(np.float64)
        # Candidate: us-wi:ui-partial-reduction-cent-rounding
        reduction = p.reduction_rate * max_(earnings - p.disregard, 0)
        payment = np.floor(weekly_rate - reduction)
        return where(
            (earnings <= p.max_earnings) & (payment >= p.min_payment), payment, 0
        )

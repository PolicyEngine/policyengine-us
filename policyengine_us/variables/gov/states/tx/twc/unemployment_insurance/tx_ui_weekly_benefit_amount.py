from policyengine_us.model_api import *


class tx_ui_weekly_benefit_amount(Variable):
    """Potential weekly benefit for total unemployment before eligibility."""

    value_type = float
    entity = Person
    label = "Texas UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.002",
        "https://www.twc.texas.gov/programs/unemployment-benefits/eligibility-benefit-amounts",
    )

    def formula_2026(person, period, parameters):
        wba = parameters(period).gov.states.tx.twc.unemployment_insurance.wba
        # § 207.002(d) updates the limits on October 1. Apply the limits
        # in force when the claim became effective under § 207.002(e).
        october = f"{period.start.year}-10-01"
        october_wba = parameters(october).gov.states.tx.twc.unemployment_insurance.wba
        claim_start_month = person("tx_ui_claim_start_month", period)
        october_or_later = claim_start_month >= 10
        minimum = where(october_or_later, october_wba.min_amount, wba.min_amount)
        maximum = where(october_or_later, october_wba.max_amount, wba.max_amount)

        high_quarter_wages = person("tx_ui_high_quarter_wages", period)
        # Candidate: us-tx:ui-benefit-rounding
        # § 207.006 rounds an individual's benefit rate up to the next dollar.
        rounded_benefit = np.ceil(high_quarter_wages / wba.divisor)
        return clip(rounded_benefit, minimum, maximum)

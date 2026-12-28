from policyengine_us.model_api import *


class tx_ui_weekly_payable(Variable):
    """Weekly Texas unemployment benefits after the earnings disregard."""

    value_type = float
    entity = Person
    label = "Texas UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "tx_ui_monetarily_eligible"
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.201.htm#201.091",
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.003",
        "https://www.twc.texas.gov/files/jobseekers/calculate-report-earnings-twc.pdf#page=4",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tx.twc.unemployment_insurance.partial
        weekly_benefit = person("tx_ui_weekly_benefit_amount", period)
        weekly_earnings = person("tx_ui_gross_weekly_earnings", period)

        disregard = max_(p.min_disregard, p.disregard_rate * weekly_benefit)
        # Candidate: us-tx:ui-partial-earnings-reported-in-dollars
        excess_earnings = max_(weekly_earnings - disregard, 0)
        # Candidate: us-tx:ui-benefit-rounding
        return np.ceil(max_(weekly_benefit - excess_earnings, 0))

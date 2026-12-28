from policyengine_us.model_api import *


class tx_ui_maximum_benefit_amount(Variable):
    """Maximum Texas regular unemployment benefits within a benefit year."""

    value_type = float
    entity = Person
    label = "Texas UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "tx_ui_monetarily_eligible"
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.005",
        "https://efte.twc.texas.gov/cbtax.js",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tx.twc.unemployment_insurance.mba
        weekly_benefit = person("tx_ui_weekly_benefit_amount", period)
        base_period_wages = person("tx_ui_base_period_wages", period)

        # Compute the 27% share from whole cents to preserve the legal
        # rounding boundary when wage inputs are stored as float32.
        wages_in_cents = np.rint(base_period_wages.astype(np.float64) * 100)
        wages_percentage = 100 * p.base_period_wages_share
        wages_cap = wages_in_cents * wages_percentage / 10_000
        # Candidate: us-tx:ui-benefit-rounding
        return np.ceil(min_(p.max_weeks * weekly_benefit, wages_cap))

from policyengine_us.model_api import *


class mo_ui_weekly_payable(Variable):
    """Weekly Missouri UI payment after the earnings reduction."""

    value_type = float
    entity = Person
    label = "Missouri UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mo_ui_monetarily_eligible"
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.030",
        "https://labor.mo.gov/des/unemployed-workers/help-topics",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance.partial
        wba_cents = (
            person("mo_ui_weekly_benefit_amount", period).astype(np.float64) * 100
        )
        gross_weekly_earnings = person("mo_ui_gross_weekly_earnings", period)
        earnings_cents = np.rint(gross_weekly_earnings.astype(np.float64) * 100)
        disregard_cents = max_(p.disregard_amount * 100, wba_cents * p.disregard_rate)
        # Candidate: us-mo:ui-partial-wage-treatment
        reduction_cents = max_(earnings_cents - disregard_cents, 0)
        return np.floor(max_(wba_cents - reduction_cents, 0) / 100)

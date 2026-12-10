from policyengine_us.model_api import *


class mn_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Minnesota UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mn_ui_monetarily_eligible"
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.085#stat.268.085.5",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.034",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.deed.unemployment_insurance.partial
        weekly_benefit_amount = person("mn_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = person("mn_ui_gross_weekly_earnings", period)
        # Subdivision 5(d) allows reporting deductible earnings in whole dollars.
        reported_earnings = np.floor(max_(gross_weekly_earnings, 0))
        reduction = reported_earnings * p.earnings_reduction_rate
        return where(
            reported_earnings < weekly_benefit_amount,
            np.floor(weekly_benefit_amount - reduction),
            0,
        )

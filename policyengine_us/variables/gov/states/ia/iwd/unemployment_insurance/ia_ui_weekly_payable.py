from policyengine_us.model_api import *


class ia_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/96.1A.pdf#page=10",
        "https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.partial
        wba = person("ia_ui_weekly_benefit_amount", period)
        earnings = person("ia_ui_gross_weekly_earnings", period)
        reduction = max_(earnings - p.disregard_rate * wba, 0)
        partial = np.floor(max_(wba - reduction, 0))
        return where(earnings < wba + p.excessive_earnings_amount, partial, 0)

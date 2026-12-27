from policyengine_us.model_api import *


class sd_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "South Dakota UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "sd_ui_monetarily_eligible"
    reference = (
        "https://sdlegislature.gov/api/Statutes/Statute/61-6-5",
        "https://sdlegislature.gov/api/Statutes/Statute/61-1-51",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance.partial
        wba = person("sd_ui_weekly_benefit_amount", period)
        earnings = max_(person("sd_ui_gross_weekly_earnings", period), 0)
        reduction = p.reduction_rate * max_(earnings - p.disregard, 0)
        partial_benefit = np.floor(max_(wba - reduction, 0))
        return where(earnings < wba, partial_benefit, 0)

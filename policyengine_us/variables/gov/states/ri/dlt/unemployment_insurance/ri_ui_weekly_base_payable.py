from policyengine_us.model_api import *


class ri_ui_weekly_base_payable(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI weekly payable benefit before dependents' allowance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-7.htm",
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.partial
        wba = person("ri_ui_weekly_benefit_amount", period)
        earnings = person("ri_ui_gross_weekly_earnings", period)
        disregard = np.floor(p.disregard_rate * wba)
        payable = max_(wba - max_(earnings - disregard, 0), 0)
        return where(earnings < p.earnings_ceiling_rate * wba, payable, 0)

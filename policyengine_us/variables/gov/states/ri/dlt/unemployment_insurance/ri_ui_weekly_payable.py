from policyengine_us.model_api import *


class ri_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI weekly payable benefit"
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
        base_payable = max_(wba - max_(earnings - disregard, 0), 0)
        base_payable = where(earnings < p.earnings_ceiling_rate * wba, base_payable, 0)
        full_allowance = person("ri_ui_dependent_allowance", period)
        # § 28-44-6(b)(1) prorates the allowance by partial WBA / full WBA.
        allowance = np.floor(full_allowance * base_payable / wba)
        return base_payable + allowance

from policyengine_us.model_api import *


class fl_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Florida UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "fl_ui_monetarily_eligible"
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2026/443.111",
        "https://www.flsenate.gov/Laws/Statutes/2026/443.036",
        # PDF pages 22-23
        "https://www.floridajobs.org/docs/reemployment-assistance-center/unemployment/bri/bri_english.pdf#page=22",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period)
        disregard = (
            p.gov.states.fl.commerce.unemployment_insurance.partial.disregard_multiplier
            * p.gov.dol.minimum_wage
        )
        wba = person("fl_ui_weekly_benefit_amount", period)
        earnings = person("fl_ui_gross_weekly_earnings", period)
        # § 443.111(4)(b): disregard eight times the federal minimum wage,
        # then subtract excess earnings and round down to a whole dollar.
        payable = np.floor(max_(wba - max_(earnings - disregard, 0), 0))
        # § 443.036(44)(a): partial unemployment requires earnings below WBA.
        return where(earnings < wba, payable, 0)

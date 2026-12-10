from policyengine_us.model_api import *


class la_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Louisiana Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance
        bpw = person("la_ui_base_period_wages", period)
        hqw = person("la_ui_high_quarter_wages", period)
        return (bpw >= p.eligibility.min_base_period_wages) & (
            bpw >= p.eligibility.high_quarter_wage_multiplier * hqw
        )

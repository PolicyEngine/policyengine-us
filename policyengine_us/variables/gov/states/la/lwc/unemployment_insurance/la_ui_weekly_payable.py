from policyengine_us.model_api import *


class la_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Louisiana UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/legis/ViewDocument.aspx?d=1475235#page=17",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83609",
    )

    def formula(person, period, parameters):
        # Use the August determination because annual variables cannot identify
        # an individual claim date; this represents present law after Act 184.
        august = period.first_month.offset(7, "month")
        p = parameters(august).gov.states.la.lwc.unemployment_insurance.partial
        wba = person("la_ui_weekly_benefit_amount", period)
        earnings = person("la_ui_gross_weekly_earnings", period)
        disregard = wba * p.disregard_rate
        payable = np.floor(max_(wba - max_(earnings - disregard, 0), 0))
        return where(earnings < wba, payable, 0)

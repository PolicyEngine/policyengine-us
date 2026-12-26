from policyengine_us.model_api import *


class la_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Louisiana UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83606",
        "https://www.legis.la.gov/legis/ViewDocument.aspx?d=1475235#page=17",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83609",
    )

    def formula(person, period, parameters):
        # Annual variables cannot identify a claim week, so read the rules in
        # force in August; from 2026, that is the rule after Act 184.
        august = period.first_month.offset(7, "month")
        p = parameters(august).gov.states.la.lwc.unemployment_insurance.partial
        wba = person("la_ui_weekly_benefit_amount", period)
        earnings = person("la_ui_gross_weekly_earnings", period)
        disregard = min_(wba * p.disregard_rate, p.disregard_cap)
        # R.S. 23:1596 rounds each week's payment down to the dollar.
        payable = np.floor(max_(wba - max_(earnings - disregard, 0), 0))
        return where(earnings < wba, payable, 0)

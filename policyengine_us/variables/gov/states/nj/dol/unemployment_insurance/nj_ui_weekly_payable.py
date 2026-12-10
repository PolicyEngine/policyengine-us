from policyengine_us.model_api import *


class nj_ui_weekly_payable(Variable):
    """Weekly payment under N.J.S.A. 43:21-3(b): WBA less remuneration above
    the greater of $5 or 20% of WBA with the fractional dollar omitted, with
    the result rounded down. Earnings at or above WBA pay zero because the week
    is not unemployment under N.J.S.A. 43:21-19(m)(1)(A).
    """

    value_type = float
    entity = Person
    label = "New Jersey UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nj_ui_monetarily_eligible"
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.partial
        wba = person("nj_ui_weekly_benefit_amount", period)
        earnings = max_(person("nj_ui_gross_weekly_earnings", period), 0)
        disregard = max_(np.floor(wba * p.disregard_rate), p.minimum_disregard)
        payment = np.floor(max_(wba - max_(earnings - disregard, 0), 0))
        # § 43:21-19(m)(1)-(2): at the WBA plus its disregard the statutory
        # remuneration reaches the WBA, so the week is no longer unemployment.
        return where(earnings < wba + disregard, payment, 0)

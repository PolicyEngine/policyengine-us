from policyengine_us.model_api import *


class nj_ui_monetarily_eligible(Variable):
    """Monetary eligibility under N.J.S.A. 43:21-4(e)(4): at least 20
    statutory base weeks, or the alternative earnings amount.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for New Jersey UI"
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41225?f=templates$fn=document-frameset.htm"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.eligibility
        base_weeks = person("nj_ui_base_weeks", period)
        wages = person("nj_ui_base_period_wages", period)
        return (base_weeks >= p.base_weeks) | (wages >= p.alternative_earnings)

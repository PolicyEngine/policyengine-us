from policyengine_us.model_api import *


class nj_ui_maximum_benefit_amount(Variable):
    """Maximum dollar total under N.J.S.A. 43:21-3(d): base weeks times the
    weekly benefit rate, limited to 26 times that rate.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nj_ui_monetarily_eligible"
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.mba
        weeks = min_(person("nj_ui_base_weeks", period), p.max_weeks)
        return np.floor(weeks * person("nj_ui_weekly_benefit_amount", period))

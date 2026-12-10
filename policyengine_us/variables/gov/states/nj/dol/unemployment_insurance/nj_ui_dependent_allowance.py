from policyengine_us.model_api import *


class nj_ui_dependent_allowance(Variable):
    """Dependency addition under N.J.S.A. 43:21-3(c)(2)(A): 7% for the first
    dependent and 4% for each of the next two, with the combined rate rounded
    down and capped at the maximum weekly benefit rate.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        wages_cents = np.round(person("nj_ui_base_period_wages", period) * 100)
        weeks = min_(max_(person("nj_ui_base_weeks", period), 1), 52)
        basic = min_(np.floor(wages_cents * 60 / (weeks * 10_000)), p.wba.max_amount)
        count = min_(person("nj_ui_dependent_count", period), 3)
        rate = (
            where(count >= 1, p.dependents.first, 0)
            + max_(count - 1, 0) * p.dependents.additional
        )
        total = min_(np.floor(basic * (1 + rate)), p.wba.max_amount)
        return total - basic

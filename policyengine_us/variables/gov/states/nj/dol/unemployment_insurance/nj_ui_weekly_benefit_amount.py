from policyengine_us.model_api import *


class nj_ui_weekly_benefit_amount(Variable):
    """Weekly benefit under N.J.S.A. 43:21-3(c): 60% of average weekly wage,
    rounded down to a dollar, plus the separately rounded dependency allowance,
    capped at the annual maximum.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.wba
        wages_cents = np.round(person("nj_ui_base_period_wages", period) * 100)
        # § 43:21-19(u) uses no more than 52 base weeks in the divisor.
        weeks = min_(max_(person("nj_ui_base_weeks", period), 1), 52)
        basic = min_(np.floor(wages_cents * 60 / (weeks * 10_000)), p.max_amount)
        return basic + person("nj_ui_dependent_allowance", period)

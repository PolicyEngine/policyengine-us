from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.nj.dol.unemployment_insurance._claim import (
    claim_amount,
)


class nj_ui_weekly_benefit_amount(Variable):
    """Weekly benefit rate under N.J.S.A. 43:21-3(c): 60% of the average
    weekly wage, computed to the next lower dollar and capped at the maximum
    weekly benefit rate (§ 43:21-3(c)(1)), plus the dependency allowance
    (§ 43:21-3(c)(2)). The average weekly wage is total base-year wages divided
    by base weeks, with no more than 52 base weeks in the divisor
    (§ 43:21-19(u)). With no base weeks there is no average weekly wage, so
    the rate is $0. New Jersey sets no minimum weekly benefit; a claimant whose
    20 base weeks each pay at least the base-week amount has a rate of at
    least 60% of that amount ($186 in 2026).
    """

    value_type = float
    entity = Person
    label = "New Jersey UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/index.shtml",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.wba
        base_weeks = person("nj_ui_base_weeks", period)
        # Whole cents in float64: in float32, wages times the rate lose the
        # exact cent above about $44,700 and can move the floor by a dollar.
        wages = max_(claim_wages(person)("nj_ui_base_period_wages", period), 0)
        wages_cents = np.round(np.asarray(wages, dtype=np.float64) * 100)
        # § 43:21-19(u): no more than 52 base weeks in the divisor.
        divisor = min_(max_(base_weeks, 1), p.max_base_weeks)
        # § 43:21-3(c)(1): 60% of the average weekly wage, computed to the
        # next lower multiple of $1.00, up to the maximum.
        basic = min_(
            np.floor(np.round(wages_cents * p.rate / divisor, 6) / 100),
            claim_amount(
                person,
                period,
                parameters,
                lambda ui: ui.wba.max_amount,
                first_year=2013,
            ),
        )
        basic = where(base_weeks > 0, basic, 0)
        return basic + person("nj_ui_dependent_allowance", period)

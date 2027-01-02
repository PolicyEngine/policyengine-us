from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.nj.dol.unemployment_insurance._claim import (
    claim_amount,
)


class nj_ui_dependent_allowance(Variable):
    """Dependency benefits under N.J.S.A. 43:21-3(c)(2)(A): the weekly benefit
    rate from § 43:21-3(c)(1) is increased by 7% for the first dependent and 4%
    each for the next two (at most three), computed to the next lower dollar,
    and the increased rate may not exceed the maximum weekly benefit rate. This
    variable is the increase over the § 43:21-3(c)(1) rate. Section
    43:21-3(c)(2)(C) fixes the determination for the benefit year. See
    nj_ui_dependent_count for who counts and when no allowance applies.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/howtoapply/dependencybenefits.shtml",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        base_weeks = person("nj_ui_base_weeks", period)
        maximum = claim_amount(
            person, period, parameters, lambda ui: ui.wba.max_amount, first_year=2013
        )
        # The § 43:21-3(c)(1) rate, computed as in nj_ui_weekly_benefit_amount.
        wages = max_(claim_wages(person)("nj_ui_base_period_wages", period), 0)
        wages_cents = np.round(np.asarray(wages, dtype=np.float64) * 100)
        divisor = min_(max_(base_weeks, 1), p.wba.max_base_weeks)
        basic = min_(
            np.floor(np.round(wages_cents * p.wba.rate / divisor, 6) / 100),
            maximum,
        )
        basic = where(base_weeks > 0, basic, 0)
        count = min_(
            max_(person("nj_ui_dependent_count", period), 0),
            p.dependents.max_count,
        )
        rate = (
            where(count >= 1, p.dependents.first, 0)
            + max_(count - 1, 0) * p.dependents.additional
        )
        # § 43:21-3(c)(2)(A): the increased rate is computed to the next lower
        # multiple of $1.00 and capped at the § 43:21-3(c)(1) maximum.
        # Rounding to six places first keeps 400 x 1.15 from flooring to $459.
        total = min_(np.floor(np.round(basic * (1 + rate), 6)), maximum)
        return total - basic

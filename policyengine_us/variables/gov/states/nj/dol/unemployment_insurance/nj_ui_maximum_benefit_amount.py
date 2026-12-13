from policyengine_us.model_api import *


class nj_ui_maximum_benefit_amount(Variable):
    """Maximum total benefits in a benefit year under N.J.S.A. 43:21-3(d):
    base weeks times the weekly benefit rate, dependency allowance included,
    adjusted to the next lower dollar (§ 43:21-3(d)(1)(B)(i)), and no more
    than 26 times that rate (§ 43:21-3(d)(2)). The limit is a dollar total,
    not a count of weekly payments (source-conflict candidate
    us-nj:ui-maximum-benefits-26-weeks). It applies only to a claimant who
    meets the monetary tests. The one-and-one-half-times limit of
    § 43:21-3(d)(2) for a claimant who qualifies under both § 43:21-4(c) and
    (f) is not modeled.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nj_ui_monetarily_eligible"
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/index.shtml",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.mba
        weekly_benefit_amount = person("nj_ui_weekly_benefit_amount", period)
        base_weeks = max_(person("nj_ui_base_weeks", period), 0)
        # § 43:21-3(d)(1)(B)(i): base weeks times the weekly benefit rate;
        # § 43:21-3(d)(2): at most 26 times that rate in a benefit year.
        # Candidate: us-nj:ui-maximum-benefits-26-weeks
        weeks = min_(base_weeks, p.max_weeks)
        return np.floor(weeks * weekly_benefit_amount)

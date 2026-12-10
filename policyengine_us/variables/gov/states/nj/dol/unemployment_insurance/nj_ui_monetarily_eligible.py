from policyengine_us.model_api import *


class nj_ui_monetarily_eligible(Variable):
    """Monetary eligibility under N.J.S.A. 43:21-4(e)(4): at least 20 base
    weeks in the base year, or, failing that, base-year remuneration of at
    least the alternative earnings amount, 1,000 times the minimum wage in
    effect on October 1 of the prior year rounded up to $100 ($15,500 in 2026,
    $16,000 in 2027). Agricultural-crop eligibility (§ 43:21-4(e)(5)) and
    successive-benefit-year requalification (§ 43:21-4(e)(6)) are not
    modeled.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for New Jersey UI"
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41225?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/who/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.eligibility
        base_weeks = person("nj_ui_base_weeks", period)
        wages = person("nj_ui_base_period_wages", period)
        return (base_weeks >= p.base_weeks) | (wages >= p.alternative_earnings)

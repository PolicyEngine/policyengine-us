from policyengine_us.model_api import *


class nj_unemployment_insurance_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "New Jersey unemployment insurance maximum benefit amount"
    unit = USD
    documentation = (
        "Maximum total regular benefits payable in a New Jersey benefit year: "
        "the weekly benefit rate, including any dependency allowance, times "
        "the claimant's base weeks, at most 26 times the weekly benefit rate."
    )
    definition_period = YEAR
    reference = (
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=12",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/",
    )
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        weekly_benefit = person("nj_unemployment_insurance_weekly_benefit", period)
        qualifying_base_weeks = person(
            "nj_unemployment_insurance_base_period_weeks", period
        )
        # N.J.S.A. 43:21-3(d)(1)(B)(i): base weeks times the weekly benefit
        # rate, rounded down to a whole dollar; 43:21-3(d)(2): no more than
        # 26 times the weekly benefit rate in a benefit year.
        entitled_weeks = min_(qualifying_base_weeks, p.max_benefit_weeks)
        return np.floor(weekly_benefit * entitled_weeks)

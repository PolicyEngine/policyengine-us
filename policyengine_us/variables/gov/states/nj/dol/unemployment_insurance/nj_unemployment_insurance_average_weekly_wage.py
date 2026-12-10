from policyengine_us.model_api import *


class nj_unemployment_insurance_average_weekly_wage(Variable):
    value_type = float
    entity = Person
    label = "New Jersey unemployment insurance average weekly wage"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=138",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/",
    )
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        # N.J.S.A. 43:21-19(u): total base year wages divided by the number of
        # base weeks, using at most 52 base weeks in the divisor.
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        base_wages = person("nj_unemployment_insurance_base_period_wages", period)
        qualifying_base_weeks = person(
            "nj_unemployment_insurance_base_period_weeks", period
        )
        divisor = min_(qualifying_base_weeks, p.max_average_weekly_wage_divisor)
        return where(
            qualifying_base_weeks > 0,
            base_wages / max_(divisor, 1),
            0,
        )

from policyengine_us.model_api import *


class ut_ui_monetarily_eligible(Variable):
    """Utah UI monetary eligibility under § 35A-4-403(1)(f) and R994-401-201(5)."""

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Utah Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-201",
        "https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.eligibility
        bpw = person("ut_ui_base_period_wages", period)
        hqw = person("ut_ui_high_quarter_wages", period)
        quarters = person("ut_ui_quarters_with_wages", period)
        return (
            (bpw >= p.min_base_period_wages)
            & (bpw >= p.high_quarter_wage_multiple * hqw)
            & (quarters >= p.min_quarters_with_wages)
        )

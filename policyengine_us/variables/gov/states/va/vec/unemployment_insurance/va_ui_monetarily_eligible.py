from policyengine_us.model_api import *


class va_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia UI monetary eligibility requirements"
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-612/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.va.vec.unemployment_insurance.eligibility
        high = person("va_ui_high_quarter_wages", period).astype(np.float64)
        second = person("va_ui_second_high_quarter_wages", period)
        two_quarter_wages = np.round(high + second, 2)
        quarters = person("va_ui_quarters_with_wages", period)
        # Candidate: us-va:ui-two-quarter-wage-minimum
        return (two_quarter_wages >= p.min_two_quarter_wages) & (
            quarters >= p.min_quarters_with_wages
        )

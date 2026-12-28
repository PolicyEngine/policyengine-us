from policyengine_us.model_api import *


class va_ui_monetarily_eligible(Variable):
    documentation = """
    Whether the claimant meets both base-period wage tests of Va. Code
    § 60.2-612(A)(1) and, if paid in an earlier Virginia benefit year, the work
    test for a later one (§ 60.2-614, va_ui_meets_requalifying_test).

    The Virginia Employment Commission says that a claimant who fails only the
    work test "may monetarily qualify for a new Benefit Year" but "will not be
    eligible to be paid". This variable is false for that claimant, and every
    Virginia benefit amount in the model is then zero.
    """

    value_type = bool
    entity = Person
    label = "Meets Virginia UI monetary eligibility requirements"
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-612/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-614/",
        "https://vec.virginia.gov/your-unemployment-benefit-rights-and-responsibilities",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.va.vec.unemployment_insurance.eligibility
        high = person("va_ui_high_quarter_wages", period).astype(np.float64)
        second = person("va_ui_second_high_quarter_wages", period)
        two_quarter_wages = np.round(high + second, 2)
        quarters = person("va_ui_quarters_with_wages", period)
        # The minimum applies to the two quarters together, not to each one.
        return (
            (two_quarter_wages >= p.min_two_quarter_wages)
            & (quarters >= p.min_quarters_with_wages)
            & person("va_ui_meets_requalifying_test", period)
        )

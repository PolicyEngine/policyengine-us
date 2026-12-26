from policyengine_us.model_api import *


class ut_ui_quarters_with_wages(Variable):
    documentation = """
    The number of calendar quarters, from zero through four, in which wages
    were paid during the base period that applies to the claim: the regular
    one, or the alternate one, the last four completed calendar quarters, for a
    claimant without enough wages in the regular one (Utah Code
    § 35A-4-201(1)). Use the same base period as ut_ui_base_period_wages, which
    says how to tell which applies.

    DWS requires wages in at least two base-period quarters, a test that
    Utah Code § 35A-4-403(1)(f)(i) implies: base-period wages of at least 1.5
    times high-quarter wages need wages outside the high quarter.

    Count the same wages as in ut_ui_base_period_wages. Leave out a quarter if
    an earlier claim used all of its wages to establish eligibility, whether
    or not that claim paid anything (§ 35A-4-201(1)(b)(ii), R994-403-101a(4)).
    Whether this covers wages used only by a claim that was later canceled is
    not settled. The model's choice is to count the quarter, because it reads
    a canceled claim as leaving no benefit year (see ut_ui). On a claim based
    on federal civilian or qualifying military service, count a quarter with
    service assigned to Utah (5 U.S.C. §§ 8502(b) and 8521(b)).

    For a claim that continues past January 1, keep the same number. A later
    year without its own value keeps the last one entered.

    This is a direct input: PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Utah UI remains inert in
    dataset runs unless supplied.
    """

    value_type = int
    entity = Person
    label = "Utah UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://jobs.utah.gov/ui/FAQ.html",
        "https://jobs.utah.gov/ui/jobseeker/claimantguide.pdf#page=8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

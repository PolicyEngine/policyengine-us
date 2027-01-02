from policyengine_us.model_api import *


class ut_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid during the base period that applies to
    the claim (Utah Code § 35A-4-201(1)):
    1. The regular base period: the first four of the last five completed
       calendar quarters before the benefit year (§ 35A-4-201(1)(a)).
    2. The alternate base period: the last four completed calendar quarters. It
       is only for a claimant who "does not have sufficient wages" in the
       regular one "to otherwise qualify for benefits" (§ 35A-4-201(1)(b)(i)).
       That means wages below the monetary requirement ($5,500 in 2026), wages
       below 1.5 times the high quarter, or wages in only one quarter.

    Describe the same base period in ut_ui_high_quarter_wages and
    ut_ui_quarters_with_wages. The model does not choose between the two or
    check the choice. A claimant who qualifies on the regular base period uses
    it, even if the alternate one would pay more. Failing the test for a later
    benefit year (see ut_ui) is not a lack of base period wages, so, as the
    model reads the statute, the alternate base period does not cure it.

    For example, a claimant paid $9,000 in each quarter from July 2025 files in
    the week of January 4, 2026. The regular base period, October 2024 to
    September 2025, has wages in one quarter, which is not enough. The alternate
    one, calendar 2025, has two: enter $18,000 here, $9,000 in
    ut_ui_high_quarter_wages and 2 in ut_ui_quarters_with_wages.

    Count wages in the quarter they were paid, whenever earned
    (R994-401-202(2)). For example, quarters that paid $6,000, $2,000, $1,500
    and $500 give $10,000 here and $6,000 in ut_ui_high_quarter_wages.

    Leave out wages that an earlier claim used to establish eligibility,
    whether or not it paid anything: they "are not available for qualifying
    benefits in any subsequent benefit year" (§ 35A-4-201(1)(b)(ii),
    R994-403-101a(4)). Take them out first, then see which base period applies;
    that order is the model's reading. Whether this covers wages used only by a
    claim that was later canceled is not settled. The model's choice is to
    count them, because it reads a canceled claim as leaving no benefit year
    (see ut_ui). This can come up when the earlier claim used the alternate
    base period, or when the new claim starts only three calendar quarters
    after the quarter in which the earlier one started, which 52 weeks can
    allow.

    On a claim based on federal civilian or qualifying military service, count
    the service assigned to Utah as if it were insured work (5 U.S.C.
    §§ 8502(b) and 8521(b)). ut_ui says which military amount to enter.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes.

    This is a direct input: PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Utah UI remains inert in
    dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "Utah UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-202",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
        "https://jobs.utah.gov/ui/jobseeker/claimantguide.pdf#page=8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

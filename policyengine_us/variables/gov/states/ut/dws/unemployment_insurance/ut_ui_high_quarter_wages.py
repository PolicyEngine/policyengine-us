from policyengine_us.model_api import *


class ut_ui_high_quarter_wages(Variable):
    documentation = """
    Wages for insured work paid in the highest-wage quarter of the base period
    that applies to the claim: the regular one, or the alternate one, the last
    four completed calendar quarters, for a claimant without enough wages in
    the regular one (Utah Code § 35A-4-201(1)). Use the same base period as
    ut_ui_base_period_wages, which says how to tell which applies. For example,
    enter $6,000 here when one quarter paid $6,000 and the other three together
    paid $4,000; ut_ui_base_period_wages is then $10,000.

    Count wages in the quarter they were paid, whenever earned
    (R994-401-202(2)). Utah Code § 35A-4-401(2)(a)(ii) computes the weekly
    benefit amount from this figure, and § 35A-4-403(1)(f)(i) compares
    base-period wages with it.

    Leave out wages that an earlier claim used to establish eligibility,
    whether or not it paid anything: they "are not available for qualifying
    benefits in any subsequent benefit year" (§ 35A-4-201(1)(b)(ii),
    R994-403-101a(4)). Whether this covers wages used only by a claim that was
    later canceled is not settled. The model's choice is to count them,
    because it reads a canceled claim as leaving no benefit year (see ut_ui).
    Pick the highest quarter from what is left. On a claim based on federal
    civilian or qualifying military service, count the service assigned to
    Utah as if it were insured work (5 U.S.C. §§ 8502(b) and 8521(b)). ut_ui
    says which military amount to enter.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes.

    This is a direct input: PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Utah UI remains inert in
    dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "Utah UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-202",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
